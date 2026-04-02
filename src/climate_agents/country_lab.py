from __future__ import annotations

from typing import Dict, List, Sequence
from urllib.parse import urlparse

from .domestic_registry import COUNTRY_SOURCE_GROUPS
from .models import CountryClimateReport, FactorResult, SignalSnapshot, ValidationResult, clamp
from .specs import FACTOR_SPECS


SIGNAL_LABEL_OVERRIDES = {
    "governance_stability": "Governance Stability",
    "administrative_capacity": "Administrative Capacity",
    "policy_continuity": "Policy Continuity",
    "policy_predictability": "Policy Predictability",
    "implementation_delivery": "Implementation Delivery",
    "legislative_momentum": "Legislative Momentum",
    "sectoral_alignment": "Sectoral Alignment",
    "enforcement_quality": "Enforcement Quality",
    "green_budget_priority": "Green Budget Priority",
    "fossil_lock_in": "Fossil Lock-In",
    "industrial_expansion_pressure": "Industrial Expansion Pressure",
    "clean_investment_momentum": "Clean Investment Momentum",
    "adaptation_spending": "Adaptation Spending",
    "warming_and_temperature_pressure": "Warming and Temperature Pressure",
    "forest_and_land_change": "Forest and Land Change",
    "water_and_ocean_stress": "Water and Ocean Stress",
    "disaster_extremes": "Disaster Extremes",
    "environmental_governance": "Environmental Governance",
    "terrain_fragility": "Terrain Fragility",
    "watershed_dependence": "Watershed Dependence",
    "coastal_exposure": "Coastal Exposure",
    "mobility_and_displacement": "Mobility and Displacement",
    "urban_land_pressure": "Urban Land Pressure",
    "imported_emissions_exposure": "Imported Emissions Exposure",
    "exported_pollution_footprint": "Exported Pollution Footprint",
    "shared_basin_dependency": "Shared Basin Dependency",
    "regional_hazard_propagation": "Regional Hazard Propagation",
    "supply_chain_climate_leakage": "Supply Chain Climate Leakage",
}

SUB_AGENT_SIGNAL_KEYS = {
    sub_agent.key: list(sub_agent.signal_keys)
    for factor in FACTOR_SPECS
    for sub_agent in factor.sub_agents
}

REFERENCE_DOMAIN_METADATA = {
    "worldbank.org": {
        "group": "International data already shaping scores",
        "publisher": "World Bank",
        "kind": "International",
    },
    "nasa.gov": {
        "group": "International data already shaping scores",
        "publisher": "NASA",
        "kind": "Science",
    },
    "unhcr.org": {
        "group": "International data already shaping scores",
        "publisher": "UNHCR",
        "kind": "International",
    },
    "reliefweb.int": {
        "group": "International data already shaping scores",
        "publisher": "ReliefWeb",
        "kind": "International",
    },
    "data.gov.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Open Government Data Platform India",
        "kind": "Government",
    },
    "ap.data.gov.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Open Government Data Platform India",
        "kind": "Government",
    },
    "mnre.gov.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Ministry of New and Renewable Energy",
        "kind": "Government",
    },
    "fsi.nic.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Forest Survey of India",
        "kind": "Government",
    },
    "indiabudget.gov.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Union Budget of India",
        "kind": "Government",
    },
    "cea.nic.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Central Electricity Authority",
        "kind": "Government",
    },
    "sansad.in": {
        "group": "Domestic government sources catalogued next",
        "publisher": "Parliament of India",
        "kind": "Government",
    },
    "ceew.in": {
        "group": "Domestic independent analysis catalogued next",
        "publisher": "Council on Energy, Environment and Water",
        "kind": "Think tank",
    },
    "cseindia.org": {
        "group": "Domestic independent analysis catalogued next",
        "publisher": "Centre for Science and Environment",
        "kind": "Think tank",
    },
    "teriin.org": {
        "group": "Domestic independent analysis catalogued next",
        "publisher": "The Energy and Resources Institute",
        "kind": "Think tank",
    },
}

