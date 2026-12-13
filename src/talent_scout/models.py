from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl, field_validator


class Confidence(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class HiringOutlook(StrEnum):
    FAVOURABLE = "Favourable"
    COMPETITIVE = "Competitive"
    HARD_TO_FILL = "Hard to fill"


class HiringRequest(BaseModel):
    role: str = Field(min_length=2)
    location: str = Field(min_length=2)
    seniority: str | None = None
    work_arrangement: str | None = None
    currency: str | None = None
    details: str | None = None


class ClarityAssessment(BaseModel):
    is_clear: bool
    questions: list[str] = Field(default_factory=list, max_length=3)
    rationale: str

    @field_validator("questions")
    @classmethod
    def targeted_questions(cls, value: list[str]) -> list[str]:
        return [q.strip() for q in value if q.strip()][:3]


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(min_length=1, max_length=6)
    location: str
    country_code: str = Field(pattern=r"^[a-z]{2}$")
    max_days_old: int = Field(default=30, ge=1, le=90)
    target_postings: int = Field(default=50, ge=10, le=300)
    broadening_notes: list[str] = Field(default_factory=list)


class JobPosting(BaseModel):
    id: str
    title: str
    company: str = "Unknown employer"
    location: str
    description: str = ""
    created_at: datetime | None = None
    source_url: HttpUrl | None = None
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str | None = None
    salary_period: str = "year"
    source: str


class SkillCount(BaseModel):
    name: str
    posting_count: int = Field(ge=1)
    variants_merged: list[str] = Field(default_factory=list)


class BatchAnalysis(BaseModel):
    relevant_posting_ids: list[str]
    skills: list[SkillCount] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class MarketMetrics(BaseModel):
    relevant_postings: int
    fetched_postings: int
    posted_last_7_days: int
    top_employers: list[tuple[str, int]]
    salary_disclosure_count: int
    salary_disclosure_share: float = Field(ge=0, le=1)
    salary_currency: str | None = None
    salary_median: float | None = None
    salary_p25: float | None = None
    salary_p75: float | None = None
    top_skills: list[SkillCount]


class Insight(BaseModel):
    title: str
    finding: str
    confidence: Confidence
    evidence_count: int = Field(ge=0)
    confidence_reason: str


class SalaryBand(BaseModel):
    minimum: float | None
    maximum: float | None
    currency: str | None
    period: str = "year"
    basis: str


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: SalaryBand
    lead_skills: list[str]


class RunNotes(BaseModel):
    questions_and_answers: list[dict[str, str]] = Field(default_factory=list)
    fetched_postings: int
    postings_analysed: int
    fetch_attempts: int
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_urls: list[HttpUrl] = Field(default_factory=list)
    evidence_postings: list[dict[str, str]] = Field(default_factory=list)


class NarrativeDraft(BaseModel):
    summary: str = Field(description="Two or three concise sentences grounded in the supplied metrics")
    suggested_title: str
    outlook: HiringOutlook
    outlook_reason: str


class MarketBrief(BaseModel):
    role: str
    location: str
    generated_at: datetime
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    hiring_outlook_reason: str
    run_notes: RunNotes
