from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean
from typing import Dict, Iterable, List, Sequence, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import CountryProfile, clamp
from .repository import ClimateSignalRepository


USER_AGENT = "climate-constellation-dashboard/0.2"
WORLD_BANK_START_YEAR = 2005
WORLD_BANK_END_YEAR = 2025
NASA_START_YEAR = 2005
NASA_END_YEAR = 2024
UNHCR_START_YEAR = 2010
UNHCR_END_YEAR = 2024

WORLD_BANK_INDICATORS = {
    "governance_stability": "PV.EST",
    "administrative_capacity": "GE.EST",
    "regulatory_quality": "RQ.EST",
    "rule_of_law": "RL.EST",
    "gdp_growth": "NY.GDP.MKTP.KD.ZG",
    "co2_per_capita": "EN.ATM.CO2E.PC",
    "forest_area_share": "AG.LND.FRST.ZS",
    "renewable_energy_share": "EG.FEC.RNEW.ZS",
    "urban_growth": "SP.URB.GROW",
    "freshwater_per_capita": "ER.H2O.INTR.PC",
}


def mean(values: Iterable[float]) -> float:
    series = list(values)
    return fmean(series) if series else 0.0


def safe_float(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def take_window(values: Sequence[float], size: int, from_end: bool = False) -> List[float]:
    if not values:
        return []
    window_size = min(size, len(values))
    return list(values[-window_size:] if from_end else values[:window_size])


def split_recent(values: Sequence[float], current_size: int = 3, previous_size: int = 3) -> Tuple[List[float], List[float]]:
    if not values:
        return [], []
    current = take_window(values, current_size, from_end=True)
    previous_end = max(0, len(values) - len(current))
    previous_pool = list(values[:previous_end])
    previous = take_window(previous_pool, previous_size, from_end=True) if previous_pool else []
    return current, previous


def score_windows_from_series(values_by_year: Dict[int, float], transform) -> Tuple[float, float, float]:
    ordered_values = [value for _, value in sorted(values_by_year.items()) if value is not None]
    if not ordered_values:
        return 0.0, 0.0, 0.0

    historical_values = take_window(ordered_values, 5)
    current_values, previous_values = split_recent(ordered_values, current_size=3, previous_size=3)
    historical_score = mean(transform(value) for value in historical_values)
    current_score = mean(transform(value) for value in current_values) if current_values else historical_score
    previous_score = mean(transform(value) for value in previous_values) if previous_values else historical_score
    trajectory = clamp(current_score - previous_score)
    return historical_score, current_score, trajectory


def score_windows_from_scores(values_by_year: Dict[int, float]) -> Tuple[float, float, float]:
    return score_windows_from_series(values_by_year, lambda value: clamp(value))


def scale_positive(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    scaled = ((value - low) / (high - low)) * 2.0 - 1.0
    return clamp(scaled)


def scale_negative(value: float, low: float, high: float) -> float:
    return clamp(-scale_positive(value, low, high))


def log_scale_negative(value: float, low_log10: float = 3.5, high_log10: float = 8.0) -> float:
    if value <= 0:
        return 0.0
    return scale_negative(math.log10(value), low_log10, high_log10)


def compact_summary(label: str, value: float | None, suffix: str = "") -> str:
    if value is None:
        return f"{label}: unavailable"
    return f"{label}: {value:.2f}{suffix}"


class HttpJsonClient:
    def fetch_json(self, url: str) -> object:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))


