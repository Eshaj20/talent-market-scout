from datetime import UTC, datetime

from talent_scout.analysis import compute_metrics, deduplicate_postings


def posting(identifier: str, **overrides):
    value = {
        "id": identifier,
        "title": "Data Analyst",
        "company": "Acme",
        "location": "Bangalore",
        "created_at": datetime.now(UTC).isoformat(),
        "salary_min": 800_000,
        "salary_max": 1_200_000,
        "salary_currency": "INR",
        "salary_period": "year",
    }
    value.update(overrides)
    return value


def test_deduplicates_by_id_and_title_company_location():
    rows = [
        posting("1"),
        posting("1", title="Different"),
        posting("2"),
        posting("3", company="Other"),
    ]
    assert [row["id"] for row in deduplicate_postings(rows)] == ["1", "3"]


def test_metrics_are_computed_from_relevant_ids_only():
    rows = [
        posting("1", salary_min=800_000, salary_max=1_000_000),
        posting("2", company="Beta", salary_min=1_000_000, salary_max=1_400_000),
        posting("3", title="Unrelated", salary_min=9_000_000, salary_max=10_000_000),
    ]
    batches = [
        {
            "relevant_posting_ids": ["1", "2"],
            "skills": [
                {"name": "SQL", "posting_count": 2, "variants_merged": []},
                {"name": "PostgreSQL", "posting_count": 1, "variants_merged": ["Postgres"]},
            ],
        }
    ]
    metrics = compute_metrics(rows, batches)
    assert metrics.relevant_postings == 2
    assert metrics.salary_disclosure_count == 2
    assert metrics.salary_median == 1_050_000
    assert metrics.salary_p25 == 975_000
    assert metrics.salary_p75 == 1_125_000
    assert metrics.top_skills[0].name == "Sql"
    assert metrics.top_skills[0].posting_count == 2


def test_hourly_pay_is_annualised():
    rows = [posting("1", salary_min=50, salary_max=50, salary_period="hour", salary_currency="USD")]
    metrics = compute_metrics(rows, [{"relevant_posting_ids": ["1"], "skills": []}])
    assert metrics.salary_median == 104_000


def test_reversed_salary_range_is_normalized():
    rows = [posting("1", salary_min=1_200_000, salary_max=800_000)]
    metrics = compute_metrics(rows, [{"relevant_posting_ids": ["1"], "skills": []}])
    assert metrics.salary_median == 1_000_000


def test_undisclosed_currency_is_not_aggregated():
    rows = [posting("1", salary_currency=None)]
    metrics = compute_metrics(rows, [{"relevant_posting_ids": ["1"], "skills": []}])
    assert metrics.salary_disclosure_count == 0
    assert metrics.salary_median is None


def test_distinct_source_urls_are_not_collapsed_by_metadata():
    rows = [
        posting("1", source_url="https://jobs.example/1"),
        posting("2", source_url="https://jobs.example/2"),
    ]
    assert len(deduplicate_postings(rows)) == 2
