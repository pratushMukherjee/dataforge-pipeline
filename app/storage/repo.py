"""Repository: all DB mutations go through here."""
from __future__ import annotations

import datetime as dt
from collections import Counter
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.storage.models import (
    CrawlJob,
    DedupHash,
    Document,
    DocStatus,
    FilterResult,
    JobStatus,
)


class Repo:
    def __init__(self, session: Session):
        self.session = session

    # ---------- Documents ----------
    def save_document(
        self,
        *,
        url: str,
        title: str | None,
        text: str,
        lang: str | None,
        n_tokens: int,
        minhash_sig: bytes | None = None,
        status: DocStatus = DocStatus.accepted,
    ) -> Document:
        domain = urlparse(url).netloc or None
        doc = Document(
            url=url,
            title=title,
            text=text,
            lang=lang,
            n_tokens=n_tokens,
            source_domain=domain,
            minhash_sig=minhash_sig,
            status=status,
        )
        self.session.add(doc)
        self.session.commit()
        self.session.refresh(doc)
        return doc

    def list_documents(self, limit: int = 50, offset: int = 0) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.status == DocStatus.accepted)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt))

    def count_documents(self) -> int:
        return int(self.session.scalar(select(func.count(Document.id))) or 0)

    def get_document_by_url(self, url: str) -> Document | None:
        return self.session.scalar(select(Document).where(Document.url == url))

    # ---------- Jobs ----------
    def create_job(self, url: str, status: JobStatus = JobStatus.queued) -> CrawlJob:
        job = CrawlJob(url=url, status=status)
        self.session.add(job)
        self.session.commit()
        self.session.refresh(job)
        return job

    def update_job(
        self,
        job_id: int,
        *,
        status: JobStatus | None = None,
        error_msg: str | None = None,
        finished: bool = False,
    ) -> None:
        job = self.session.get(CrawlJob, job_id)
        if job is None:
            return
        if status is not None:
            job.status = status
        if error_msg is not None:
            job.error_msg = error_msg
        if finished:
            job.finished_at = dt.datetime.now(dt.timezone.utc)
        self.session.commit()

    def list_jobs(self, limit: int = 50, offset: int = 0) -> list[CrawlJob]:
        stmt = (
            select(CrawlJob)
            .order_by(CrawlJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt))

    # ---------- Filter results ----------
    def record_filter_result(
        self,
        *,
        url: str,
        filter_name: str,
        passed: bool,
        reason: str | None,
        doc_id: int | None = None,
    ) -> FilterResult:
        fr = FilterResult(
            url=url,
            filter_name=filter_name,
            passed=passed,
            reason=reason,
            doc_id=doc_id,
        )
        self.session.add(fr)
        self.session.commit()
        self.session.refresh(fr)
        return fr

    def save_dedup_hash(self, doc_id: int, hash_bytes: bytes) -> DedupHash:
        dh = DedupHash(doc_id=doc_id, hash_bytes=hash_bytes)
        self.session.add(dh)
        self.session.commit()
        self.session.refresh(dh)
        return dh

    # ---------- Stats ----------
    def stats(self) -> dict[str, Any]:
        total_docs = int(self.session.scalar(select(func.count(Document.id))) or 0)
        total_accepted = int(
            self.session.scalar(
                select(func.count(Document.id)).where(Document.status == DocStatus.accepted)
            )
            or 0
        )
        total_urls_seen = (
            int(
                self.session.scalar(
                    select(func.count(func.distinct(FilterResult.url)))
                ) or 0
            )
            or total_docs
        )
        rejections = list(
            self.session.execute(
                select(FilterResult.filter_name, func.count(FilterResult.id))
                .where(FilterResult.passed.is_(False))
                .group_by(FilterResult.filter_name)
            )
        )
        per_filter_rejections = {name: int(cnt) for name, cnt in rejections}
        total_rejected = sum(per_filter_rejections.values())
        rejected_urls = int(
            self.session.scalar(
                select(func.count(func.distinct(FilterResult.url))).where(
                    FilterResult.passed.is_(False)
                )
            )
            or 0
        )
        total_crawled = max(total_urls_seen, total_accepted + rejected_urls)
        langs = list(
            self.session.execute(
                select(Document.lang, func.count(Document.id))
                .where(Document.status == DocStatus.accepted)
                .group_by(Document.lang)
            )
        )
        per_language = {(lang or "unknown"): int(cnt) for lang, cnt in langs}
        jobs = list(
            self.session.execute(
                select(CrawlJob.status, func.count(CrawlJob.id)).group_by(CrawlJob.status)
            )
        )
        job_status_counts = {
            (status.value if hasattr(status, "value") else str(status)): int(cnt)
            for status, cnt in jobs
        }
        return {
            "total_crawled": total_crawled,
            "total_accepted": total_accepted,
            "total_rejected": rejected_urls,
            "per_filter_rejections": per_filter_rejections,
            "per_language": per_language,
            "job_status_counts": job_status_counts,
            "total_filter_rejections": total_rejected,
        }