CURATED_LINKAGES = {
    ("IND", "BGD"): {
        "headline": "India to Bangladesh: basin governance and Bay of Bengal stress can compound downstream climate risk.",
        "pathway": "Shared rivers, upstream land use, and coastal hazard timing can amplify flood and sediment stress in Bangladesh.",
        "investment_case": "Test basin releases, embankment planning, mangrove protection, and cyclone early-warning systems together.",
        "tags": ["shared basins", "flood timing", "coastal risk"],
    },
    ("IND", "PAK"): {
        "headline": "India to Pakistan: shared water governance and regional heat can transmit pressure across the border.",
        "pathway": "Water allocation, glacier-fed river dependence, and synchronized heat stress can intensify agricultural and urban vulnerability.",
        "investment_case": "Connect heat planning, water accounting, and treaty-era basin monitoring into a common risk view.",
        "tags": ["water security", "heat stress", "shared rivers"],
    },
    ("CHN", "IND"): {
        "headline": "China to India: upstream cryosphere shifts and supply-chain emissions can flow into India’s climate exposure.",
        "pathway": "Himalayan watershed changes and high-carbon industrial spillovers can affect water reliability and embodied emissions pressure.",
        "investment_case": "Track upstream hydrology, import carbon content, and industrial substitution opportunities in one framework.",
        "tags": ["cryosphere", "supply chains", "watersheds"],
    },
}


def pretty_signal_label(signal_key: str) -> str:
    return SIGNAL_LABEL_OVERRIDES.get(signal_key, signal_key.replace("_", " ").title())


def short_host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def reference_metadata(url: str) -> dict:
    host = short_host(url)
    for suffix, metadata in REFERENCE_DOMAIN_METADATA.items():
        if host == suffix or host.endswith(f".{suffix}"):
            return metadata
    return {
        "group": "Additional traced references",
        "publisher": host or "External reference",
        "kind": "Reference",
    }


def truncate(text: str, limit: int = 180) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return f"{clean[: limit - 1].rstrip()}..."


def validation_by_name(validations: Sequence[ValidationResult]) -> Dict[str, ValidationResult]:
    return {validation.name: validation for validation in validations}


def factor_by_key(factors: Sequence[FactorResult]) -> Dict[str, FactorResult]:
    return {factor.factor_key: factor for factor in factors}


def integrated_source_cards(country_code: str, signals: Dict[str, SignalSnapshot]) -> List[dict]:
    groups = [
        {
            "label": group["label"],
            "description": group["description"],
            "sources": list(group["sources"]),
        }
        for group in COUNTRY_SOURCE_GROUPS.get(country_code, [])
    ]

    grouped_dynamic: Dict[str, dict] = {}
    seen_refs = set()
    for signal_key, snapshot in signals.items():
        for ref in snapshot.evidence_refs:
            if ref in seen_refs:
                continue
            seen_refs.add(ref)
            metadata = reference_metadata(ref)
            group = grouped_dynamic.setdefault(
                metadata["group"],
                {
                    "label": metadata["group"],
                    "description": "Evidence links currently attached to the model signals for this country.",
                    "sources": [],
                },
            )
            group["sources"].append(
                {
                    "title": pretty_signal_label(signal_key),
                    "publisher": metadata["publisher"],
                    "kind": metadata["kind"],
                    "status": "already influencing signals" if not snapshot.is_default else "default seed evidence",
                    "why": truncate(snapshot.note or "Evidence used to support this signal."),
                    "url": ref,
                }
            )

    for dynamic_group in grouped_dynamic.values():
        dynamic_group["sources"] = dynamic_group["sources"][:8]
        groups.append(dynamic_group)

    return groups


def build_reasoning_path(
    report: CountryClimateReport,
    signals: Dict[str, SignalSnapshot],
) -> List[dict]:
    factors = sorted(report.factor_results, key=lambda factor: factor.score)
    weakest = factors[:2]
    strongest = max(report.factor_results, key=lambda factor: factor.score)
    validations = validation_by_name(report.validations)
    reference_validation = validations.get("Reference Validation")
    consistency_validation = validations.get("Consistency Validation")
    unique_refs = {ref for snapshot in signals.values() for ref in snapshot.evidence_refs}
    domestic_groups = COUNTRY_SOURCE_GROUPS.get(report.country.code, [])

    return [
        {
            "title": "System scan",
            "tone": "positive" if report.final_direction.overall_score >= 0.1 else "negative" if report.final_direction.overall_score <= -0.1 else "neutral",
            "body": (
                f"The current synthesis places {report.country.name} on a {report.final_direction.direction} path. "
                f"The strongest supporting factor right now is {strongest.label}, while the heaviest pressure is concentrated in "
                f"{weakest[0].label} and {weakest[1].label}."
            ),
        },
        {
            "title": "Pressure concentration",
            "tone": "negative",
            "body": (
                f"The model is leaning most heavily on {weakest[0].dominant_pressures[0]} within {weakest[0].label} "
                f"and {weakest[1].dominant_pressures[0]} within {weakest[1].label}. "
                f"Those clusters are what currently pull the country score downward."
            ),
        },
        {
            "title": "Evidence trail",
            "tone": "neutral",
            "body": (
                f"This country view currently references {len(unique_refs)} distinct evidence links in the signal layer. "
                f"Reference validation is {reference_validation.status if reference_validation else 'not available'}, "
                f"consistency validation is {consistency_validation.status if consistency_validation else 'not available'}, "
                f"and {len(domestic_groups)} domestic source groups are queued for deeper ingestion."
            ),
        },
        {
            "title": "Action logic",
            "tone": "positive",
            "body": (
                "The suggested priorities come from the weakest sub-agent clusters. "
                f"Right now the intervention logic points toward {report.final_direction.investment_priorities[0].lower()}"
            ),
        },
    ]


