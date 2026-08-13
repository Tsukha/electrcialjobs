from datetime import date
import re
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseCollector, CollectedJob
from ..utils import parse_job_date


class HRGeCollector(BaseCollector):
    name = "HR.ge"
    list_url = "https://www.hr.ge/search-posting?p=1"
    delay_seconds = 3

    def fetch(self) -> list[CollectedJob]:
        """Traverse the public search result pages and collapse repeated cards."""
        with self.client() as client:
            jobs_by_url: dict[str, CollectedJob] = {}
            for page in range(1, 11):
                if page > 1:
                    time.sleep(self.delay_seconds)
                response = client.get(self.list_url, params={"p": page})
                response.raise_for_status()
                page_jobs = self.parse(response.text)
                if not page_jobs:
                    break
                before = len(jobs_by_url)
                for job in page_jobs:
                    jobs_by_url.setdefault(job.original_url, job)
                # HR.ge returns a one-item/end page after the archive.
                if len(page_jobs) <= 1 or len(jobs_by_url) == before:
                    break
            return list(jobs_by_url.values())

    def parse(self, html: str) -> list[CollectedJob]:
        soup = BeautifulSoup(html, "html.parser")
        jobs = []
        seen = set()
        for link in soup.select('a[href^="/announcement/"]'):
            url = urljoin(self.list_url, link.get("href", ""))
            if url in seen:
                continue
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            container = link.find_parent("app-announcement-item") or link.find_parent(class_=re.compile("container"))
            if not container:
                continue
            company_node = container.select_one(".company__title")
            company = company_node.get_text(" ", strip=True) if company_node else "Not specified"
            locations = [n.get_text(" ", strip=True).strip(" ,") for n in container.select(".locaion-item")]
            location = ", ".join(x for x in locations if x) or "Tbilisi"
            date_node = container.select_one(".date")
            date_text = date_node.get_text(" ", strip=True) if date_node else ""
            today = date.today()
            published = today if "დღეს" in date_text else None
            parts = re.findall(r"(?:\d{1,2}\s+[ა-ჰ]+|დღეს)", date_text)
            if parts and not published:
                published = parse_job_date(parts[0])
            deadline = parse_job_date(parts[-1]) if parts and parts[-1] != "დღეს" else None
            salary = "Salary shown" if container.select_one('img[src*="currency"]') else None
            jobs.append(CollectedJob(title, company, location, published, deadline, salary, "", self.name, url))
            seen.add(url)
        return jobs