class WorldBankClient:
    def __init__(self, http_client: HttpJsonClient | None = None) -> None:
        self.http_client = http_client or HttpJsonClient()

    def fetch_indicator(self, country_code: str, indicator_code: str) -> Tuple[Dict[int, float], str]:
        query = urlencode(
            {
                "format": "json",
                "per_page": 400,
                "date": f"{WORLD_BANK_START_YEAR}:{WORLD_BANK_END_YEAR}",
            }
        )
        if indicator_code.endswith(".EST"):
            query += "&source=2"
        url = f"https://api.worldbank.org/v2/country/{country_code}/indicator/{indicator_code}?{query}"
        payload = self.http_client.fetch_json(url)
        if not isinstance(payload, list) or len(payload) < 2:
            return {}, url

        series = {}
        for row in payload[1]:
            year = safe_float(row.get("date"))
            value = safe_float(row.get("value"))
            if year is None or value is None:
                continue
            series[int(year)] = value
        return series, url

    def fetch_country(self, country_code: str) -> Tuple[Dict[str, Dict[int, float]], Dict[str, List[str]]]:
        series_by_key: Dict[str, Dict[int, float]] = {}
        evidence_refs: Dict[str, List[str]] = {}

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {
                executor.submit(self.fetch_indicator, country_code, indicator_code): key
                for key, indicator_code in WORLD_BANK_INDICATORS.items()
            }
            for future in as_completed(futures):
                key = futures[future]
                try:
                    series, url = future.result()
                except (HTTPError, URLError, TimeoutError, ValueError):
                    series, url = {}, ""
                series_by_key[key] = series
                evidence_refs[key] = [url] if url else []
        return series_by_key, evidence_refs


class NasaPowerClient:
    def __init__(self, http_client: HttpJsonClient | None = None) -> None:
        self.http_client = http_client or HttpJsonClient()

    def fetch_monthly(self, profile: CountryProfile) -> Tuple[Dict[str, Dict[str, float]], str] | None:
        if profile.latitude is None or profile.longitude is None:
            return None
        query = urlencode(
            {
                "parameters": "T2M,T2M_MAX,PRECTOTCORR",
                "community": "SB",
                "longitude": f"{profile.longitude:.4f}",
                "latitude": f"{profile.latitude:.4f}",
                "format": "JSON",
                "start": str(NASA_START_YEAR),
                "end": str(NASA_END_YEAR),
            }
        )
        url = f"https://power.larc.nasa.gov/api/temporal/monthly/point?{query}"
        payload = self.http_client.fetch_json(url)
        if not isinstance(payload, dict):
            return None
        parameters = payload.get("properties", {}).get("parameter", {})
        if not parameters:
            return None
        return parameters, url


class UnhcrPopulationClient:
    def __init__(self, http_client: HttpJsonClient | None = None) -> None:
        self.http_client = http_client or HttpJsonClient()

    def fetch_population(self, country_code: str) -> Tuple[Dict[int, float], str]:
        query = urlencode(
            {
                "limit": 200,
                "yearFrom": UNHCR_START_YEAR,
                "yearTo": UNHCR_END_YEAR,
                "coo": country_code,
                "cf_type": "ISO",
            }
        )
        url = f"https://api.unhcr.org/population/v1/population/?{query}"
        payload = self.http_client.fetch_json(url)
        items = payload.get("items", []) if isinstance(payload, dict) else []
        totals: Dict[int, float] = {}
        for item in items:
            year = safe_float(item.get("year"))
            if year is None:
                continue
            total = sum(
                safe_float(item.get(field)) or 0.0
                for field in (
                    "refugees",
                    "asylum_seekers",
                    "idps",
                    "stateless",
                    "ooc",
                    "oip",
                    "hst",
                )
            )
            totals[int(year)] = total
        return totals, url