def build_factor_trajectory(report: CountryClimateReport) -> List[dict]:
    return [
        {
            "label": factor.label,
            "historical": round(factor.historical_score, 3),
            "current": round(factor.current_score, 3),
            "future": round(factor.future_score, 3),
            "score": round(factor.score, 3),
            "direction": factor.direction,
        }
        for factor in sorted(report.factor_results, key=lambda factor: factor.score)
    ]


def build_signal_spotlights(
    report: CountryClimateReport,
    signals: Dict[str, SignalSnapshot],
) -> List[dict]:
    factor_lookup = factor_by_key(report.factor_results)
    sub_results = sorted(
        [sub_result for factor in report.factor_results for sub_result in factor.sub_results],
        key=lambda sub_result: (sub_result.used_default_data, sub_result.score),
    )
    spotlights: List[dict] = []
    seen_signals = set()

    for sub_result in sub_results:
        for signal_key in SUB_AGENT_SIGNAL_KEYS.get(sub_result.sub_agent_key, []):
            snapshot = signals.get(signal_key)
            if not snapshot or signal_key in seen_signals:
                continue
            seen_signals.add(signal_key)
            factor = factor_lookup[sub_result.factor_key]
            spotlights.append(
                {
                    "label": pretty_signal_label(signal_key),
                    "factor": factor.label,
                    "historical": round(snapshot.historical, 3),
                    "current": round(snapshot.current, 3),
                    "projected": round(snapshot.projected, 3),
                    "status": "country-specific" if not snapshot.is_default else "default seed",
                    "summary": truncate(snapshot.note or sub_result.summary),
                    "evidence_refs": list(snapshot.evidence_refs[:3]),
                }
            )
            if len(spotlights) == 6:
                return spotlights

    return spotlights


def build_country_lab(
    report: CountryClimateReport,
    signals: Dict[str, SignalSnapshot],
) -> dict:
    factors = factor_by_key(report.factor_results)
    transboundary = factors.get("transboundary")
    environmental = factors.get("environmental")
    return {
        "country_code": report.country.code,
        "headline": f"{report.country.name} micro-lab",
        "summary": (
            f"This view surfaces how the model moved from signal-level evidence into the final direction for {report.country.name}. "
            "It is designed to make the agent system auditable, not just present a score."
        ),
        "reasoning_path": build_reasoning_path(report, signals),
        "factor_trajectory": build_factor_trajectory(report),
        "signal_spotlights": build_signal_spotlights(report, signals),
        "source_groups": integrated_source_cards(report.country.code, signals),
        "cross_border_prompt": (
            f"Transboundary pressure is {transboundary.score:+.2f} and environmental pressure is {environmental.score:+.2f}. "
            "That combination is what the linkage explorer uses to highlight cross-country pathways."
            if transboundary and environmental
            else "Cross-border linkage scoring is not available for this country."
        ),
    }


def build_linkages(reports: Sequence[CountryClimateReport]) -> List[dict]:
    report_map = {report.country.code: report for report in reports}
    linkages: List[dict] = []

    for (source_code, target_code), item in CURATED_LINKAGES.items():
        source = report_map.get(source_code)
        target = report_map.get(target_code)
        if not source or not target:
            continue

        source_factors = factor_by_key(source.factor_results)
        transboundary_pressure = clamp(-source_factors["transboundary"].score, 0.0, 1.0)
        target_physical_risk = target.final_direction.physical_risk
        linkage_strength = round((transboundary_pressure + target_physical_risk) / 2, 3)

        linkages.append(
            {
                "id": f"{source_code}-{target_code}",
                "source_code": source.country.code,
                "source_name": source.country.name,
                "target_code": target.country.code,
                "target_name": target.country.name,
                "headline": item["headline"],
                "pathway": item["pathway"],
                "investment_case": item["investment_case"],
                "tags": list(item["tags"]),
                "strength": linkage_strength,
                "note": (
                    "This is a working cross-country hypothesis built from transboundary pressure, physical risk, and curated regional context. "
                    "It points to where deeper bilateral or basin-level evidence should be added next."
                ),
            }
        )

    return sorted(linkages, key=lambda item: item["strength"], reverse=True)
