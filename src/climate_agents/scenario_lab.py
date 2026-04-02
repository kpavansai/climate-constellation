from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Sequence

from .country_lab import build_country_lab, build_linkages, factor_by_key, pretty_signal_label
from .models import CountryClimateReport, CountryProfile, SignalSnapshot, clamp
from .orchestrator import ClimateOrchestrator
from .repository import ClimateSignalRepository
from .specs import FACTOR_SPECS


FACTOR_LABELS = {spec.key: spec.label for spec in FACTOR_SPECS}
FACTOR_SIGNAL_KEYS = {
    spec.key: [signal_key for sub_agent in spec.sub_agents for signal_key in sub_agent.signal_keys]
    for spec in FACTOR_SPECS
}
SIGNAL_TO_FACTOR = {
    signal_key: spec.key
    for spec in FACTOR_SPECS
    for sub_agent in spec.sub_agents
    for signal_key in sub_agent.signal_keys
}

COUNTRY_ALIAS_OVERRIDES = {
    "USA": ["us", "u.s.", "america", "united states of america"],
    "KOR": ["south korea", "republic of korea", "korea"],
    "VNM": ["vietnam", "viet nam"],
    "RUS": ["russia", "russian federation"],
}

FACTOR_HINTS = {
    "political": ["political", "government", "instability", "election", "regime", "unrest"],
    "policy": ["policy", "bill", "bills", "law", "laws", "regulation", "implementation"],
    "economic": ["budget", "subsidy", "spending", "economic", "industry", "investment"],
    "environmental": [
        "environment",
        "temperature",
        "warming",
        "heat",
        "flood",
        "forest",
        "desertification",
        "drought",
        "ocean",
        "emissions",
    ],
    "geographical": ["geography", "coast", "coastal", "river", "basin", "migration", "displacement"],
    "transboundary": ["cross-border", "transboundary", "spillover", "neighboring", "shared basin", "supply chain"],
}

SIGNAL_HINTS = {
    "governance_stability": ["stability", "instability", "political instability", "government stability"],
    "conflict_pressure": ["conflict", "war", "security", "violence"],
    "legislative_momentum": ["bills passed", "legislative", "law", "laws", "parliament"],
    "implementation_delivery": ["implementation", "delivery", "execution"],
    "green_budget_priority": ["green budget", "budget allocation", "budget priority"],
    "fossil_lock_in": ["coal", "oil", "gas", "fossil", "thermal"],
    "industrial_expansion_pressure": ["industrial", "industry", "manufacturing", "cement", "steel"],
    "clean_investment_momentum": ["renewable", "solar", "wind", "clean investment"],
    "adaptation_spending": ["adaptation", "resilience spending", "loss and damage"],
    "warming_and_temperature_pressure": ["temperature", "warming", "heat", "heatwave", "global temperature"],
    "forest_and_land_change": ["forest", "deforestation", "land degradation", "desertification"],
    "water_and_ocean_stress": ["water", "river", "ocean", "sea", "drought", "currents"],
    "disaster_extremes": ["flood", "cyclone", "extreme weather", "storm", "wildfire", "disaster"],
    "environmental_governance": ["environmental policy", "environmental governance", "protection plan"],
    "terrain_fragility": ["terrain", "landslide", "slope", "topology"],
    "watershed_dependence": ["watershed", "river system", "basin"],
    "coastal_exposure": ["coastal", "sea level", "storm surge"],
    "mobility_and_displacement": ["migration", "relocation", "displacement"],
    "urban_land_pressure": ["urbanization", "sprawl", "urban heat"],
    "imported_emissions_exposure": ["imported emissions", "imports"],
    "exported_pollution_footprint": ["exported pollution", "exports"],
    "shared_basin_dependency": ["shared basin", "upstream", "downstream"],
    "regional_hazard_propagation": ["regional hazard", "cross-border flood", "regional smoke"],
    "supply_chain_climate_leakage": ["supply chain", "leakage", "outsourced emissions"],
    "climate_diplomacy": ["climate diplomacy", "cop", "climate talks", "negotiation"],
}