class LiveSignalBuilder:
    def __init__(
        self,
        world_bank: WorldBankClient | None = None,
        nasa_power: NasaPowerClient | None = None,
        unhcr: UnhcrPopulationClient | None = None,
    ) -> None:
        self.world_bank = world_bank or WorldBankClient()
        self.nasa_power = nasa_power or NasaPowerClient()
        self.unhcr = unhcr or UnhcrPopulationClient()

    def build_for_countries(self, profiles: Sequence[CountryProfile]) -> dict:
        generated_at = datetime.now(timezone.utc).isoformat()
        country_payload: Dict[str, dict] = {}
        ingestion_log: Dict[str, dict] = {}
        source_names = [
            "World Bank Indicators API",
            "NASA POWER API",
            "UNHCR Population API",
        ]

        with ThreadPoolExecutor(max_workers=min(4, max(len(profiles), 1))) as executor:
            futures = {
                executor.submit(self._build_country, profile): profile.code
                for profile in profiles
            }
            for future in as_completed(futures):
                country_code = futures[future]
                signals, log_entry = future.result()
                country_payload[country_code] = signals
                ingestion_log[country_code] = log_entry

        return {
            "metadata": {
                "mode": "hybrid-live-domestic"
                if any(entry.get("domestic_sources") for entry in ingestion_log.values())
                else "hybrid-live",
                "generated_at": generated_at,
                "sources": sorted(
                    set(
                        source_names
                        + [
                            source_name
                            for entry in ingestion_log.values()
                            for source_name in entry.get("domestic_sources", [])
                        ]
                    )
                ),
                "coverage_note": (
                    "This live layer enriches the dashboard with verified official data where stable APIs exist. "
                    "Signals without stable live coverage continue to fall back to the seed dataset."
                ),
                "country_status": ingestion_log,
            },
            "countries": country_payload,
        }

    def _build_country(self, profile: CountryProfile) -> Tuple[Dict[str, dict], dict]:
        world_bank_series: Dict[str, Dict[int, float]] = {}
        nasa_parameters: Dict[str, Dict[str, float]] = {}
        displacement_series: Dict[int, float] = {}
        evidence_urls: Dict[str, List[str]] = defaultdict(list)
        errors: List[str] = []
        domestic_sources: List[str] = []

        try:
            world_bank_series, wb_refs = self.world_bank.fetch_country(profile.code)
            for signal_key, refs in wb_refs.items():
                evidence_urls[signal_key].extend(refs)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            errors.append(f"World Bank unavailable: {exc}")

        try:
            nasa_response = self.nasa_power.fetch_monthly(profile)
            if nasa_response:
                nasa_parameters, nasa_ref = nasa_response
                for signal_key in (
                    "warming_and_temperature_pressure",
                    "water_and_ocean_stress",
                    "disaster_extremes",
                ):
                    evidence_urls[signal_key].append(nasa_ref)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            errors.append(f"NASA POWER unavailable: {exc}")

        try:
            displacement_series, unhcr_ref = self.unhcr.fetch_population(profile.code)
            for signal_key in ("mobility_and_displacement", "conflict_pressure"):
                evidence_urls[signal_key].append(unhcr_ref)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            errors.append(f"UNHCR unavailable: {exc}")

        signals: Dict[str, dict] = {}

        governance_series = world_bank_series.get("governance_stability", {})
        capacity_series = world_bank_series.get("administrative_capacity", {})
        regulatory_series = world_bank_series.get("regulatory_quality", {})
        rule_series = world_bank_series.get("rule_of_law", {})
        gdp_series = world_bank_series.get("gdp_growth", {})
        co2_series = world_bank_series.get("co2_per_capita", {})
        forest_series = world_bank_series.get("forest_area_share", {})
        renewables_series = world_bank_series.get("renewable_energy_share", {})
        urban_series = world_bank_series.get("urban_growth", {})
        freshwater_series = world_bank_series.get("freshwater_per_capita", {})

        if governance_series:
            signals["governance_stability"] = self._signal_from_series(
                governance_series,
                lambda value: scale_positive(value, -2.5, 2.5),
                "World Bank political stability estimate.",
                [evidence_urls["governance_stability"][0]],
                compact_summary("Latest WGI political stability estimate", latest_value(governance_series)),
            )

        if capacity_series:
            signals["administrative_capacity"] = self._signal_from_series(
                capacity_series,
                lambda value: scale_positive(value, -2.5, 2.5),
                "World Bank government effectiveness estimate.",
                [evidence_urls["administrative_capacity"][0]],
                compact_summary("Latest WGI government effectiveness estimate", latest_value(capacity_series)),
            )

        continuity_scores = blend_series(
            capacity_series,
            regulatory_series,
            lambda capacity, regulation: mean(
                [
                    scale_positive(capacity, -2.5, 2.5),
                    scale_positive(regulation, -2.5, 2.5),
                ]
            ),
        )
        if continuity_scores:
            signals["policy_continuity"] = self._signal_from_scored_series(
                continuity_scores,
                "World Bank governance and regulatory quality proxy for policy continuity.",
                unique_refs(
                    evidence_urls["administrative_capacity"] + evidence_urls["regulatory_quality"]
                ),
                compact_summary("Recent policy continuity score", latest_value(continuity_scores)),
            )

        predictability_scores = blend_series(
            governance_series,
            regulatory_series,
            lambda stability, regulation: mean(
                [
                    scale_positive(stability, -2.5, 2.5),
                    scale_positive(regulation, -2.5, 2.5),
                ]
            ),
        )
        if predictability_scores:
            signals["policy_predictability"] = self._signal_from_scored_series(
                predictability_scores,
                "World Bank stability and regulatory quality proxy for policy predictability.",
                unique_refs(
                    evidence_urls["governance_stability"] + evidence_urls["regulatory_quality"]
                ),
                compact_summary("Recent policy predictability score", latest_value(predictability_scores)),
            )

        implementation_scores = blend_series(
            capacity_series,
            rule_series,
            lambda capacity, rule: mean(
                [
                    scale_positive(capacity, -2.5, 2.5),
                    scale_positive(rule, -2.5, 2.5),
                ]
            ),
        )
        if implementation_scores:
            signals["implementation_delivery"] = self._signal_from_scored_series(
                implementation_scores,
                "World Bank government effectiveness and rule of law proxy for implementation delivery.",
                unique_refs(
                    evidence_urls["administrative_capacity"] + evidence_urls["rule_of_law"]
                ),
                compact_summary("Recent implementation score", latest_value(implementation_scores)),
            )

        enforcement_scores = blend_series(
            regulatory_series,
            rule_series,
            lambda regulation, rule: mean(
                [
                    scale_positive(regulation, -2.5, 2.5),
                    scale_positive(rule, -2.5, 2.5),
                ]
            ),
        )
        if enforcement_scores:
            signals["enforcement_quality"] = self._signal_from_scored_series(
                enforcement_scores,
                "World Bank regulatory quality and rule-of-law proxy for enforcement quality.",
                unique_refs(evidence_urls["regulatory_quality"] + evidence_urls["rule_of_law"]),
                compact_summary("Recent enforcement score", latest_value(enforcement_scores)),
            )

        clean_investment_signal = None
        if renewables_series:
            clean_investment_signal = self._signal_from_series(
                renewables_series,
                lambda value: scale_positive(value, 0.0, 60.0),
                "World Bank renewable energy consumption share.",
                [evidence_urls["renewable_energy_share"][0]],
                compact_summary("Latest renewable energy share", latest_value(renewables_series), "%"),
            )
            signals["clean_investment_momentum"] = clean_investment_signal

        if renewables_series and co2_series:
            fossil_lock_in_scores = blend_series(
                renewables_series,
                co2_series,
                lambda renewables, co2: mean(
                    [
                        scale_positive(renewables, 0.0, 60.0),
                        scale_negative(co2, 0.0, 20.0),
                    ]
                ),
            )
            signals["fossil_lock_in"] = self._signal_from_scored_series(
                fossil_lock_in_scores,
                "World Bank renewable-share and CO2-per-capita proxy for fossil lock-in.",
                unique_refs(
                    evidence_urls["renewable_energy_share"] + evidence_urls["co2_per_capita"]
                ),
                "Higher renewable share and lower CO2 per capita improve this score.",
            )
            signals["sectoral_alignment"] = self._signal_from_scored_series(
                fossil_lock_in_scores,
                "World Bank renewable-share and CO2-per-capita proxy for sectoral alignment.",
                unique_refs(
                    evidence_urls["renewable_energy_share"] + evidence_urls["co2_per_capita"]
                ),
                "This score tracks whether the energy mix and emissions profile are moving in the same direction.",
            )

        industrial_scores = blend_series(
            gdp_series,
            co2_series,
            lambda growth, co2: clamp(
                (0.25 * scale_negative(growth, -5.0, 8.0))
                + (0.45 * scale_negative(co2, 0.0, 20.0))
                + (0.30 * scale_positive(latest_lookup(renewables_series, current_year_from_series(gdp_series)), 0.0, 60.0))
            ),
        )
        if industrial_scores:
            signals["industrial_expansion_pressure"] = self._signal_from_scored_series(
                industrial_scores,
                "World Bank GDP growth, emissions, and renewables proxy for industrial expansion pressure.",
                unique_refs(
                    evidence_urls["gdp_growth"]
                    + evidence_urls["co2_per_capita"]
                    + evidence_urls["renewable_energy_share"]
                ),
                "Faster growth scores better when emissions intensity and fossil reliance are lower.",
            )

        if forest_series:
            signals["forest_and_land_change"] = self._signal_from_series(
                forest_series,
                lambda value: scale_positive(value, 0.0, 70.0),
                "World Bank forest area share of land area.",
                [evidence_urls["forest_area_share"][0]],
                compact_summary("Latest forest area share", latest_value(forest_series), "%"),
            )

        if urban_series:
            signals["urban_land_pressure"] = self._signal_from_series(
                urban_series,
                lambda value: scale_negative(value, 0.0, 4.5),
                "World Bank urban population growth rate.",
                [evidence_urls["urban_growth"][0]],
                compact_summary("Latest urban growth rate", latest_value(urban_series), "%"),
            )

        if freshwater_series:
            water_signal = self._signal_from_series(
                freshwater_series,
                lambda value: scale_positive(math.log10(max(value, 1.0)), 2.0, 5.5),
                "World Bank renewable internal freshwater resources per capita.",
                [evidence_urls["freshwater_per_capita"][0]],
                compact_summary("Latest freshwater per capita", latest_value(freshwater_series)),
            )
            signals["watershed_dependence"] = water_signal

        if displacement_series:
            displacement_signal = self._signal_from_series(
                displacement_series,
                log_scale_negative,
                "UNHCR displaced and protected population totals by country of origin.",
                evidence_urls["mobility_and_displacement"],
                compact_summary("Latest displaced population proxy", latest_value(displacement_series)),
            )
            signals["mobility_and_displacement"] = displacement_signal
            signals["conflict_pressure"] = displacement_signal

        if nasa_parameters:
            annual_t2m = annual_mean(nasa_parameters.get("T2M", {}))
            annual_t2m_max = annual_mean(nasa_parameters.get("T2M_MAX", {}))
            annual_precip = annual_mean(nasa_parameters.get("PRECTOTCORR", {}))
            temp_anomaly_series = anomaly_series(annual_t2m)
            precip_volatility = precipitation_volatility_series(annual_precip)
            heat_extremes = anomaly_series(annual_t2m_max)

            if temp_anomaly_series:
                signals["warming_and_temperature_pressure"] = self._signal_from_series(
                    temp_anomaly_series,
                    lambda value: scale_negative(value, 0.0, 2.5),
                    "NASA POWER temperature anomaly relative to the country's 2005-2009 baseline.",
                    evidence_urls["warming_and_temperature_pressure"],
                    compact_summary("Recent temperature anomaly", latest_value(temp_anomaly_series), " C"),
                )

            if freshwater_series and precip_volatility:
                water_stress_scores = blend_series(
                    freshwater_series,
                    precip_volatility,
                    lambda freshwater, volatility: mean(
                        [
                            scale_positive(math.log10(max(freshwater, 1.0)), 2.0, 5.5),
                            scale_negative(volatility, 0.0, 0.35),
                        ]
                    ),
                )
                signals["water_and_ocean_stress"] = self._signal_from_scored_series(
                    water_stress_scores,
                    "World Bank freshwater availability blended with NASA precipitation volatility.",
                    unique_refs(
                        evidence_urls["freshwater_per_capita"] + evidence_urls["water_and_ocean_stress"]
                    ),
                    "Lower water availability and higher precipitation volatility reduce this score.",
                )
            elif precip_volatility:
                signals["water_and_ocean_stress"] = self._signal_from_series(
                    precip_volatility,
                    lambda value: scale_negative(value, 0.0, 0.35),
                    "NASA precipitation volatility relative to the country's baseline.",
                    evidence_urls["water_and_ocean_stress"],
                    compact_summary("Recent precipitation volatility", latest_value(precip_volatility)),
                )

            disaster_scores = blend_series(
                heat_extremes,
                precip_volatility,
                lambda heat, volatility: mean(
                    [
                        scale_negative(heat, 0.0, 3.0),
                        scale_negative(volatility, 0.0, 0.35),
                    ]
                ),
            )
            if disaster_scores:
                signals["disaster_extremes"] = self._signal_from_scored_series(
                    disaster_scores,
                    "NASA heat anomaly and precipitation volatility proxy for disaster extremes.",
                    unique_refs(evidence_urls["disaster_extremes"]),
                    "Higher heat anomalies and more volatile precipitation reduce this score.",
                )

        if enforcement_scores and forest_series:
            environmental_governance_scores = blend_series(
                enforcement_scores,
                forest_series,
                lambda enforcement, forest: mean(
                    [
                        clamp(enforcement),
                        scale_positive(forest, 0.0, 70.0),
                    ]
                ),
            )
            signals["environmental_governance"] = self._signal_from_scored_series(
                environmental_governance_scores,
                "World Bank governance quality blended with forest-cover performance as an environmental-governance proxy.",
                unique_refs(
                    evidence_urls["regulatory_quality"]
                    + evidence_urls["rule_of_law"]
                    + evidence_urls["forest_area_share"]
                ),
                "This live proxy combines governance quality with ecosystem stewardship.",
            )

        try:
            from .country_domestic import CountryDomesticOverlayBuilder

            domestic_overlay, domestic_log = CountryDomesticOverlayBuilder().build(profile, signals)
            if domestic_overlay:
                signals.update(domestic_overlay)
            errors.extend(domestic_log.get("errors", []))
            domestic_sources = domestic_log.get("source_names", [])
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{profile.code} domestic overlay unavailable: {exc}")

        return signals, {
            "signals_produced": len(signals),
            "errors": errors,
            "used_sources": {
                "world_bank": bool(world_bank_series),
                "nasa_power": bool(nasa_parameters),
                "unhcr": bool(displacement_series),
            },
            "domestic_sources": domestic_sources,
        }

    def _signal_from_series(
        self,
        values_by_year: Dict[int, float],
        transform,
        note_prefix: str,
        evidence_refs: List[str],
        summary: str,
    ) -> dict:
        historical, current, trajectory = score_windows_from_series(values_by_year, transform)
        note = f"{note_prefix} {summary}"
        return build_signal_payload(historical, current, trajectory, note, evidence_refs)

    def _signal_from_scored_series(
        self,
        values_by_year: Dict[int, float],
        note_prefix: str,
        evidence_refs: List[str],
        summary: str,
    ) -> dict:
        historical, current, trajectory = score_windows_from_scores(values_by_year)
        note = f"{note_prefix} {summary}"
        return build_signal_payload(historical, current, trajectory, note, evidence_refs)


