from __future__ import annotations

import re
from urllib.request import Request, urlopen
from typing import Dict, List, Sequence

from .domestic_registry import source_groups_for, source_names_for_country
from .india_domestic import blend_payloads, recency_score, strip_html
from .live_data import build_signal_payload, clamp, mean, unique_refs
from .models import CountryProfile


SIGNAL_TEXT_SPECS = {
    "legislative_momentum": {
        "positive": ["law", "policy", "act", "strategy", "roadmap", "plan", "mission", "program"],
        "negative": ["delay", "rollback", "exemption"],
        "recency_weight": 0.55,
    },
    "implementation_delivery": {
        "positive": ["progress", "implementation", "report", "dashboard", "monitoring", "data", "update"],
        "negative": ["delay", "gap", "shortfall"],
        "recency_weight": 0.55,
    },
    "environmental_governance": {
        "positive": ["environment", "protection", "compliance", "forest", "biodiversity", "water", "governance"],
        "negative": ["pollution", "degradation"],
        "recency_weight": 0.5,
    },
    "green_budget_priority": {
        "positive": ["budget", "climate", "green", "resilience", "adaptation", "investment", "allocation"],
        "negative": ["fossil", "coal", "oil", "gas", "subsidy"],
        "recency_weight": 0.45,
    },
    "adaptation_spending": {
        "positive": ["adaptation", "resilience", "flood", "coastal", "disaster", "water", "budget"],
        "negative": ["shortfall", "damage", "loss"],
        "recency_weight": 0.45,
    },
    "clean_investment_momentum": {
        "positive": ["renewable", "solar", "wind", "battery", "grid", "green hydrogen", "efficiency"],
        "negative": ["coal", "oil", "gas", "thermal"],
        "recency_weight": 0.45,
    },
    "sectoral_alignment": {
        "positive": ["renewable", "electrification", "grid", "transition", "efficiency", "decarbonization"],
        "negative": ["coal", "oil", "gas", "thermal", "lock-in"],
        "recency_weight": 0.45,
    },
}


def latest_year_in_text(text: str) -> int | None:
    years = [int(value) for value in re.findall(r"\b(20\d{2})\b", text)]
    plausible = [year for year in years if 2016 <= year <= 2035]
    return max(plausible) if plausible else None


def keyword_hits(text: str, keywords: Sequence[str]) -> int:
    lowered = text.lower()
    total = 0
    for keyword in keywords:
        total += lowered.count(keyword.lower())
    return total


def keyword_balance(text: str, positive: Sequence[str], negative: Sequence[str]) -> float:
    positive_hits = keyword_hits(text, positive)
    negative_hits = keyword_hits(text, negative)
    return clamp((positive_hits - negative_hits) / 8.0)


def score_from_context(text: str, latest_year: int | None, spec: dict, source_keywords: Sequence[str]) -> tuple[float, float, float]:
    recency = recency_score(latest_year)
    tone = keyword_balance(
        text,
        list(spec["positive"]) + list(source_keywords),
        spec["negative"],
    )
    current = clamp((recency * spec["recency_weight"]) + (tone * (1.0 - spec["recency_weight"])))
    historical = clamp(current - (0.08 * recency))
    trajectory = clamp((0.1 * tone) + (0.04 * (recency - 0.35)))
    return historical, current, trajectory


class FastTextClient:
    def __init__(self, timeout: int = 8) -> None:
        self.timeout = timeout

    def fetch_text(self, url: str, use_curl_fallback: bool = False) -> str:
        del use_curl_fallback
        request = Request(url, headers={"User-Agent": "climate-constellation-dashboard/0.2"})
        with urlopen(request, timeout=self.timeout) as response:
            return response.read().decode("utf-8", "ignore")


class GenericDomesticSignalBuilder:
    def __init__(self, http_client: object | None = None, max_sources: int = 3) -> None:
        self.http = http_client or FastTextClient()
        self.max_sources = max_sources

    def collect_contexts(self, profile: CountryProfile) -> tuple[List[dict], List[str]]:
        contexts: List[dict] = []
        errors: List[str] = []
        groups = source_groups_for(profile.code)
        ordered_sources: List[dict] = []
        for group in groups:
            ordered_sources.extend(group["sources"])
        for source in ordered_sources[: self.max_sources]:
            try:
                text = strip_html(self.http.fetch_text(source["url"], use_curl_fallback=False))
                text = re.sub(r"\s+", " ", text)[:160000]
                contexts.append(
                    {
                        **source,
                        "text": text.lower(),
                        "latest_year": latest_year_in_text(text),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{source['publisher']} unavailable: {exc}")
        return contexts, errors

    def build(self, profile: CountryProfile, base_signals: Dict[str, dict]) -> tuple[Dict[str, dict], dict]:
        contexts, errors = self.collect_contexts(profile)
        signals = self.build_from_contexts(profile, base_signals, contexts)
        return signals, {
            "signals_produced": len(signals),
            "errors": errors,
            "source_names": source_names_for_country(profile.code),
            "used_sources": {
                "domestic_registry": bool(source_groups_for(profile.code)),
                "fetched_contexts": len(contexts),
            },
        }

    def build_from_contexts(
        self,
        profile: CountryProfile,
        base_signals: Dict[str, dict],
        contexts: List[dict],
    ) -> Dict[str, dict]:
        del profile
        signals: Dict[str, dict] = {}
        for signal_key in SIGNAL_TEXT_SPECS:
            relevant = [context for context in contexts if signal_key in context.get("signal_targets", [])]
            if not relevant:
                continue
            series = [
                score_from_context(
                    context["text"],
                    context.get("latest_year"),
                    SIGNAL_TEXT_SPECS[signal_key],
                    context.get("keywords", []),
                )
                for context in relevant
            ]
            historical = mean(item[0] for item in series)
            current = mean(item[1] for item in series)
            trajectory = mean(item[2] for item in series)
            note = (
                "Domestic source-recency overlay built from official and country-focused pages. "
                f"Latest traced updates clustered around {', '.join(sorted({str(context['latest_year']) for context in relevant if context.get('latest_year')})) or 'undated pages'}."
            )
            evidence_refs = unique_refs([context["url"] for context in relevant])
            payload = build_signal_payload(historical, current, trajectory, note, evidence_refs)
            signals[signal_key] = blend_payloads(base_signals.get(signal_key), payload, domestic_weight=0.35)
        return signals