NEGATIVE_SIGNAL_KEYS = {
    "conflict_pressure",
    "fossil_lock_in",
    "industrial_expansion_pressure",
    "warming_and_temperature_pressure",
    "water_and_ocean_stress",
    "disaster_extremes",
    "terrain_fragility",
    "watershed_dependence",
    "coastal_exposure",
    "mobility_and_displacement",
    "urban_land_pressure",
    "imported_emissions_exposure",
    "exported_pollution_footprint",
    "shared_basin_dependency",
    "regional_hazard_propagation",
    "supply_chain_climate_leakage",
}

NEGATIVE_CUES = {
    "instability",
    "unrest",
    "conflict",
    "collapse",
    "shock",
    "pressure",
    "stress",
    "flood",
    "flooding",
    "heat",
    "heatwave",
    "warming",
    "drought",
    "cyclone",
    "wildfire",
    "emissions",
    "pollution",
    "deforestation",
    "desertification",
    "risk",
}
POSITIVE_CUES = {
    "stability",
    "resilience",
    "adaptation",
    "renewable",
    "clean",
    "restoration",
    "protection",
    "enforcement",
    "mitigation",
    "solar",
    "wind",
}
INCREASE_CUES = {"increase", "increases", "rise", "rises", "higher", "more", "boost", "expand", "grows"}
DECREASE_CUES = {"decrease", "decreases", "reduce", "reduces", "lower", "less", "cut", "fall", "falls"}
SEVERITY_CUES = {
    "severe": 0.45,
    "sharp": 0.34,
    "major": 0.3,
    "significant": 0.28,
    "moderate": 0.2,
    "slight": 0.1,
    "minor": 0.08,
}

INTRA_FACTOR_PROPAGATION = {
    "political": {"policy": 0.4, "economic": 0.18, "transboundary": 0.2},
    "policy": {"economic": 0.28, "transboundary": 0.16, "political": 0.1},
    "economic": {"policy": 0.14, "environmental": 0.18, "transboundary": 0.24},
    "environmental": {"geographical": 0.42, "transboundary": 0.24, "economic": 0.08},
    "geographical": {"environmental": 0.28, "transboundary": 0.12},
    "transboundary": {"environmental": 0.16, "economic": 0.12, "policy": 0.08},
}

SPILLOVER_PROPAGATION = {
    "political": {"transboundary": 0.3, "policy": 0.08},
    "policy": {"transboundary": 0.2, "economic": 0.08},
    "economic": {"transboundary": 0.35, "environmental": 0.12, "economic": 0.06},
    "environmental": {"environmental": 0.32, "geographical": 0.18, "transboundary": 0.22},
    "geographical": {"environmental": 0.18, "transboundary": 0.12},
    "transboundary": {"transboundary": 0.4, "environmental": 0.18},
}

PATHWAY_TEXT = {
    "political": "governance instability can slow climate delivery, weaken regional coordination, and tighten adaptation capacity",
    "policy": "policy reversals or stronger regulations can alter investment direction, implementation confidence, and regional transition signals",
    "economic": "budget and industrial shifts can change emissions lock-in, trade leakage, and adaptation financing",
    "environmental": "heat, flood, land, and water stress can spill across shared systems and amplify physical climate exposure",
    "geographical": "coasts, river basins, terrain, and migration corridors can transmit vulnerability across borders",
    "transboundary": "shared basins, outsourced emissions, and regional hazards can propagate climate pressure across countries",
}


@dataclass
class ScenarioRequest:
    mode: str
    prompt: str = ""
    source_country_code: str = ""
    focus_country_code: str = ""
    factor_key: str = "political"
    signal_key: str | None = None
    delta: float = -0.2
    title: str = ""
    assumptions: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "prompt": self.prompt,
            "source_country_code": self.source_country_code,
            "focus_country_code": self.focus_country_code,
            "factor_key": self.factor_key,
            "signal_key": self.signal_key,
            "delta": round(self.delta, 3),
            "title": self.title,
            "assumptions": list(self.assumptions),
        }


