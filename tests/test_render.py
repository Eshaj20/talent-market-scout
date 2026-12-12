from datetime import UTC, datetime

from talent_scout.models import (
    Confidence,
    HiringOutlook,
    Insight,
    MarketBrief,
    Recommendations,
    RunNotes,
    SalaryBand,
)
from talent_scout.render import brief_to_markdown


def test_markdown_contains_required_sections():
    brief = MarketBrief(
        role="Data Analyst",
        location="Bangalore",
        generated_at=datetime.now(UTC),
        summary="A concise market summary.",
        insights=[
            Insight(
                title="Demand and volume",
                finding="Twenty roles were found.",
                confidence=Confidence.MEDIUM,
                evidence_count=20,
                confidence_reason="Useful evidence.",
            )
        ],
        recommendations=Recommendations(
            suggested_title="Data Analyst",
            salary_band=SalaryBand(
                minimum=800_000,
                maximum=1_200_000,
                currency="INR",
                basis="Middle 50%",
            ),
            lead_skills=["SQL"],
        ),
        hiring_outlook=HiringOutlook.COMPETITIVE,
        hiring_outlook_reason="Several employers are hiring.",
        run_notes=RunNotes(
            fetched_postings=25,
            postings_analysed=20,
            fetch_attempts=1,
        ),
    )
    markdown = brief_to_markdown(brief)
    for heading in [
        "## Summary",
        "## Insights",
        "## Recommendations",
        "## Hiring outlook",
        "## Run notes",
    ]:
        assert heading in markdown
