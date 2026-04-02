from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List


def clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True)
class CountryProfile:
    code: str
    name: str
    groups: List[str] = field(default_factory=list)
    note: str = ""
    latitude: float | None = None
    longitude: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class SignalSnapshot:
    key: str
    historical: float
    current: float
    trajectory: float
    note: str = ""
    evidence_refs: List[str] = field(default_factory=list)
    is_default: bool = False

    @property
    def projected(self) -> float:
        return clamp(self.current + self.trajectory)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class SubAgentSpec:
    key: str
    label: str
    signal_keys: List[str]
    climate_channels: List[str] = field(default_factory=list)
    weight: float = 1.0


@dataclass(frozen=True)
class FactorAgentSpec:
    key: str
    label: str
    description: str
    sub_agents: List[SubAgentSpec]
    weight: float = 1.0


@dataclass(frozen=True)
class SubAgentResult:
    factor_key: str
    sub_agent_key: str
    label: str
    score: float
    historical_score: float
    current_score: float
    future_score: float
    direction: str
    climate_effect: str
    summary: str
    evidence_refs: List[str] = field(default_factory=list)
    used_default_data: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class FactorResult:
    factor_key: str
    label: str
    score: float
    historical_score: float
    current_score: float
    future_score: float
    direction: str
    summary: str
    dominant_pressures: List[str] = field(default_factory=list)
    positive_levers: List[str] = field(default_factory=list)
    sub_results: List[SubAgentResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ValidationResult:
    name: str
    status: str
    score: float
    summary: str
    details: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ClimateDirection:
    overall_score: float
    direction: str
    governance_readiness: float
    transition_momentum: float
    physical_risk: float
    transboundary_pressure: float
    summary: str
    investment_priorities: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class CountryClimateReport:
    country: CountryProfile
    factor_results: List[FactorResult]
    validations: List[ValidationResult]
    final_direction: ClimateDirection

    def to_dict(self) -> dict:
        return {
            "country": self.country.to_dict(),
            "factor_results": [result.to_dict() for result in self.factor_results],
            "validations": [result.to_dict() for result in self.validations],
            "final_direction": self.final_direction.to_dict(),
        }