class ScenarioRepository:
    def __init__(
        self,
        base_repository: ClimateSignalRepository,
        overrides: Dict[str, Dict[str, SignalSnapshot]],
        metadata: dict | None = None,
    ) -> None:
        self._base_repository = base_repository
        self._overrides = overrides
        self._metadata = metadata or base_repository.metadata

    @property
    def profiles(self) -> List[CountryProfile]:
        return self._base_repository.profiles

    @property
    def metadata(self) -> dict:
        return json.loads(json.dumps(self._metadata))

    def list_profiles(self, country_codes: Iterable[str] | None = None) -> List[CountryProfile]:
        return self._base_repository.list_profiles(country_codes)

    def signals_for(self, country_code: str) -> Dict[str, SignalSnapshot]:
        country_code = country_code.upper()
        if country_code in self._overrides:
            return {key: value for key, value in self._overrides[country_code].items()}
        return self._base_repository.signals_for(country_code)


def clone_signal(snapshot: SignalSnapshot, note: str | None = None) -> SignalSnapshot:
    combined_note = snapshot.note
    if note:
        combined_note = f"{snapshot.note} {note}".strip() if snapshot.note else note
    return SignalSnapshot(
        key=snapshot.key,
        historical=snapshot.historical,
        current=snapshot.current,
        trajectory=snapshot.trajectory,
        note=combined_note,
        evidence_refs=list(snapshot.evidence_refs),
        is_default=snapshot.is_default,
    )


def country_aliases(profile: CountryProfile) -> List[str]:
    values = {
        profile.code.lower(),
        profile.name.lower(),
        profile.name.lower().replace("-", " "),
    }
    values.update(COUNTRY_ALIAS_OVERRIDES.get(profile.code, []))
    return sorted(value.strip() for value in values if value.strip())


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def detect_country_code(
    text: str,
    profiles: Sequence[CountryProfile],
) -> str | None:
    for profile in profiles:
        for alias in country_aliases(profile):
            if re.search(rf"\b{re.escape(alias)}\b", text):
                return profile.code
    return None


def detect_signal_key(text: str) -> str | None:
    for signal_key, phrases in SIGNAL_HINTS.items():
        if any(phrase in text for phrase in phrases):
            return signal_key
    return None


def detect_factor_key(text: str, signal_key: str | None = None) -> str:
    if signal_key:
        return SIGNAL_TO_FACTOR.get(signal_key, "political")
    for factor_key, phrases in FACTOR_HINTS.items():
        if any(phrase in text for phrase in phrases):
            return factor_key
    if "instability" in text or "government" in text:
        return "political"
    if any(word in text for word in ("heat", "flood", "temperature", "forest")):
        return "environmental"
    return "political"


def parse_numeric_delta(text: str) -> float | None:
    match = re.search(
        r"(?:by|of|around|roughly)\s+([+-]?\d+(?:\.\d+)?)\s*(%?)",
        text,
    )
    if not match:
        return None
    value = float(match.group(1))
    if match.group(2) == "%" or abs(value) > 1:
        value /= 100.0
    return clamp(abs(value), 0.02, 0.75)


def derive_delta_sign(text: str, signal_key: str | None) -> int:
    negative_orientation = signal_key in NEGATIVE_SIGNAL_KEYS if signal_key else False
    has_increase = any(cue in text for cue in INCREASE_CUES)
    has_decrease = any(cue in text for cue in DECREASE_CUES)

    if has_increase and negative_orientation:
        return -1
    if has_decrease and negative_orientation:
        return 1
    if has_increase:
        return 1
    if has_decrease:
        return -1
    if any(cue in text for cue in NEGATIVE_CUES):
        return -1
    if any(cue in text for cue in POSITIVE_CUES):
        return 1
    return -1


def derive_delta_magnitude(text: str) -> float:
    explicit = parse_numeric_delta(text)
    if explicit is not None:
        return explicit
    for cue, value in SEVERITY_CUES.items():
        if cue in text:
            return value
    return 0.22


