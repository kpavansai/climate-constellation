from __future__ import annotations

import argparse
import asyncio
from statistics import fmean
from typing import Dict, Iterable, List, Sequence

from .models import (
    ClimateDirection,
    CountryClimateReport,
    CountryProfile,
    FactorResult,
    SignalSnapshot,
    SubAgentResult,
    ValidationResult,
    clamp,
)
from .repository import ClimateSignalRepository
from .specs import FACTOR_SPECS


def mean(values: Iterable[float]) -> float:
    series = list(values)
    return fmean(series) if series else 0.0


def dedupe(values: Iterable[str]) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def strength_label(score: float) -> str:
    if score >= 0.45:
        return "strong"
    if score >= 0.15:
        return "moderately supportive"
    if score <= -0.45:
        return "severely adverse"
    if score <= -0.15:
        return "adverse"
    return "mixed"


def direction_label(current_score: float, future_score: float) -> str:
    delta = future_score - current_score
    if delta >= 0.08:
        return "improving"
    if delta <= -0.08:
        return "worsening"
    return "stable to mixed"


def climate_effect_label(score: float) -> str:
    if score >= 0.2:
        return "reducing climate pressure"
    if score <= -0.2:
        return "raising climate pressure"
    return "creating a mixed climate signal"


def overall_direction_label(score: float) -> str:
    if score >= 0.4:
        return "accelerating climate resilience"
    if score >= 0.1:
        return "fragile improvement"
    if score <= -0.4:
        return "deepening climate risk"
    if score <= -0.1:
        return "rising climate pressure"
    return "mixed transition path"


def recommendation_for(sub_agent_key: str) -> str:
    mapping = {
        "atmosphere_and_temperature": "Plan for rising heat through cooling, health resilience, and grid reliability measures.",
        "land_and_forests": "Protect carbon sinks with forest monitoring, restoration, and land-use enforcement.",
        "fossil_lock_in": "Accelerate fossil phase-down, subsidy reform, and grid transition planning.",
        "industrial_expansion": "Tie industrial growth to emissions intensity, efficiency, and circularity conditions.",
        "disasters_and_extremes": "Expand early warning, disaster resilience, and shock-responsive budgeting.",
        "coastal_interface": "Prioritize coastal defenses, managed retreat planning, and sea-level adaptation.",
        "water_and_oceans": "Increase watershed restoration, drought planning, and basin governance.",
        "river_basin_and_waterways": "Strengthen upstream-downstream coordination and shared water treaties.",
        "human_geography": "Plan climate migration, relocation support, and heat-safe urban services.",
        "cross_border_emissions": "Map embodied emissions and target the highest-leverage import/export corridors.",
        "shared_ecosystems": "Strengthen shared-basin and ecosystem governance with neighboring countries.",
        "supply_chain_transfer": "Set disclosure and procurement standards for climate leakage in trade networks.",
        "implementation_tracking": "Create delivery scorecards that tie budgets, timelines, and outcomes together.",
        "environmental_governance": "Improve monitoring, enforcement, and environmental budget transparency.",
    }
    return mapping.get(
        sub_agent_key,
        "Deepen evidence, financing, and implementation around this pressure point.",
    )


class SubAgent:
    def __init__(self, factor_key: str, spec) -> None:
        self.factor_key = factor_key
        self.spec = spec

    async def analyze(
        self,
        country: CountryProfile,
        signals: Dict[str, SignalSnapshot],
    ) -> SubAgentResult:
        snapshots = [
            signals.get(
                key,
                SignalSnapshot(
                    key=key,
                    historical=0.0,
                    current=0.0,
                    trajectory=0.0,
                    note="No signal available.",
                    evidence_refs=[],
                    is_default=True,
                ),
            )
            for key in self.spec.signal_keys
        ]
        await asyncio.sleep(0)

        historical_score = mean(snapshot.historical for snapshot in snapshots)
        current_score = mean(snapshot.current for snapshot in snapshots)
        future_score = mean(snapshot.projected for snapshot in snapshots)
        score = clamp((0.2 * historical_score) + (0.5 * current_score) + (0.3 * future_score))
        direction = direction_label(current_score, future_score)
        climate_effect = climate_effect_label(score)
        evidence_refs = dedupe(
            evidence_ref
            for snapshot in snapshots
            for evidence_ref in snapshot.evidence_refs
        )
        used_default_data = all(snapshot.is_default for snapshot in snapshots)
        channels = ", ".join(self.spec.climate_channels[:2])
        summary = (
            f"{self.spec.label} is {strength_label(score)} for {country.name}. "
            f"It looks {direction} from the current state into the near future and is {climate_effect}"
        )
        if channels:
            summary += f" through {channels}."
        else:
            summary += "."

        return SubAgentResult(
            factor_key=self.factor_key,
            sub_agent_key=self.spec.key,
            label=self.spec.label,
            score=score,
            historical_score=historical_score,
            current_score=current_score,
            future_score=future_score,
            direction=direction,
            climate_effect=climate_effect,
            summary=summary,
            evidence_refs=evidence_refs,
            used_default_data=used_default_data,
        )