def build_signal_payload(
    historical: float,
    current: float,
    trajectory: float,
    note: str,
    evidence_refs: List[str],
) -> dict:
    return {
        "historical": round(clamp(historical), 4),
        "current": round(clamp(current), 4),
        "trajectory": round(clamp(trajectory), 4),
        "note": note,
        "evidence_refs": unique_refs(evidence_refs),
    }


def unique_refs(refs: Sequence[str]) -> List[str]:
    seen = set()
    ordered = []
    for ref in refs:
        if ref and ref not in seen:
            seen.add(ref)
            ordered.append(ref)
    return ordered


def latest_value(values_by_year: Dict[int, float]) -> float | None:
    if not values_by_year:
        return None
    return values_by_year[max(values_by_year)]


def current_year_from_series(values_by_year: Dict[int, float]) -> int | None:
    if not values_by_year:
        return None
    return max(values_by_year)


def latest_lookup(values_by_year: Dict[int, float], year: int | None) -> float:
    if not values_by_year:
        return 0.0
    if year in values_by_year:
        return values_by_year[year]
    if year is None:
        return latest_value(values_by_year) or 0.0
    earlier_years = [candidate for candidate in values_by_year if candidate <= year]
    if earlier_years:
        return values_by_year[max(earlier_years)]
    return latest_value(values_by_year) or 0.0