def parse_scenario_prompt(
    prompt: str,
    profiles: Sequence[CountryProfile],
    default_country_code: str | None = None,
    default_focus_code: str | None = None,
) -> ScenarioRequest:
    text = normalize_text(prompt)
    assumptions: List[str] = []
    signal_key = detect_signal_key(text)
    factor_key = detect_factor_key(text, signal_key)
    source_country_code = detect_country_code(text, profiles)
    if not source_country_code:
        source_country_code = (default_country_code or profiles[0].code).upper()
        assumptions.append(f"No source country was detected, so the scenario anchored to {source_country_code}.")
    focus_country_code = source_country_code
    focus_match = re.search(r"(?:for|in|near|impact on|affecting)\s+([a-z .-]+)", text)
    if focus_match:
        detected_focus = detect_country_code(focus_match.group(1), profiles)
        if detected_focus:
            focus_country_code = detected_focus
    if not focus_country_code and default_focus_code:
        focus_country_code = default_focus_code.upper()
    delta = derive_delta_magnitude(text) * derive_delta_sign(text, signal_key)
    if not prompt.strip():
        assumptions.append("Prompt was empty, so a default stress scenario was created from the manual context.")

    label = pretty_signal_label(signal_key) if signal_key else FACTOR_LABELS.get(factor_key, factor_key.title())
    title = f"{label} scenario in {source_country_code}"
    if delta <= 0:
        title = f"{label} shock in {source_country_code}"

    return ScenarioRequest(
        mode="prompt",
        prompt=prompt.strip(),
        source_country_code=source_country_code,
        focus_country_code=focus_country_code or source_country_code,
        factor_key=factor_key,
        signal_key=signal_key,
        delta=clamp(delta, -0.75, 0.75),
        title=title,
        assumptions=assumptions,
    )


def build_manual_request(
    source_country_code: str,
    focus_country_code: str,
    factor_key: str,
    delta: float,
    signal_key: str | None = None,
) -> ScenarioRequest:
    source_country_code = source_country_code.upper()
    focus_country_code = (focus_country_code or source_country_code).upper()
    label = pretty_signal_label(signal_key) if signal_key else FACTOR_LABELS.get(factor_key, factor_key.title())
    title = f"Manual {label} adjustment in {source_country_code}"
    return ScenarioRequest(
        mode="manual",
        source_country_code=source_country_code,
        focus_country_code=focus_country_code,
        factor_key=factor_key,
        signal_key=signal_key or None,
        delta=clamp(float(delta), -0.75, 0.75),
        title=title,
    )


def bundle_reports(
    reports: Sequence[CountryClimateReport],
    repository,
    requested_codes: Sequence[str] | None = None,
) -> dict:
    requested = [code.upper() for code in requested_codes] if requested_codes else None
    metadata = repository.metadata
    return {
        "countries_requested": requested or "all",
        "report_count": len(reports),
        "metadata": metadata,
        "global_temperature": build_global_temperature_indicator(reports),
        "country_labs": {
            report.country.code: build_country_lab(report, repository.signals_for(report.country.code))
            for report in reports
        },
        "linkages": build_linkages(reports),
        "reports": [report.to_dict() for report in reports],
    }


async def build_report_bundle(
    orchestrator: ClimateOrchestrator,
    repository,
    country_codes: Sequence[str] | None = None,
) -> dict:
    reports = await orchestrator.run(country_codes)
    return bundle_reports(reports, repository, country_codes)


def country_weight(profile: CountryProfile) -> float:
    weight = 1.0
    if "major-emitter" in profile.groups:
        weight += 0.45
    if "major-consumer" in profile.groups:
        weight += 0.15
    if "future-contributor" in profile.groups:
        weight += 0.2
    if "major-waste-producer" in profile.groups:
        weight += 0.1
    if "vulnerable" in profile.groups:
        weight += 0.2
    return weight


def build_global_temperature_indicator(reports: Sequence[CountryClimateReport]) -> dict:
    if not reports:
        return {
            "label": "Model-derived global temperature indicator",
            "pressure_index": 0.0,
            "estimated_warming_c": 1.1,
            "confidence_note": "No countries are selected, so the indicator is resting at its floor.",
        }

    weighted_total = 0.0
    total_weight = 0.0
    for report in reports:
        weight = country_weight(report.country)
        pressure = (
            max(0.0, -report.final_direction.overall_score) * 0.45
            + report.final_direction.physical_risk * 0.3
            + report.final_direction.transboundary_pressure * 0.18
            + max(0.0, -report.final_direction.transition_momentum) * 0.07
        )
        weighted_total += pressure * weight
        total_weight += weight

    pressure_index = round(weighted_total / max(total_weight, 1e-6), 3)
    estimated_warming_c = round(1.1 + (pressure_index * 0.9), 2)
    band = (
        "cooling relative to current pressure"
        if pressure_index <= 0.2
        else "elevated warming pressure"
        if pressure_index <= 0.45
        else "high warming pressure"
    )
    return {
        "label": "Model-derived global temperature indicator",
        "pressure_index": pressure_index,
        "estimated_warming_c": estimated_warming_c,
        "band": band,
        "confidence_note": (
            "This is a model-derived directional indicator built from climate pressure, physical risk, "
            "transition momentum, and spillover stress across the selected countries. It is not an observed temperature reading."
        ),
    }


