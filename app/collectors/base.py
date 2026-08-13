from dataclasses import dataclass
from datetime import date
import os

import httpx


@dataclass
class CollectedJob:
    title: str
    company: str
    location: str
    published_at: date | None
    deadline: date | None
    salary: str | None
    description: str
    source_name: str
    original_url: str


class BaseCollector:
    name = "base"
    list_url = ""
    delay_seconds = 1

    def client(self):
        return httpx.Client(
            headers={"User-Agent": os.getenv("REQUEST_USER_AGENT", "TbilisiMEPJobs/1.0 (local personal aggregator)")},
            follow_redirects=True,
            timeout=httpx.Timeout(20, connect=10),
        )

    def fetch(self) -> list[CollectedJob]:
        with self.client() as client:
            response = client.get(self.list_url)
            response.raise_for_status()
            return self.parse(response.text)

    def parse(self, html: str) -> list[CollectedJob]:
        raise NotImplementedError

