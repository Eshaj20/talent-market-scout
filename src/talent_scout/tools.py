import hashlib
import json
from datetime import datetime
from typing import Any

import requests
from langchain_core.tools import tool
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from talent_scout.config import get_settings
from talent_scout.models import JobPosting

COUNTRY_CURRENCIES = {
    "au": "AUD",
    "at": "EUR",
    "be": "EUR",
    "br": "BRL",
    "ca": "CAD",
    "ch": "CHF",
    "de": "EUR",
    "es": "EUR",
    "fr": "EUR",
    "gb": "GBP",
    "in": "INR",
    "it": "EUR",
    "mx": "MXN",
    "nl": "EUR",
    "nz": "NZD",
    "pl": "PLN",
    "sg": "SGD",
    "us": "USD",
    "za": "ZAR",
}


class JobsAPIError(RuntimeError):
    """A recoverable jobs-provider failure."""


def _stable_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:20]


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@retry(
    retry=retry_if_exception_type((requests.Timeout, requests.ConnectionError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
    reraise=True,
)
def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    timeout = get_settings().request_timeout_seconds
    response = requests.get(url, params=params, timeout=timeout, headers={"Accept": "application/json"})
    if response.status_code == 429:
        raise JobsAPIError("Jobs API rate limit reached. Try again later or reduce the target size.")
    if response.status_code >= 400:
        raise JobsAPIError(f"Jobs API returned HTTP {response.status_code}.")
    try:
        return response.json()
    except requests.JSONDecodeError as exc:
        raise JobsAPIError("Jobs API returned invalid JSON.") from exc


def _search_adzuna(
    query: str, location: str, country: str, max_days_old: int, results_per_page: int, page: int
) -> list[JobPosting]:
    settings = get_settings()
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        raise JobsAPIError("ADZUNA_APP_ID and ADZUNA_APP_KEY are required for the Adzuna provider.")
    url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
    payload = _get_json(
        url,
        {
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key,
            "what": query,
            "where": location,
            "max_days_old": max_days_old,
            "results_per_page": min(results_per_page, 50),
            "sort_by": "date",
            "content-type": "application/json",
        },
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("results", []), list):
        raise JobsAPIError("Jobs API returned an unexpected results payload.")
    postings = []
    for raw in payload.get("results", []):
        company = (raw.get("company") or {}).get("display_name") or "Unknown employer"
        area = (raw.get("location") or {}).get("display_name") or location
        title = raw.get("title") or "Untitled role"
        posting = JobPosting(
            id=str(raw.get("id") or _stable_id(title, company, area)),
            title=title,
            company=company,
            location=area,
            description=raw.get("description") or "",
            created_at=_parse_datetime(raw.get("created")),
            source_url=raw.get("redirect_url"),
            salary_min=raw.get("salary_min"),
            salary_max=raw.get("salary_max"),
            salary_currency=COUNTRY_CURRENCIES.get(country),
            salary_period="year",
            source="Adzuna",
        )
        postings.append(posting)
    return postings


def _search_remotive(query: str, results_per_page: int) -> list[JobPosting]:
    payload = _get_json("https://remotive.com/api/remote-jobs", {"search": query, "limit": results_per_page})
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs", []), list):
        raise JobsAPIError("Jobs API returned an unexpected jobs payload.")
    postings = []
    for raw in payload.get("jobs", []):
        title = raw.get("title") or "Untitled role"
        company = raw.get("company_name") or "Unknown employer"
        location = raw.get("candidate_required_location") or "Remote"
        postings.append(
            JobPosting(
                id=str(raw.get("id") or _stable_id(title, company, location)),
                title=title,
                company=company,
                location=location,
                description=raw.get("description") or "",
                created_at=_parse_datetime(raw.get("publication_date")),
                source_url=raw.get("url"),
                salary_currency=None,
                source="Remotive",
            )
        )
    return postings


@tool("search_jobs")
def search_jobs(
    query: str,
    location: str,
    country: str = "in",
    max_days_old: int = 30,
    results_per_page: int = 50,
    page: int = 1,
) -> str:
    """Search real job advertisements by title keywords and location.

    Choose focused title keywords. Use a two-letter lowercase country code for Adzuna.
    The Remotive fallback only contains remote roles and ignores location, country, date, and page.
    Returns normalized posting records as JSON.
    """
    settings = get_settings()
    if settings.job_api_provider == "remotive":
        postings = _search_remotive(query, min(results_per_page, 100))
    else:
        postings = _search_adzuna(query, location, country.lower(), max_days_old, results_per_page, page)
    return json.dumps([p.model_dump(mode="json") for p in postings])


def tool_result_to_postings(content: str) -> list[dict[str, Any]]:
    raw = json.loads(content)
    return [JobPosting.model_validate(item).model_dump(mode="json") for item in raw]
