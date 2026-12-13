import math
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from talent_scout.models import Confidence, Insight, MarketMetrics, SkillCount


def deduplicate_postings(postings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_ids: set[str] = set()
    seen_fingerprints: set[tuple[str, str, str, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in postings:
        posting_id = str(item.get("id", ""))
        fingerprint = (
            str(item.get("title", "")).strip().casefold(),
            str(item.get("company", "")).strip().casefold(),
            str(item.get("location", "")).strip().casefold(),
            str(item.get("source_url", "")).strip().casefold(),
        )
        if posting_id in seen_ids or fingerprint in seen_fingerprints:
            continue
        seen_ids.add(posting_id)
        seen_fingerprints.add(fingerprint)
        unique.append(item)
    return unique


def _quantile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _annual_salary_midpoint(posting: dict[str, Any]) -> float | None:
    low, high = posting.get("salary_min"), posting.get("salary_max")
    if low is None and high is None:
        return None
    try:
        low = float(low if low is not None else high)
        high = float(high if high is not None else low)
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(value) and value >= 0 for value in (low, high)):
        return None
    if low > high:
        low, high = high, low
    multiplier = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}.get(
        str(posting.get("salary_period", "year")).lower()
    )
    if multiplier is None:
        return None
    return ((low + high) / 2) * multiplier


def confidence_for_count(count: int) -> tuple[Confidence, str]:
    if count >= 50:
        return Confidence.HIGH, "Consistent evidence across at least 50 relevant postings."
    if count >= 15:
        return Confidence.MEDIUM, "Useful evidence, but the sample is below 50 postings."
    return Confidence.LOW, "Fewer than 15 relevant postings; treat this as directional."


def compute_metrics(
    postings: list[dict[str, Any]],
    batch_analyses: list[dict[str, Any]],
) -> MarketMetrics:
    relevant_ids = {posting_id for batch in batch_analyses for posting_id in batch.get("relevant_posting_ids", [])}
    relevant = [p for p in postings if p.get("id") in relevant_ids]
    if not relevant_ids:
        relevant = postings

    employers = Counter(p.get("company") or "Unknown employer" for p in relevant)
    now = datetime.now(UTC)
    recent = 0
    for posting in relevant:
        value = posting.get("created_at")
        if value:
            try:
                created = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                recent += int(created >= now - timedelta(days=7))
            except ValueError:
                pass

    currencies = Counter(p.get("salary_currency") for p in relevant if p.get("salary_currency"))
    currency = currencies.most_common(1)[0][0] if currencies else None
    salary_postings = [
        p
        for p in relevant
        if currency and p.get("salary_currency") == currency and _annual_salary_midpoint(p) is not None
    ]
    salaries = [_annual_salary_midpoint(p) for p in salary_postings]
    salary_values = [v for v in salaries if v is not None]

    skill_variants: dict[str, set[str]] = defaultdict(set)
    skill_counts: Counter[str] = Counter()
    for batch in batch_analyses:
        for skill in batch.get("skills", []):
            key = str(skill["name"]).strip().casefold()
            skill_counts[key] += int(skill["posting_count"])
            skill_variants[key].update(skill.get("variants_merged", []))
    top_skills = [
        SkillCount(
            name=key.title() if key.islower() else key,
            posting_count=min(count, len(relevant)),
            variants_merged=sorted(skill_variants[key]),
        )
        for key, count in skill_counts.most_common(12)
    ]

    return MarketMetrics(
        relevant_postings=len(relevant),
        fetched_postings=len(postings),
        posted_last_7_days=recent,
        top_employers=employers.most_common(5),
        salary_disclosure_count=len(salary_postings),
        salary_disclosure_share=(len(salary_postings) / len(relevant)) if relevant else 0,
        salary_currency=currency,
        salary_median=median(salary_values) if salary_values else None,
        salary_p25=_quantile(salary_values, 0.25),
        salary_p75=_quantile(salary_values, 0.75),
        top_skills=top_skills,
    )


def build_insights(metrics: MarketMetrics) -> list[Insight]:
    demand_confidence, demand_reason = confidence_for_count(metrics.relevant_postings)
    employer_text = ", ".join(f"{name} ({count})" for name, count in metrics.top_employers[:3])
    insights = [
        Insight(
            title="Demand and volume",
            finding=(
                f"{metrics.relevant_postings} relevant postings were found; "
                f"{metrics.posted_last_7_days} were posted in the last seven days. "
                f"Leading employers: {employer_text or 'not enough data'}."
            ),
            confidence=demand_confidence,
            evidence_count=metrics.relevant_postings,
            confidence_reason=demand_reason,
        )
    ]
    pay_confidence, pay_reason = confidence_for_count(metrics.salary_disclosure_count)
    if metrics.salary_median is None:
        salary_text = "No comparable salary ranges were disclosed."
    else:
        salary_text = (
            f"Median advertised annual pay is {metrics.salary_currency} {metrics.salary_median:,.0f}; "
            f"the middle 50% is {metrics.salary_currency} {metrics.salary_p25:,.0f}–"
            f"{metrics.salary_p75:,.0f}. Pay disclosure is {metrics.salary_disclosure_share:.0%}."
        )
    insights.append(
        Insight(
            title="Compensation",
            finding=salary_text,
            confidence=pay_confidence,
            evidence_count=metrics.salary_disclosure_count,
            confidence_reason=pay_reason,
        )
    )
    skill_evidence = max((s.posting_count for s in metrics.top_skills), default=0)
    skill_confidence, skill_reason = confidence_for_count(skill_evidence)
    skills_text = ", ".join(f"{s.name} ({s.posting_count})" for s in metrics.top_skills[:6])
    insights.append(
        Insight(
            title="Skills",
            finding=f"Most-requested skills: {skills_text or 'not enough evidence to rank skills'}.",
            confidence=skill_confidence,
            evidence_count=skill_evidence,
            confidence_reason=skill_reason,
        )
    )
    return insights
