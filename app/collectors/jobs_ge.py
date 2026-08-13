import re
import time
from dataclasses import replace
from datetime import date, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseCollector, CollectedJob
from ..utils import parse_job_date


class JobsGeCollector(BaseCollector):
    name = "Jobs.ge"
    list_url = "https://www.jobs.ge/"
    delay_seconds = 5

    DETAIL_HINTS = (
        "electrical", "electrician", "mep", "power", "energy", "solar", "photovoltaic",
        "commission", "maintenance", "substation", "grid", "protection", "bim", "revit",
        "ელექტ", "ენერგ", "ქვესადგ", "საინჟინრო ქსელ", "რელე დაცვა", "მზის",
    )

    def fetch(self) -> list[CollectedJob]:
        """Read all public archive pages and enrich plausible electrical candidates."""
        with self.client() as client:
            jobs_by_url: dict[str, CollectedJob] = {}
            cutoff = date.today() - timedelta(days=28)
            for page in range(1, 21):
                if page > 1:
                    time.sleep(self.delay_seconds)
                response = client.get(self.list_url, params={"page": page})
                response.raise_for_status()
                page_jobs = self.parse(response.text)
                for job in page_jobs:
                    # Featured vacancies repeat on later pages; keep one copy.
                    jobs_by_url.setdefault(job.original_url, job)
                dated = [job.published_at for job in page_jobs if job.published_at]
                # A short final page whose newest record is old means the 4-week
                # archive has been fully traversed.
                if page_jobs and dated and min(dated) < cutoff:
                    break
            jobs = list(jobs_by_url.values())
            candidate_indexes = [
                index for index, job in enumerate(jobs)
                if any(hint in f"{job.title} {job.company}".casefold() for hint in self.DETAIL_HINTS)
            ][:30]
            for index in candidate_indexes:
                time.sleep(self.delay_seconds)
                try:
                    detail = client.get(jobs[index].original_url)
                    detail.raise_for_status()
                    description = self.parse_description(detail.text)
                    if description:
                        jobs[index] = replace(jobs[index], description=description)
                except Exception:
                    # A failed detail page must not discard the public list entry.
                    continue
            return jobs

    @staticmethod
    def parse_description(html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        node = soup.select_one("#job")
        if not node:
            return ""
        text = node.get_text(" ", strip=True)
        return re.sub(r"\s+", " ", text)[:12000]

    def parse(self, html: str) -> list[CollectedJob]:
        soup = BeautifulSoup(html, "html.parser")
        jobs = []
        seen = set()
        for link in soup.select("a[href]"):
            href = link.get("href", "")
            if not (re.search(r"/(?:ge|en)/\d+/?", href) or re.search(r"/(?:ge|en)/\?view=jobs&id=\d+", href)):
                continue
            url = urljoin(self.list_url, href)
            if url in seen:
                continue
            title = link.get_text(" ", strip=True)
            if not title or len(title) < 3:
                continue
            row = link.find_parent("tr")
            if not row:
                continue
            cells = [c.get_text(" ", strip=True) for c in row.select("td")]
            row_text = row.get_text(" ", strip=True)
            company = cells[-3] if len(cells) >= 3 else "Not specified"
            dates = re.findall(r"\d{1,2}\s+[ა-ჰA-Za-z]+", row_text)
            published = parse_job_date(dates[-2]) if len(dates) >= 2 else None
            deadline = parse_job_date(dates[-1]) if dates else None
            location_match = re.search(r"\s[-–]\s([^|]+)", title)
            location = location_match.group(1).strip() if location_match else "Tbilisi"
            title = re.sub(r"\s[-–]\s.+$", "", title).strip()
            jobs.append(CollectedJob(title, company, location, published, deadline, None, "", self.name, url))
            seen.add(url)
        return jobs
