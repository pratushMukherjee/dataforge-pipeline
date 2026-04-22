"""Pipeline: run filters in order, short-circuit on fail, persist passing docs."""
from __future__ import annotations

from typing import Any

from app.config import settings
from app.filters.base import Filter
from app.filters.language import LanguageFilter
from app.filters.length import LengthFilter, count_tokens
from app.filters.minhash_dedup import MinHashDedupFilter
from app.filters.semantic_dedup import SemanticDedupFilter
from app.filters.toxicity import ToxicityFilter
from app.storage.models import DocStatus
from app.storage.repo import Repo


def default_filters() -> list[Filter]:
    return [
        LanguageFilter(accepted=settings.accepted_languages),
        LengthFilter(min_tokens=settings.min_tokens, max_tokens=settings.max_tokens),
        ToxicityFilter(),
        MinHashDedupFilter(threshold=settings.minhash_threshold),
        SemanticDedupFilter(threshold=settings.semantic_threshold),
    ]


class Pipeline:
    def __init__(self, filters: list[Filter], repo: Repo):
        self.filters = filters
        self.repo = repo

    def process(self, doc: dict[str, Any]) -> dict[str, Any]:
        """Run filters, record results, persist if all pass."""
        reasons: list[str] = []
        passed_all = True

        for flt in self.filters:
            passed, reason = flt.check(doc)
            self.repo.record_filter_result(
                url=doc.get("url", ""),
                filter_name=flt.name,
                passed=passed,
                reason=reason or None,
            )
            if not passed:
                passed_all = False
                reasons.append(f"{flt.name}:{reason}")
                break

        if not passed_all:
            return {"accepted": False, "reasons": reasons, "doc": None}

        text = doc.get("text") or ""
        if "n_tokens" not in doc:
            doc["n_tokens"] = count_tokens(text)

        minhash = doc.pop("_minhash", None)
        sig_bytes: bytes | None = None
        if minhash is not None:
            try:
                sig_bytes = bytes(minhash.digest().tobytes())
            except Exception:  # noqa: BLE001
                sig_bytes = None

        saved = self.repo.save_document(
            url=doc.get("url", ""),
            title=doc.get("title"),
            text=text,
            lang=doc.get("lang"),
            n_tokens=int(doc.get("n_tokens", 0)),
            minhash_sig=sig_bytes,
            status=DocStatus.accepted,
        )
        if sig_bytes is not None:
            self.repo.save_dedup_hash(saved.id, sig_bytes)

        return {
            "accepted": True,
            "reasons": [],
            "doc": {
                "id": saved.id,
                "url": saved.url,
                "title": saved.title,
                "lang": saved.lang,
                "n_tokens": saved.n_tokens,
            },
        }
