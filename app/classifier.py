from functools import lru_cache
from pathlib import Path

import yaml

from .utils import normalize_text

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "keywords.yaml"


@lru_cache
def load_keywords():
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def classify(title: str, description: str = "") -> tuple[str | None, float, list[str]]:
    config = load_keywords()
    title_text, body_text = normalize_text(title), normalize_text(description)
    combined = f"{title_text} {body_text}"
    engineering_signal = any(x in combined for x in (
        "engineer", "engineering", "design", "mep", "bim", "revit", "commission",
        "maintenance", "industrial", "power", "solar", "pv", "supervis", "ინჟინერ",
        "პროექტ", "ენერგეტ", "ქვესადგურ", "ექსპლუატაცი", "ელექტრო სისტემ",
    ))
    if any(term in combined for term in config["exclude"]) and not engineering_signal:
        return None, 0, []

    scored: list[tuple[float, int, str, list[str]]] = []
    for category, rules in config["categories"].items():
        score, matches = 0.0, []
        for term, weight in rules.get("title", {}).items():
            if normalize_text(term) in title_text:
                score += weight
                matches.append(term)
        for term, weight in rules.get("description", {}).items():
            if normalize_text(term) in body_text:
                score += weight
                matches.append(term)
        if score:
            score += rules.get("priority", 0) * 0.18
            scored.append((score, rules.get("priority", 0), category, matches))

    generic_score = 0
    generic_matches = []
    for scope, text in (("title", title_text), ("description", body_text)):
        for term, weight in config["generic"].get(scope, {}).items():
            if normalize_text(term) in text:
                generic_score += weight
                generic_matches.append(term)

    # A lone generic word such as "electrical" is not enough: ordinary
    # electrician, retail, vehicle, and unrelated electronic roles stay out.
    if not scored and generic_score >= 10:
        return "Other Relevant Electrical Jobs", min(100, generic_score), generic_matches
    if not scored:
        return None, 0, []

    scored.sort(reverse=True)
    score, _, category, matches = scored[0]
    if category == "MEP Electrical" and "mep" in combined and ("electrical" in combined or "ელექტრო" in combined):
        score += 25
    score += generic_score * 0.25
    return category, round(min(100, score), 1), sorted(set(matches + generic_matches))
