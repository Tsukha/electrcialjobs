import hashlib
import re
from datetime import date, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dateutil import parser as date_parser

GEORGIAN_MONTHS = {
    "იან": 1, "იანვარი": 1, "თებ": 2, "თებერვალი": 2, "მარ": 3, "მარტი": 3,
    "აპრ": 4, "აპრილი": 4, "მაი": 5, "მაისი": 5, "ივნ": 6, "ივნისი": 6,
    "ივლ": 7, "ივლისი": 7, "აგვ": 8, "აგვისტო": 8, "სექ": 9, "სექტემბერი": 9,
    "ოქტ": 10, "ოქტომბერი": 10, "ნოე": 11, "ნოემბერი": 11, "დეკ": 12, "დეკემბერი": 12,
}


def normalize_text(value: str | None) -> str:
    value = (value or "").casefold().strip()
    value = re.sub(r"[^\w\u10a0-\u10ff]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.casefold().removeprefix("www.")
    path = re.sub(r"/{2,}", "/", parts.path).rstrip("/") or "/"
    ignored = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "ref"}
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if k.casefold() not in ignored))
    return urlunsplit((parts.scheme.casefold() or "https", host, path, query, ""))


def job_fingerprint(title: str, company: str, location: str) -> str:
    raw = "|".join((normalize_text(title), normalize_text(company), normalize_text(location)))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_job_date(value: str | None, today: date | None = None) -> date | None:
    if not value:
        return None
    today = today or date.today()
    cleaned = re.sub(r"\s+", " ", value.strip().casefold())
    if "დღეს" in cleaned or cleaned == "today":
        return today
    if "გუშინ" in cleaned or cleaned == "yesterday":
        return today - timedelta(days=1)
    match = re.search(r"(\d{1,2})\s+([\u10a0-\u10ff]+)(?:\s+(\d{4}))?", cleaned)
    if match and match.group(2) in GEORGIAN_MONTHS:
        day, month = int(match.group(1)), GEORGIAN_MONTHS[match.group(2)]
        year = int(match.group(3)) if match.group(3) else today.year
        result = date(year, month, day)
        if not match.group(3) and result > today + timedelta(days=45):
            result = result.replace(year=year - 1)
        return result
    try:
        return date_parser.parse(value, dayfirst=True, fuzzy=True, default=date_parser.parse(str(today))).date()
    except (ValueError, TypeError, OverflowError):
        return None


def within_days(value: date | None, days: int = 28, today: date | None = None) -> bool:
    if value is None:
        return False
    today = today or date.today()
    return today - timedelta(days=days) <= value <= today

