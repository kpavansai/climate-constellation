import asyncio
import json
import threading
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from climate_agents import ClimateOrchestrator, ClimateSignalRepository
from climate_agents.dashboard import build_server
from climate_agents.domestic_generic import GenericDomesticSignalBuilder
from climate_agents.domestic_registry import COUNTRY_SOURCE_GROUPS
from climate_agents.india_domestic import blend_payloads, decode_nuxt_value, normalize_year_label
from climate_agents.models import CountryProfile
from climate_agents.scenario_lab import parse_scenario_prompt


class ClimatePipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = ClimateSignalRepository(
            "data/country_profiles.json",
            "data/sample_country_signals.json",
        )
        self.orchestrator = ClimateOrchestrator(self.repository)

    def test_single_country_report_shape(self) -> None:
        reports = asyncio.run(self.orchestrator.run(["IND"]))
        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertEqual(report.country.code, "IND")
        self.assertEqual(len(report.factor_results), 6)
        self.assertEqual(len(report.validations), 2)
        self.assertEqual(len(report.final_direction.investment_priorities), 3)

    def test_subset_filtering(self) -> None:
        reports = asyncio.run(self.orchestrator.run(["USA", "BGD"]))
        self.assertEqual({report.country.code for report in reports}, {"USA", "BGD"})

    def test_overlay_signals_override_seed_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            overlay_path = Path(tmpdir) / "overlay.json"
            overlay_path.write_text(
                json.dumps(
                    {
                        "metadata": {"mode": "hybrid-live"},
                        "countries": {
                            "IND": {
                                "clean_investment_momentum": {
                                    "historical": 0.2,
                                    "current": 0.4,
                                    "trajectory": 0.1,
                                    "note": "Live override",
                                    "evidence_refs": ["https://example.test/source"],
                                }
                            }
                        },
                    }
                )
            )
            repository = ClimateSignalRepository(
                "data/country_profiles.json",
                "data/sample_country_signals.json",
                overlay_signals_path=overlay_path,
            )
            signal = repository.signals_for("IND")["clean_investment_momentum"]
            self.assertAlmostEqual(signal.current, 0.4)
            self.assertEqual(repository.metadata["overlay"]["mode"], "hybrid-live")

    def test_prompt_parser_detects_country_factor_and_direction(self) -> None:
        request = parse_scenario_prompt(
            "What happens if there is political instability in India?",
            self.repository.profiles,
            default_country_code="USA",
            default_focus_code="BGD",
        )
        self.assertEqual(request.source_country_code, "IND")
        self.assertEqual(request.factor_key, "political")
        self.assertLess(request.delta, 0)


class DashboardServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = build_server(
            "127.0.0.1",
            0,
            "data/country_profiles.json",
            "data/sample_country_signals.json",
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_dashboard_html_serves(self) -> None:
        with urlopen(f"{self.base_url}/") as response:
            body = response.read().decode("utf-8")
        self.assertIn("Climate Constellation", body)

    def test_report_endpoint_serves_json(self) -> None:
        with urlopen(f"{self.base_url}/api/reports?country=IND&country=USA") as response:
            payload = json.loads(response.read().decode("utf-8"))
        self.assertEqual(payload["report_count"], 2)
        self.assertEqual({item["country"]["code"] for item in payload["reports"]}, {"IND", "USA"})
        self.assertIn("metadata", payload)
        self.assertIn("country_labs", payload)
        self.assertIn("global_temperature", payload)
        self.assertIn("IND", payload["country_labs"])
        self.assertIn("reasoning_path", payload["country_labs"]["IND"])
        self.assertIn("linkages", payload)

    def test_scenario_endpoint_serves_json(self) -> None:
        body = json.dumps(
            {
                "mode": "manual",
                "countries": ["IND", "BGD", "CHN"],
                "source_country": "IND",
                "focus_country": "BGD",
                "factor": "political",
                "delta": -0.25,
            }
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/scenario",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            payload = json.loads(response.read().decode("utf-8"))
        self.assertEqual(payload["request"]["source_country_code"], "IND")
        self.assertIn("scenario", payload)
        self.assertIn("temperature", payload)
        self.assertIn("country_impacts", payload)
        self.assertIn("impact_network", payload)


class IndiaDomesticHelpersTest(unittest.TestCase):
    def test_decode_nuxt_value_and_year_normalization(self) -> None:
        self.assertEqual(
            decode_nuxt_value("https:\\u002F\\u002Fexample.test\\u002Fpath"),
            "https://example.test/path",
        )
        self.assertEqual(normalize_year_label("Updated 29/04/2025"), 2025)

    def test_blend_payloads_merges_notes_and_refs(self) -> None:
        base = {
            "historical": 0.1,
            "current": 0.2,
            "trajectory": 0.1,
            "note": "Base",
            "evidence_refs": ["https://base.test"],
        }
        domestic = {
            "historical": 0.5,
            "current": 0.4,
            "trajectory": 0.2,
            "note": "Domestic",
            "evidence_refs": ["https://domestic.test"],
        }
        blended = blend_payloads(base, domestic, domestic_weight=0.5)
        self.assertIn("Global baseline retained", blended["note"])
        self.assertEqual(
            blended["evidence_refs"],
            ["https://domestic.test", "https://base.test"],
        )
        self.assertAlmostEqual(blended["historical"], 0.3)


class DomesticFrameworkTest(unittest.TestCase):
    def test_every_configured_country_has_domestic_source_groups(self) -> None:
        profiles = json.loads(Path("data/country_profiles.json").read_text())
        profile_codes = {item["code"] for item in profiles}
        self.assertTrue(profile_codes.issubset(set(COUNTRY_SOURCE_GROUPS)))
        for code in profile_codes:
            groups = COUNTRY_SOURCE_GROUPS[code]
            self.assertGreaterEqual(len(groups), 1)
            source_count = sum(len(group["sources"]) for group in groups)
            self.assertGreaterEqual(source_count, 3)

    def test_generic_domestic_builder_creates_overlay_from_fake_sources(self) -> None:
        class FakeHttpClient:
            def fetch_text(self, url: str, use_curl_fallback: bool = False) -> str:
                del url, use_curl_fallback
                return (
                    "<html><body>Climate adaptation budget 2025 renewable energy progress "
                    "policy roadmap implementation dashboard statistics resilience solar grid "
                    "water management report.</body></html>"
                )

        builder = GenericDomesticSignalBuilder(http_client=FakeHttpClient())
        profile = CountryProfile(code="BGD", name="Bangladesh")
        signals, log = builder.build(profile, {})
        self.assertIn("legislative_momentum", signals)
        self.assertIn("implementation_delivery", signals)
        self.assertIn("clean_investment_momentum", signals)
        self.assertGreaterEqual(log["signals_produced"], 3)


if __name__ == "__main__":
    unittest.main()