def report_map(reports: Sequence[CountryClimateReport]) -> Dict[str, CountryClimateReport]:
    return {report.country.code: report for report in reports}


def baseline_pair_strength(
    source_report: CountryClimateReport,
    target_report: CountryClimateReport,
) -> float:
    strength = (
        source_report.final_direction.transboundary_pressure * 0.4
        + target_report.final_direction.physical_risk * 0.32
        + target_report.final_direction.transboundary_pressure * 0.18
        + max(0.0, -source_report.final_direction.overall_score) * 0.1
    )
    curated_bonus = 0.15 if any(
        linkage["id"] == f"{source_report.country.code}-{target_report.country.code}"
        for linkage in build_linkages([source_report, target_report])
    ) else 0.0
    return clamp(strength + curated_bonus, 0.0, 1.0)


def apply_signal_delta(snapshot: SignalSnapshot, delta: float, reason: str) -> SignalSnapshot:
    return SignalSnapshot(
        key=snapshot.key,
        historical=clamp(snapshot.historical + (delta * 0.2)),
        current=clamp(snapshot.current + (delta * 0.75)),
        trajectory=clamp(snapshot.trajectory + (delta * 0.45)),
        note=f"{snapshot.note} Scenario adjustment: {reason}.".strip(),
        evidence_refs=list(snapshot.evidence_refs),
        is_default=snapshot.is_default,
    )


def top_changes_for_country(
    baseline_report: CountryClimateReport,
    scenario_report: CountryClimateReport,
) -> List[dict]:
    base_factors = factor_by_key(baseline_report.factor_results)
    scenario_factors = factor_by_key(scenario_report.factor_results)
    changes = []
    for factor_key, scenario_factor in scenario_factors.items():
        baseline_factor = base_factors[factor_key]
        delta = round(scenario_factor.score - baseline_factor.score, 3)
        if abs(delta) >= 0.01:
            changes.append(
                {
                    "factor_key": factor_key,
                    "label": scenario_factor.label,
                    "delta": delta,
                    "direction": "improving" if delta > 0 else "worsening",
                }
            )
    return sorted(changes, key=lambda item: abs(item["delta"]), reverse=True)


def country_delta_cards(
    baseline_reports: Sequence[CountryClimateReport],
    scenario_reports: Sequence[CountryClimateReport],
    source_country_code: str,
) -> List[dict]:
    baseline = report_map(baseline_reports)
    scenario = report_map(scenario_reports)
    cards = []
    for country_code, scenario_report in scenario.items():
        baseline_report = baseline[country_code]
        factor_changes = top_changes_for_country(baseline_report, scenario_report)
        overall_delta = round(
            scenario_report.final_direction.overall_score - baseline_report.final_direction.overall_score,
            3,
        )
        cards.append(
            {
                "country_code": country_code,
                "country_name": scenario_report.country.name,
                "role": "direct" if country_code == source_country_code else "spillover",
                "overall_delta": overall_delta,
                "transition_delta": round(
                    scenario_report.final_direction.transition_momentum
                    - baseline_report.final_direction.transition_momentum,
                    3,
                ),
                "physical_risk_delta": round(
                    scenario_report.final_direction.physical_risk
                    - baseline_report.final_direction.physical_risk,
                    3,
                ),
                "transboundary_delta": round(
                    scenario_report.final_direction.transboundary_pressure
                    - baseline_report.final_direction.transboundary_pressure,
                    3,
                ),
                "top_factor_changes": factor_changes[:3],
            }
        )
    return sorted(cards, key=lambda item: abs(item["overall_delta"]), reverse=True)


