from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .models import CountryProfile, SignalSnapshot


class ClimateSignalRepository:
    def __init__(
        self,
        profiles_path: str | Path,
        signals_path: str | Path,
        overlay_signals_path: str | Path | None = None,
    ) -> None:
        self.profiles_path = Path(profiles_path)
        self.signals_path = Path(signals_path)
        self.overlay_signals_path = Path(overlay_signals_path) if overlay_signals_path else None
        self._profiles = self._load_profiles(self.profiles_path)
        self._defaults, self._country_overrides, self._metadata = self._load_signals(self.signals_path)
        if self.overlay_signals_path and self.overlay_signals_path.exists():
            overlay_defaults, overlay_country_overrides, overlay_metadata = self._load_signals(
                self.overlay_signals_path
            )
            self._defaults.update(overlay_defaults)
            self._country_overrides = self._merge_country_overrides(
                self._country_overrides,
                overlay_country_overrides,
            )
            self._metadata["overlay"] = overlay_metadata

    @property
    def profiles(self) -> List[CountryProfile]:
        return list(self._profiles)

    @property
    def metadata(self) -> dict:
        return json.loads(json.dumps(self._metadata))

    def list_profiles(self, country_codes: Iterable[str] | None = None) -> List[CountryProfile]:
        if country_codes is None:
            return list(self._profiles)

        wanted = {code.upper() for code in country_codes}
        return [profile for profile in self._profiles if profile.code in wanted]

    def signals_for(self, country_code: str) -> Dict[str, SignalSnapshot]:
        merged: Dict[str, SignalSnapshot] = {
            key: snapshot for key, snapshot in self._defaults.items()
        }
        overrides = self._country_overrides.get(country_code.upper(), {})
        for key, snapshot in overrides.items():
            merged[key] = snapshot
        return merged

    def _load_profiles(self, path: Path) -> List[CountryProfile]:
        payload = json.loads(path.read_text())
        return [
            CountryProfile(
                code=item["code"].upper(),
                name=item["name"],
                groups=item.get("groups", []),
                note=item.get("note", ""),
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
            )
            for item in payload
        ]

    def _load_signals(
        self,
        path: Path,
    ) -> Tuple[Dict[str, SignalSnapshot], Dict[str, Dict[str, SignalSnapshot]], dict]:
        payload = json.loads(path.read_text())
        defaults = {
            key: self._parse_signal(key, data, is_default=True)
            for key, data in payload.get("defaults", {}).items()
        }
        country_overrides = {
            code.upper(): {
                key: self._parse_signal(key, data, is_default=False)
                for key, data in signals.items()
            }
            for code, signals in payload.get("countries", {}).items()
        }
        return defaults, country_overrides, payload.get("metadata", {})

    def _parse_signal(self, key: str, payload: dict, is_default: bool) -> SignalSnapshot:
        return SignalSnapshot(
            key=key,
            historical=float(payload.get("historical", 0.0)),
            current=float(payload.get("current", 0.0)),
            trajectory=float(payload.get("trajectory", 0.0)),
            note=payload.get("note", ""),
            evidence_refs=list(payload.get("evidence_refs", [])),
            is_default=is_default,
        )

    def _merge_country_overrides(
        self,
        base: Dict[str, Dict[str, SignalSnapshot]],
        overlay: Dict[str, Dict[str, SignalSnapshot]],
    ) -> Dict[str, Dict[str, SignalSnapshot]]:
        merged: Dict[str, Dict[str, SignalSnapshot]] = {
            country_code: dict(signals)
            for country_code, signals in base.items()
        }
        for country_code, signals in overlay.items():
            merged.setdefault(country_code, {})
            merged[country_code].update(signals)
        return merged