class FactorAgent:
    def __init__(self, spec) -> None:
        self.spec = spec
        self.sub_agents = [SubAgent(spec.key, sub_spec) for sub_spec in spec.sub_agents]

    async def analyze(
        self,
        country: CountryProfile,
        signals: Dict[str, SignalSnapshot],
    ) -> FactorResult:
        sub_results = await asyncio.gather(
            *(sub_agent.analyze(country, signals) for sub_agent in self.sub_agents)
        )
        weighted_score = sum(
            result.score * sub_spec.weight
            for result, sub_spec in zip(sub_results, self.spec.sub_agents)
        )
        total_weight = sum(sub_spec.weight for sub_spec in self.spec.sub_agents) or 1.0
        score = clamp(weighted_score / total_weight)
        historical_score = mean(result.historical_score for result in sub_results)
        current_score = mean(result.current_score for result in sub_results)
        future_score = mean(result.future_score for result in sub_results)
        direction = direction_label(current_score, future_score)

        sorted_by_risk = sorted(sub_results, key=lambda result: result.score)
        dominant_pressures = [result.label for result in sorted_by_risk[:2]]
        positive_levers = [result.label for result in sorted(sub_results, key=lambda result: result.score, reverse=True)[:2]]

        summary = (
            f"{self.spec.label} conditions for {country.name} are {strength_label(score)} overall. "
            f"The factor is {direction} and currently shows {', '.join(dominant_pressures)} as the main pressure points."
        )
        return FactorResult(
            factor_key=self.spec.key,
            label=self.spec.label,
            score=score,
            historical_score=historical_score,
            current_score=current_score,
            future_score=future_score,
            direction=direction,
            summary=summary,
            dominant_pressures=dominant_pressures,
            positive_levers=positive_levers,
            sub_results=sub_results,
        )


class ReferenceValidationAgent:
    async def validate(self, factor_results: Sequence[FactorResult]) -> ValidationResult:
        await asyncio.sleep(0)
        sub_results = [sub_result for factor in factor_results for sub_result in factor.sub_results]
        total = len(sub_results) or 1
        with_evidence = sum(1 for result in sub_results if result.evidence_refs)
        placeholder_heavy = sum(
            1
            for result in sub_results
            if any(reference.startswith("placeholder:") for reference in result.evidence_refs)
        )
        default_heavy = sum(1 for result in sub_results if result.used_default_data)
        coverage = with_evidence / total
        placeholder_ratio = placeholder_heavy / total
        score = clamp((coverage * 0.7) - (placeholder_ratio * 0.3) - ((default_heavy / total) * 0.2), 0.0, 1.0)

        if score >= 0.65:
            status = "pass"
        elif score >= 0.4:
            status = "warning"
        else:
            status = "review"

        details = [
            f"Evidence coverage across sub-agents: {coverage:.0%}.",
            f"Placeholder-reference ratio: {placeholder_ratio:.0%}.",
            f"Sub-agents running on default seed data: {default_heavy}/{total}.",
        ]
        summary = (
            "Reference validation checks whether the agent outputs are grounded in cited evidence "
            "instead of only seed placeholders."
        )
        return ValidationResult(
            name="Reference Validation",
            status=status,
            score=score,
            summary=summary,
            details=details,
        )


class ConsistencyValidationAgent:
    async def validate(self, factor_results: Sequence[FactorResult]) -> ValidationResult:
        await asyncio.sleep(0)
        by_key = {result.factor_key: result for result in factor_results}
        issues: List[str] = []

        policy = by_key["policy"].score
        economic = by_key["economic"].score
        political = by_key["political"].score
        environmental = by_key["environmental"].score
        geographical = by_key["geographical"].score
        transboundary = by_key["transboundary"].score

        if policy >= 0.2 and economic <= -0.2:
            issues.append("Policy ambition is outpacing economic alignment and may not be landing in budgets or industry.")
        if political <= -0.2 and policy >= 0.2:
            issues.append("Policy intent may face implementation friction because political stability is weaker than policy design.")
        if environmental <= -0.2 and geographical <= -0.2:
            issues.append("Physical climate stress is being compounded by geographic exposure.")
        if transboundary <= -0.2 and environmental >= 0.1:
            issues.append("Domestic environmental gains remain exposed to regional spillovers or imported risk.")

        low_signal_factors = [
            factor.label
            for factor in factor_results
            if sum(1 for sub_result in factor.sub_results if sub_result.used_default_data) >= 4
        ]
        for factor_name in low_signal_factors:
            issues.append(f"{factor_name} still depends heavily on default seed data and needs stronger country-specific signals.")

        score = clamp(1.0 - (0.18 * len(issues)), 0.0, 1.0)
        if score >= 0.7:
            status = "pass"
        elif score >= 0.45:
            status = "warning"
        else:
            status = "review"

        summary = "Consistency validation looks for contradictions between factors and for coverage gaps that can distort synthesis."
        return ValidationResult(
            name="Consistency Validation",
            status=status,
            score=score,
            summary=summary,
            details=issues or ["No major cross-factor contradictions detected in the current signal set."],
        )


