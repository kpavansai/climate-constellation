from __future__ import annotations

from typing import Dict, List, Tuple

from .bangladesh_domestic import BangladeshDomesticSignalBuilder
from .domestic_generic import GenericDomesticSignalBuilder
from .domestic_registry import source_names_for_country
from .india_domestic import IndiaDomesticSignalBuilder
from .models import CountryProfile


def merge_logs(*logs: dict) -> dict:
    errors: List[str] = []
    source_names: List[str] = []
    used_sources: Dict[str, object] = {}
    signals_produced = 0
    for log in logs:
        if not log:
            continue
        errors.extend(log.get("errors", []))
        source_names.extend(log.get("source_names", []))
        signals_produced = max(signals_produced, int(log.get("signals_produced", 0)))
        used_sources.update(log.get("used_sources", {}))
    deduped_sources = []
    seen = set()
    for name in source_names:
        if name not in seen:
            seen.add(name)
            deduped_sources.append(name)
    return {
        "signals_produced": signals_produced,
        "errors": errors,
        "source_names": deduped_sources,
        "used_sources": used_sources,
    }


class CountryDomesticOverlayBuilder:
    def __init__(
        self,
        generic_builder: GenericDomesticSignalBuilder | None = None,
        india_builder: IndiaDomesticSignalBuilder | None = None,
        bangladesh_builder: BangladeshDomesticSignalBuilder | None = None,
    ) -> None:
        self.generic = generic_builder or GenericDomesticSignalBuilder()
        self.india = india_builder or IndiaDomesticSignalBuilder()
        self.bangladesh = bangladesh_builder or BangladeshDomesticSignalBuilder(self.generic)

    def build(self, profile: CountryProfile, base_signals: Dict[str, dict]) -> Tuple[Dict[str, dict], dict]:
        working = dict(base_signals)
        combined: Dict[str, dict] = {}
        logs: List[dict] = []

        generic_overlay, generic_log = self.generic.build(profile, working)
        if generic_overlay:
            combined.update(generic_overlay)
            working.update(generic_overlay)
        logs.append(generic_log)

        if profile.code == "IND":
            india_overlay, india_log = self.india.build(working)
            combined.update(india_overlay)
            working.update(india_overlay)
            logs.append(india_log)
        elif profile.code == "BGD":
            bangladesh_overlay, bangladesh_log = self.bangladesh.build(profile, working)
            combined.update(bangladesh_overlay)
            working.update(bangladesh_overlay)
            logs.append(bangladesh_log)

        merged_log = merge_logs(*logs)
        merged_log["signals_produced"] = len(combined)
        if not merged_log["source_names"]:
            merged_log["source_names"] = source_names_for_country(profile.code)
        return combined, merged_log
