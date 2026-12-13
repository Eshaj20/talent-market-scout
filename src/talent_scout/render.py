from talent_scout.models import MarketBrief


def _money(value: float | None, currency: str | None) -> str:
    return "Not available" if value is None else f"{currency or ''} {value:,.0f}".strip()


def brief_to_markdown(brief: MarketBrief) -> str:
    salary = brief.recommendations.salary_band
    lines = [
        f"# Talent Market Brief: {brief.role} — {brief.location}",
        "",
        f"_Generated {brief.generated_at:%Y-%m-%d %H:%M UTC}_",
        "",
        "## Summary",
        "",
        brief.summary,
        "",
        "## Insights",
        "",
    ]
    for insight in brief.insights:
        lines.extend(
            [
                f"### {insight.title} — {insight.confidence.value} confidence",
                "",
                insight.finding,
                "",
                f"Evidence: {insight.evidence_count} postings. {insight.confidence_reason}",
                "",
            ]
        )
    lines.extend(
        [
            "## Recommendations",
            "",
            f"- Suggested title: **{brief.recommendations.suggested_title}**",
            f"- Salary band: **{_money(salary.minimum, salary.currency)}–"
            f"{_money(salary.maximum, salary.currency)} per {salary.period}** ({salary.basis})",
            f"- Lead skills: **{', '.join(brief.recommendations.lead_skills) or 'Insufficient data'}**",
            "",
            "## Hiring outlook",
            "",
            f"**{brief.hiring_outlook.value}.** {brief.hiring_outlook_reason}",
            "",
            "## Run notes",
            "",
            f"- Postings fetched: {brief.run_notes.fetched_postings}",
            f"- Relevant postings analysed: {brief.run_notes.postings_analysed}",
            f"- Fetch attempts: {brief.run_notes.fetch_attempts}",
        ]
    )
    for exchange in brief.run_notes.questions_and_answers:
        lines.append(f"- Clarification — {exchange['question']} Answer: {exchange['answer']}")
    for assumption in brief.run_notes.assumptions:
        lines.append(f"- Assumption: {assumption}")
    for warning in brief.run_notes.warnings:
        lines.append(f"- Warning: {warning}")
    if brief.run_notes.source_urls:
        lines.extend(["", "### Evidence sources", ""])
        lines.extend(f"- {url}" for url in brief.run_notes.source_urls)
    if brief.run_notes.evidence_postings:
        lines.extend(["", "### Posting evidence", ""])
        lines.extend(
            f"- {item['title']} — {item['company']}: {item['url']}"
            for item in brief.run_notes.evidence_postings
        )
    return "\n".join(lines) + "\n"