class FinalSynthesisAgent:
    def synthesize(
        self,
        country: CountryProfile,
        factor_results: Sequence[FactorResult],
        validations: Sequence[ValidationResult],
    ) -> ClimateDirection:
        by_key = {result.factor_key: result for result in factor_results}
        weighted_total = sum(by_key[spec.key].score * spec.weight for spec in FACTOR_SPECS)
        total_weight = sum(spec.weight for spec in FACTOR_SPECS)
        baseline_score = weighted_total / total_weight

        governance_readiness = mean([by_key["political"].score, by_key["policy"].score])
        transition_momentum = mean(
            [by_key["policy"].score, by_key["economic"].score, by_key["transboundary"].score]
        )
        physical_risk = clamp(-mean([by_key["environmental"].score, by_key["geographical"].score]), 0.0, 1.0)
        transboundary_pressure = clamp(-by_key["transboundary"].score, 0.0, 1.0)

        interaction_adjustment = 0.0
        if governance_readiness >= 0.25 and transition_momentum >= 0.2:
            interaction_adjustment += 0.08
        if by_key["environmental"].score <= -0.25 and by_key["geographical"].score <= -0.25:
            interaction_adjustment -= 0.1
        if by_key["economic"].score <= -0.25 and by_key["policy"].score >= 0.2:
            interaction_adjustment -= 0.05

        validation_penalty = mean((1.0 - validation.score) for validation in validations) * 0.1
        overall_score = clamp(baseline_score + interaction_adjustment - validation_penalty)
        direction = overall_direction_label(overall_score)

        worst_sub_agents = sorted(
            [sub_result for factor in factor_results for sub_result in factor.sub_results],
            key=lambda result: result.score,
        )[:3]
        investment_priorities = [
            recommendation_for(sub_result.sub_agent_key) for sub_result in worst_sub_agents
        ]

        summary = (
            f"{country.name} is on a {direction} trajectory. Governance readiness is "
            f"{strength_label(governance_readiness)}, transition momentum is {strength_label(transition_momentum)}, "
            f"and physical risk is {'high' if physical_risk >= 0.45 else 'moderate' if physical_risk >= 0.1 else 'lower'}."
        )

        return ClimateDirection(
            overall_score=overall_score,
            direction=direction,
            governance_readiness=governance_readiness,
            transition_momentum=transition_momentum,
            physical_risk=physical_risk,
            transboundary_pressure=transboundary_pressure,
            summary=summary,
            investment_priorities=investment_priorities,
        )


class ClimateOrchestrator:
    def __init__(self, repository: ClimateSignalRepository) -> None:
        self.repository = repository
        self.factor_agents = [FactorAgent(spec) for spec in FACTOR_SPECS]
        self.reference_validator = ReferenceValidationAgent()
        self.consistency_validator = ConsistencyValidationAgent()
        self.final_synthesis = FinalSynthesisAgent()

    async def run(self, country_codes: Iterable[str] | None = None) -> List[CountryClimateReport]:
        profiles = self.repository.list_profiles(country_codes)
        reports = await asyncio.gather(*(self._run_country(profile) for profile in profiles))
        return list(reports)

    async def _run_country(self, country: CountryProfile) -> CountryClimateReport:
        signals = self.repository.signals_for(country.code)
        factor_results = await asyncio.gather(
            *(agent.analyze(country, signals) for agent in self.factor_agents)
        )
        validations = await asyncio.gather(
            self.reference_validator.validate(factor_results),
            self.consistency_validator.validate(factor_results),
        )
        final_direction = self.final_synthesis.synthesize(country, factor_results, validations)
        return CountryClimateReport(
            country=country,
            factor_results=list(factor_results),
            validations=list(validations),
            final_direction=final_direction,
        )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the climate multi-agent scaffold over the configured country cohorts."
    )
    parser.add_argument(
        "--profiles",
        default="data/country_profiles.json",
        help="Path to country profile JSON.",
    )
    parser.add_argument(
        "--signals",
        default="data/sample_country_signals.json",
        help="Path to normalized signal JSON.",
    )
    parser.add_argument(
        "--country",
        action="append",
        dest="countries",
        help="Country code to run. Repeat to run a subset.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON instead of the text renderer.",
    )
    return parser
