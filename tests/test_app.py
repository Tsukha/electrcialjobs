from datetime import date, timedelta
from pathlib import Path

from app.classifier import classify
from app.collectors.hr_ge import HRGeCollector
from app.collectors.jobs_ge import JobsGeCollector
from app.utils import job_fingerprint, normalize_url, parse_job_date, within_days

FIXTURES = Path(__file__).parent / "fixtures"


def test_mep_ranks_highest():
    mep = classify("MEP Electrical Engineer", "Revit MEP, cable sizing and lighting design")
    solar = classify("Solar PV Engineer", "Photovoltaic installation")
    assert mep[0] == "MEP Electrical"
    assert mep[1] > solar[1]
    assert solar[0] == "Solar / PV"


def test_english_and_georgian_matching():
    assert classify("Electrical Design Engineer", "AutoCAD and BIM")[0] == "Electrical Design"
    assert classify("ელექტრო პროექტირების ინჟინერი", "ელექტრო სისტემები")[0] == "Electrical Design"
    assert classify("ქვესადგურის ინჟინერი", "რელე დაცვა")[0] == "Substation / Grid"
    assert classify("MEP-საინჟინრო ქსელების ინჟინერი", "")[0] == "MEP Electrical"
    assert classify("ელექტრო-სამონტაჟო სამუშაოების ზედამხედველი", "")[0] == "Electrical Site Engineering"


def test_exclusions():
    assert classify("Backend Developer", "Software engineering")[0] is None
    assert classify("ელექტრიკოსი", "ელექტრო სამუშაოები")[0] is None
    assert classify("ავტო-ელექტრიკოსი", "ავტომობილის შეკეთება")[0] is None
    assert classify("Electrician Technician", "Industrial power commissioning and supervision")[0] is not None


def test_date_parsing_and_28_day_window():
    today = date(2026, 8, 13)
    assert parse_job_date("13 აგვისტო", today) == today
    assert parse_job_date("დღეს", today) == today
    assert within_days(today - timedelta(days=28), 28, today)
    assert not within_days(today - timedelta(days=29), 28, today)
    assert not within_days(None, 28, today)


def test_url_normalization_and_duplicate_fingerprint():
    assert normalize_url("https://www.jobs.ge/ge/123/?utm_source=x#top") == "https://jobs.ge/ge/123"
    assert job_fingerprint(" Electrical Engineer ", "ACME", "Tbilisi") == job_fingerprint("electrical engineer", "acme", "tbilisi")


def test_collectors_use_saved_fixtures():
    jobs = JobsGeCollector().parse((FIXTURES / "jobs_ge.html").read_text(encoding="utf-8"))
    hr = HRGeCollector().parse((FIXTURES / "hr_ge.html").read_text(encoding="utf-8"))
    assert jobs[0].company == "BuildCo"
    assert jobs[0].deadline is not None
    assert hr[0].location == "თბილისი"
    assert hr[0].salary is None


def test_jobs_ge_detail_description_enables_mep_match():
    html = '<div id="job">MEP - საინჟინრო ქსელების ინჟინერი, electrical systems and BIM</div>'
    description = JobsGeCollector.parse_description(html)
    assert "MEP" in description
    assert classify("საინჟინრო ქსელების ინჟინერი", description)[0] == "MEP Electrical"
