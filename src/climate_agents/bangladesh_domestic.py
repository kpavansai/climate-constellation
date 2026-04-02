from __future__ import annotations

from typing import Dict, List

from .domestic_generic import GenericDomesticSignalBuilder
from .live_data import build_signal_payload, clamp, mean, unique_refs
from .models import CountryProfile
from .india_domestic import blend_payloads, recency_score


BANGLADESH_VULNERABILITY_SPECS = {
    "coastal_exposure": {
        "hazard": ["coastal", "cyclone", "storm surge", "sea level", "salinity", "delta"],
        "adaptation": ["adaptation", "embankment", "resilience", "protection", "mangrove"],
    },
    "water_and_ocean_stress": {
        "hazard": ["river", "flood", "salinity", "waterlogging", "erosion", "delta", "basin"],
        "adaptation": ["water management", "adaptation", "drainage", "resilience"],
    },
    "disaster_extremes": {
        "hazard": ["cyclone", "flood", "extreme weather", "rainfall", "heat", "disaster"],
        "adaptation": ["preparedness", "warning", "resilience", "adaptation"],
    },
    "mobility_and_displacement": {
        "hazard": ["migration", "displacement", "relocation", "livelihood", "loss and damage"],
        "adaptation": ["support", "resilience", "adaptation"],
    },
    "shared_basin_dependency": {
        "hazard": ["transboundary", "upstream", "downstream", "basin", "river", "delta"],
        "adaptation": ["cooperation", "coordination", "water management"],
    },
}


def balance(text: str, positive: List[str], negative: List[str]) -> float:
    positive_hits = sum(text.count(item) for item in positive)
    negative_hits = sum(text.count(item) for item in negative)
    return clamp((positive_hits - negative_hits) / 8.0)


class BangladeshDomesticSignalBuilder:
    def __init__(self, generic_builder: GenericDomesticSignalBuilder | None = None) -> None:
        self.generic = generic_builder or GenericDomesticSignalBuilder()

    def build(self, profile: CountryProfile, base_signals: Dict[str, dict]) -> tuple[Dict[str, dict], dict]:
        contexts, errors = self.generic.collect_contexts(profile)
        signals = self.generic.build_from_contexts(profile, base_signals, contexts)
        vulnerability_overlay = self._build_vulnerability_overlay(contexts, base_signals)
        signals.update(vulnerability_overlay)
        return signals, {
            "signals_produced": len(signals),
            "errors": errors,
            "source_names": [
                "Bangladesh Bureau of Statistics",
                "Bangladesh Water Development Board",
                "ICCCAD",
                "Ministry of Environment, Forest and Climate Change Bangladesh",
                "Power Division Bangladesh",
            ],
            "used_sources": {
                "generic_domestic": bool(contexts),
                "bangladesh_vulnerability": bool(vulnerability_overlay),
            },
        }

    def _build_vulnerability_overlay(
        self,
        contexts: List[dict],
        base_signals: Dict[str, dict],
    ) -> Dict[str, dict]:
        overlays: Dict[str, dict] = {}
        if not contexts:
            return overlays

        for signal_key, spec in BANGLADESH_VULNERABILITY_SPECS.items():
            current_scores = []
            historical_scores = []
            trajectories = []
            evidence_refs = []

            for context in contexts:
                text = context["text"]
                recency = recency_score(context.get("latest_year"))
                hazard_pressure = balance(text, [], spec["hazard"])
                adaptation_buffer = balance(text, spec["adaptation"], [])
                current = clamp((hazard_pressure * 0.7) + (adaptation_buffer * 0.15) + ((recency - 0.5) * 0.15))
                historical = clamp(current - (0.05 * recency))
                trajectory = clamp((hazard_pressure * 0.08) + (adaptation_buffer * 0.03))
                current_scores.append(current)
                historical_scores.append(historical)
                trajectories.append(trajectory)
                evidence_refs.append(context["url"])

            payload = build_signal_payload(
                mean(historical_scores),
                mean(current_scores),
                mean(trajectories),
                (
                    "Bangladesh vulnerability overlay built from domestic climate, delta, water, and adaptation pages. "
                    "This layer is meant to sharpen coastal, migration, and shared-basin sensitivity."
                ),
                unique_refs(evidence_refs),
            )
            overlays[signal_key] = blend_payloads(base_signals.get(signal_key), payload, domestic_weight=0.5)

        return overlays