def blend_series(
    left: Dict[int, float],
    right: Dict[int, float],
    combiner,
) -> Dict[int, float]:
    if not left or not right:
        return {}
    shared_years = sorted(set(left).intersection(right))
    return {
        year: clamp(combiner(left[year], right[year]))
        for year in shared_years
    }


def annual_mean(monthly_values: Dict[str, float]) -> Dict[int, float]:
    annual: Dict[int, List[float]] = defaultdict(list)
    for month_key, value in monthly_values.items():
        if value is None:
            continue
        year = int(str(month_key)[:4])
        annual[year].append(float(value))
    return {
        year: mean(values)
        for year, values in annual.items()
        if values
    }


def anomaly_series(annual_values: Dict[int, float], baseline_years: int = 5) -> Dict[int, float]:
    if not annual_values:
        return {}
    ordered = sorted(annual_values.items())
    baseline_values = [value for _, value in ordered[:baseline_years]]
    baseline = mean(baseline_values) if baseline_values else 0.0
    return {
        year: value - baseline
        for year, value in ordered
    }


def precipitation_volatility_series(annual_precip: Dict[int, float], baseline_years: int = 5) -> Dict[int, float]:
    if not annual_precip:
        return {}
    ordered = sorted(annual_precip.items())
    baseline_values = [value for _, value in ordered[:baseline_years]]
    baseline = mean(baseline_values) if baseline_values else 0.0
    if baseline == 0:
        return {}
    return {
        year: abs(value - baseline) / baseline
        for year, value in ordered
    }