def build_local_lens(
    baseline_reports: Sequence[CountryClimateReport],
    scenario_reports: Sequence[CountryClimateReport],
    request: ScenarioRequest,
) -> dict:
    baseline = report_map(baseline_reports)[request.focus_country_code]
    scenario = report_map(scenario_reports)[request.focus_country_code]
    top_changes = top_changes_for_country(baseline, scenario)[:3]
    directness = "direct" if request.focus_country_code == request.source_country_code else "spillover"
    biggest = top_changes[0]["label"] if top_changes else "overall system pressure"
    climate_condition = (
        "local climate pressure eases"
        if scenario.final_direction.overall_score > baseline.final_direction.overall_score
        else "local climate pressure rises"
    )
    return {
        "country_code": request.focus_country_code,
        "country_name": scenario.country.name,
        "directness": directness,
        "headline": f"{scenario.country.name} local lens",
        "summary": (
            f"In {scenario.country.name}, the simulated change mainly moves through {biggest}. "
            f"In this run, {climate_condition} and the strongest local shift is "
            f"{top_changes[0]['delta']:+.2f} in {biggest}." if top_changes else
            f"In {scenario.country.name}, the scenario does not materially change the local factor profile."
        ),
        "top_factor_changes": top_changes,
    }


def build_impact_network(
    baseline_reports: Sequence[CountryClimateReport],
    scenario_reports: Sequence[CountryClimateReport],
    request: ScenarioRequest,
) -> List[dict]:
    baseline = report_map(baseline_reports)
    scenario = report_map(scenario_reports)
    source_baseline = baseline[request.source_country_code]
    source_scenario = scenario[request.source_country_code]
    network = []

    for target_code, target_scenario in scenario.items():
        if target_code == request.source_country_code:
            continue
        target_baseline = baseline[target_code]
        strength_before = baseline_pair_strength(source_baseline, target_baseline)
        strength_after = baseline_pair_strength(source_scenario, target_scenario)
        change = round(strength_after - strength_before, 3)
        top_changes = top_changes_for_country(target_baseline, target_scenario)
        network.append(
            {
                "id": f"{request.source_country_code}-{target_code}",
                "source_code": request.source_country_code,
                "source_name": source_scenario.country.name,
                "target_code": target_code,
                "target_name": target_scenario.country.name,
                "strength_before": round(strength_before, 3),
                "strength_after": round(strength_after, 3),
                "strength_delta": change,
                "headline": (
                    f"{source_scenario.country.name} -> {target_scenario.country.name}: "
                    f"{FACTOR_LABELS[request.factor_key]} shift"
                ),
                "pathway": PATHWAY_TEXT[request.factor_key],
                "top_target_change": top_changes[0] if top_changes else None,
            }
        )

    return sorted(network, key=lambda item: abs(item["strength_delta"]), reverse=True)


def build_scenario_response_text(
    request: ScenarioRequest,
    temperature: dict,
    country_cards: Sequence[dict],
    focus_country_name: str,
) -> str:
    source_name = next((card["country_name"] for card in country_cards if card["country_code"] == request.source_country_code), request.source_country_code)
    top_spillovers = [card["country_name"] for card in country_cards if card["country_code"] != request.source_country_code][:2]
    warming_delta = temperature["delta_estimated_warming_c"]
    direction = "up" if warming_delta > 0 else "down" if warming_delta < 0 else "sideways"
    spillover_text = ", ".join(top_spillovers) if top_spillovers else "the wider cohort"
    label = pretty_signal_label(request.signal_key) if request.signal_key else FACTOR_LABELS[request.factor_key]
    return (
        f"Simulating {label.lower()} in {source_name} pushes the model-derived global temperature indicator {direction} "
        f"by {warming_delta:+.2f} C equivalent across the selected cohort. "
        f"The strongest downstream movement shows up in {spillover_text}, while the local lens for {focus_country_name} "
        f"tracks how governance, spillovers, and physical climate stress combine in the scenario."
    )


def build_temperature_delta(
    baseline_reports: Sequence[CountryClimateReport],
    scenario_reports: Sequence[CountryClimateReport],
) -> dict:
    baseline = build_global_temperature_indicator(baseline_reports)
    scenario = build_global_temperature_indicator(scenario_reports)
    return {
        "label": baseline["label"],
        "baseline_pressure_index": baseline["pressure_index"],
        "scenario_pressure_index": scenario["pressure_index"],
        "delta_pressure_index": round(scenario["pressure_index"] - baseline["pressure_index"], 3),
        "baseline_estimated_warming_c": baseline["estimated_warming_c"],
        "scenario_estimated_warming_c": scenario["estimated_warming_c"],
        "delta_estimated_warming_c": round(
            scenario["estimated_warming_c"] - baseline["estimated_warming_c"],
            2,
        ),
        "confidence_note": baseline["confidence_note"],
        "band": scenario["band"],
    }


def build_adjustment_map(
    request: ScenarioRequest,
    country_codes: Sequence[str],
    baseline_reports: Sequence[CountryClimateReport],
) -> tuple[Dict[str, Dict[str, float]], Dict[str, List[str]]]:
    signal_deltas: Dict[str, Dict[str, float]] = {
        country_code: {} for country_code in country_codes
    }
    reasons: Dict[str, List[str]] = {country_code: [] for country_code in country_codes}
    baseline = report_map(baseline_reports)

    def add_signal_delta(country_code: str, signal_key: str, delta: float, reason: str) -> None:
        signal_deltas.setdefault(country_code, {})
        signal_deltas[country_code][signal_key] = signal_deltas[country_code].get(signal_key, 0.0) + delta
        reasons.setdefault(country_code, [])
        reasons[country_code].append(reason)

    def add_factor_delta(country_code: str, factor_key: str, delta: float, reason: str, signal_key: str | None = None) -> None:
        keys = [signal_key] if signal_key else FACTOR_SIGNAL_KEYS[factor_key]
        for key in keys:
            add_signal_delta(country_code, key, delta, reason)

    source_code = request.source_country_code
    label = pretty_signal_label(request.signal_key) if request.signal_key else FACTOR_LABELS[request.factor_key]
    add_factor_delta(
        source_code,
        request.factor_key,
        request.delta,
        f"{label} changed {request.delta:+.2f} from the scenario request",
        signal_key=request.signal_key,
    )

    for related_factor, coefficient in INTRA_FACTOR_PROPAGATION.get(request.factor_key, {}).items():
        add_factor_delta(
            source_code,
            related_factor,
            request.delta * coefficient,
            f"{FACTOR_LABELS[request.factor_key]} propagated into {FACTOR_LABELS[related_factor]}",
        )

    source_report = baseline[source_code]
    for target_code in country_codes:
        if target_code == source_code:
            continue
        target_report = baseline[target_code]
        linkage_strength = baseline_pair_strength(source_report, target_report)
        if linkage_strength <= 0:
            continue
        for impacted_factor, coefficient in SPILLOVER_PROPAGATION.get(request.factor_key, {}).items():
            spill_delta = request.delta * linkage_strength * coefficient
            add_factor_delta(
                target_code,
                impacted_factor,
                spill_delta,
                (
                    f"Spillover from {source_code} {FACTOR_LABELS[request.factor_key].lower()} shift "
                    f"with linkage strength {linkage_strength:.2f}"
                ),
            )

    return signal_deltas, reasons


def apply_adjustments(
    repository: ClimateSignalRepository,
    country_codes: Sequence[str],
    signal_deltas: Dict[str, Dict[str, float]],
    reasons: Dict[str, List[str]],
) -> Dict[str, Dict[str, SignalSnapshot]]:
    overrides: Dict[str, Dict[str, SignalSnapshot]] = {}
    for country_code in country_codes:
        base_signals = repository.signals_for(country_code)
        overrides[country_code] = {key: clone_signal(snapshot) for key, snapshot in base_signals.items()}
        for signal_key, delta in signal_deltas.get(country_code, {}).items():
            snapshot = overrides[country_code].get(signal_key)
            if not snapshot:
                continue
            reason = reasons.get(country_code, ["Scenario adjustment applied"])[0]
            bounded_delta = clamp(delta, -0.8, 0.8)
            overrides[country_code][signal_key] = apply_signal_delta(snapshot, bounded_delta, reason)
    return overrides