def build_live_dataset(
    profiles_path: str | Path = "data/country_profiles.json",
    base_signals_path: str | Path = "data/sample_country_signals.json",
    output_path: str | Path = "data/live_country_signals.json",
    country_codes: Sequence[str] | None = None,
) -> dict:
    repository = ClimateSignalRepository(profiles_path, base_signals_path)
    profiles = repository.list_profiles(country_codes)
    payload = LiveSignalBuilder().build_for_countries(profiles)
    output_file = Path(output_path)
    output_file.write_text(json.dumps(payload, indent=2))
    return payload


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch live official data and write signal overlays for the climate dashboard."
    )
    parser.add_argument(
        "--profiles",
        default="data/country_profiles.json",
        help="Path to country profile JSON.",
    )
    parser.add_argument(
        "--base-signals",
        default="data/sample_country_signals.json",
        help="Path to base signal JSON used for fallback coverage.",
    )
    parser.add_argument(
        "--output",
        default="data/live_country_signals.json",
        help="Path to write live overlay JSON.",
    )
    parser.add_argument(
        "--country",
        action="append",
        dest="countries",
        help="Country code to refresh. Repeat for subsets.",
    )
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()
    payload = build_live_dataset(
        profiles_path=args.profiles,
        base_signals_path=args.base_signals,
        output_path=args.output,
        country_codes=args.countries,
    )
    print(
        json.dumps(
            {
                "generated_at": payload["metadata"]["generated_at"],
                "countries": len(payload["countries"]),
                "sources": payload["metadata"]["sources"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