def unique_codes(codes: Iterable[str]) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for code in codes:
        upper = code.upper()
        if upper and upper not in seen:
            seen.add(upper)
            ordered.append(upper)
    return ordered


def resolve_scenario_request(
    repository: ClimateSignalRepository,
    payload: dict | None,
) -> tuple[ScenarioRequest, List[str]]:
    payload = payload or {}
    selected_codes = unique_codes(payload.get("countries") or [])
    profiles = repository.profiles
    default_country = selected_codes[0] if selected_codes else profiles[0].code
    default_focus = selected_codes[1] if len(selected_codes) > 1 else default_country

    mode = str(payload.get("mode") or ("prompt" if str(payload.get("prompt") or "").strip() else "manual")).lower()
    if mode == "manual":
        source_country = str(payload.get("source_country") or default_country).upper()
        focus_country = str(payload.get("focus_country") or default_focus).upper()
        factor_key = str(payload.get("factor") or "political").lower()
        signal_key = str(payload.get("signal_key") or "").strip() or None
        delta = float(payload.get("delta") if payload.get("delta") is not None else -0.2)
        request = build_manual_request(
            source_country_code=source_country,
            focus_country_code=focus_country,
            factor_key=factor_key if factor_key in FACTOR_LABELS else "political",
            delta=delta,
            signal_key=signal_key,
        )
    else:
        request = parse_scenario_prompt(
            str(payload.get("prompt") or ""),
            profiles=profiles,
            default_country_code=str(payload.get("source_country") or default_country),
            default_focus_code=str(payload.get("focus_country") or default_focus),
        )
        request.focus_country_code = str(payload.get("focus_country") or request.focus_country_code).upper()

    requested_codes = unique_codes(selected_codes + [request.source_country_code, request.focus_country_code])
    return request, requested_codes


async def run_scenario_analysis(
    orchestrator: ClimateOrchestrator,
    repository: ClimateSignalRepository,
    payload: dict | None,
) -> dict:
    request, requested_codes = resolve_scenario_request(repository, payload)
    baseline_reports = await orchestrator.run(requested_codes)
    signal_deltas, reasons = build_adjustment_map(request, requested_codes, baseline_reports)
    scenario_overrides = apply_adjustments(repository, requested_codes, signal_deltas, reasons)

    scenario_metadata = repository.metadata
    scenario_metadata["scenario"] = {
        "mode": request.mode,
        "title": request.title,
        "source_country_code": request.source_country_code,
        "focus_country_code": request.focus_country_code,
        "factor_key": request.factor_key,
        "signal_key": request.signal_key,
        "delta": round(request.delta, 3),
    }
    scenario_repository = ScenarioRepository(repository, scenario_overrides, metadata=scenario_metadata)
    scenario_orchestrator = ClimateOrchestrator(scenario_repository)
    scenario_reports = await scenario_orchestrator.run(requested_codes)

    baseline_bundle = bundle_reports(baseline_reports, repository, requested_codes)
    scenario_bundle = bundle_reports(scenario_reports, scenario_repository, requested_codes)
    temperature = build_temperature_delta(baseline_reports, scenario_reports)
    country_cards = country_delta_cards(baseline_reports, scenario_reports, request.source_country_code)
    impact_network = build_impact_network(baseline_reports, scenario_reports, request)
    local_lens = build_local_lens(baseline_reports, scenario_reports, request)

    return {
        "request": request.to_dict(),
        "baseline": baseline_bundle,
        "scenario": scenario_bundle,
        "temperature": temperature,
        "country_impacts": country_cards,
        "impact_network": impact_network,
        "local_lens": local_lens,
        "response_text": build_scenario_response_text(
            request=request,
            temperature=temperature,
            country_cards=country_cards,
            focus_country_name=local_lens["country_name"],
        ),
    }


def run_scenario_analysis_sync(
    orchestrator: ClimateOrchestrator,
    repository: ClimateSignalRepository,
    payload: dict | None,
) -> dict:
    return asyncio.run(run_scenario_analysis(orchestrator, repository, payload))
