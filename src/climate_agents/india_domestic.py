from __future__ import annotations

import html
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from io import BytesIO
from typing import Dict, List, Sequence, Tuple
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .live_data import (
    USER_AGENT,
    build_signal_payload,
    mean,
    scale_negative,
    scale_positive,
    score_windows_from_series,
    unique_refs,
)
from .models import clamp


XML_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}

INDIA_BUDGET_URL = "https://www.indiabudget.gov.in/"
INDIA_BUDGET_AT_A_GLANCE_XLSX = (
    "https://www.indiabudget.gov.in/doc/Budget_at_Glance/budget_at_a_glance.xlsx"
)
INDIA_ENV_BUDGET_XLSX = "https://www.indiabudget.gov.in/doc/eb/sbe28.xlsx"
INDIA_MNRE_BUDGET_XLSX = "https://www.indiabudget.gov.in/doc/eb/sbe71.xlsx"
INDIA_OGD_GENERATION_URL = (
    "https://www.data.gov.in/resource/"
    "stateut-wise-details-renewable-energy-re-generation-country-2019-20-2023-24"
)
INDIA_OGD_CAPACITY_URL = (
    "https://ap.data.gov.in/resource/"
    "year-wise-details-increase-renewable-energy-installed-capacity-2021-22-2023-24"
)
INDIA_MNRE_ANNUAL_REPORT_URL = "https://mnre.gov.in/en/annual-report-2024-25/"
INDIA_MNRE_RENEWABLE_URL = "https://mnre.gov.in/en/renewable-energy/"
INDIA_MNRE_INSTALLED_CAPACITY_URL = "https://mnre.gov.in/en/installed-capacity/"
INDIA_FSI_REPORT_URL = "https://www.fsi.nic.in/forest-report-2023"
INDIA_CEA_ANNUAL_REPORT_URL = "https://cea.nic.in/annual-report/?lang=en"
INDIA_CEEW_DASHBOARD_URL = "https://www.ceew.in/data/industrial-energy-emissions-dashboard"
INDIA_CEEW_DATASET_URL = (
    "https://www.ceew.in/sites/default/files/Industrial-Energy-Use-Emissions-Database-Final-25Jun19.xlsx"
)
INDIA_CSE_REPORT_URL = (
    "https://www.cseindia.org/"
    "india-experienced-extreme-weather-events-on-99-per-cent-of-the-days-"
    "in-the-first-nine-months-of-2025-says-cse-and-down-to-earth-s-"
    "climate-india-2025-report-an-annual-assessment-of-extreme-weather-events-12940"
)
INDIA_TERI_SOLAR_URL = (
    "https://www.teriin.org/press-release/"
    "teri-unveils-report-reassessing-indias-solar-potential-total-estimated-capacity"
)

PERIOD_KEYS = ("actual", "budget", "revised", "future")


def decode_nuxt_value(value: str) -> str:
    return (
        html.unescape(value)
        .replace("\\u002F", "/")
        .replace("\\u003A", ":")
        .replace("\\u003C", "<")
        .replace("\\u003E", ">")
        .replace("\\u0026", "&")
        .replace("\\n", "\n")
        .replace("\\'", "'")
    )


def strip_html(value: str) -> str:
    cleaned = re.sub(r"<script.*?</script>", " ", value, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<style.*?</style>", " ", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return " ".join(html.unescape(cleaned).split())


def normalize_year_label(value: str) -> int | None:
    matches = re.findall(r"(\d{4})", value)
    if not matches:
        return None
    return int(matches[-1])


def parse_number(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.strip().replace(",", "")
    if not cleaned or cleaned == "...":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_first_number(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    return parse_number(match.group(1))


def metric_score(value: float | None, low: float, high: float, positive: bool = True) -> float:
    if value is None:
        return 0.0
    return scale_positive(value, low, high) if positive else scale_negative(value, low, high)


def score_from_budget_points(
    actual: float | None,
    budget: float | None,
    revised: float | None,
    future: float | None,
    transform,
) -> Tuple[float, float, float]:
    historical = transform(actual or 0.0)
    current_inputs = [transform(value) for value in (budget, revised) if value is not None]
    current = mean(current_inputs) if current_inputs else historical
    future_value = future if future is not None else revised if revised is not None else budget if budget is not None else actual or 0.0
    future_score = transform(future_value)
    trajectory = clamp(future_score - current)
    return historical, current, trajectory


def build_direct_signal(
    historical: float,
    current: float,
    future: float,
    note: str,
    evidence_refs: Sequence[str],
) -> dict:
    return build_signal_payload(
        historical=historical,
        current=current,
        trajectory=clamp(future - current),
        note=note,
        evidence_refs=list(evidence_refs),
    )


def blend_payloads(base: dict | None, domestic: dict, domestic_weight: float = 0.65) -> dict:
    if not base:
        return domestic

    base_future = clamp(base["current"] + base["trajectory"])
    domestic_future = clamp(domestic["current"] + domestic["trajectory"])
    historical = clamp((base["historical"] * (1 - domestic_weight)) + (domestic["historical"] * domestic_weight))
    current = clamp((base["current"] * (1 - domestic_weight)) + (domestic["current"] * domestic_weight))
    future = clamp((base_future * (1 - domestic_weight)) + (domestic_future * domestic_weight))
    return build_signal_payload(
        historical=historical,
        current=current,
        trajectory=clamp(future - current),
        note=f"{domestic['note']} Global baseline retained alongside domestic evidence.",
        evidence_refs=unique_refs(domestic["evidence_refs"] + base.get("evidence_refs", [])),
    )


def recency_score(report_year: int | None, current_year: int | None = None) -> float:
    if report_year is None:
        return 0.0
    this_year = current_year or datetime.now(timezone.utc).year
    age = max(0, this_year - report_year)
    return scale_positive(max(0, 8 - age), 0.0, 8.0)


def col_letters(ref: str) -> str:
    return "".join(character for character in ref if character.isalpha())


def col_number(ref: str) -> int:
    total = 0
    for character in col_letters(ref):
        total = (total * 26) + (ord(character.upper()) - 64)
    return total


class HttpResourceClient:
    def fetch_bytes(self, url: str, use_curl_fallback: bool = False) -> bytes:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=35) as response:
                return response.read()
        except Exception:
            if use_curl_fallback and shutil.which("curl"):
                completed = subprocess.run(
                    ["curl", "-L", "--max-time", "35", "-A", USER_AGENT, url],
                    capture_output=True,
                    check=True,
                )
                return completed.stdout
            raise

    def fetch_text(self, url: str, use_curl_fallback: bool = False) -> str:
        return self.fetch_bytes(url, use_curl_fallback=use_curl_fallback).decode("utf-8", "ignore")


class XlsxWorkbook:
    def __init__(self, payload: bytes) -> None:
        self.archive = ZipFile(BytesIO(payload))
        self.shared_strings = self._load_shared_strings()
        self.sheet_targets = self._load_sheet_targets()

    def _load_shared_strings(self) -> List[str]:
        if "xl/sharedStrings.xml" not in self.archive.namelist():
            return []
        root = ET.fromstring(self.archive.read("xl/sharedStrings.xml"))
        return [
            "".join(node.text or "" for node in entry.iterfind(".//main:t", XML_NS))
            for entry in root.findall("main:si", XML_NS)
        ]

    def _load_sheet_targets(self) -> Dict[str, str]:
        workbook = ET.fromstring(self.archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(self.archive.read("xl/_rels/workbook.xml.rels"))
        relationship_map = {
            item.attrib["Id"]: item.attrib["Target"]
            for item in relationships
        }

        targets: Dict[str, str] = {}
        for sheet in workbook.find("main:sheets", XML_NS):
            relation_id = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = relationship_map[relation_id]
            normalized = target.lstrip("/") if target.startswith("/") else f"xl/{target}" if not target.startswith("xl/") else target
            targets[sheet.attrib["name"]] = normalized
        return targets

    def rows(self, sheet_name: str | None = None) -> List[Tuple[int, Dict[str, str]]]:
        target = self.sheet_targets[sheet_name] if sheet_name else next(iter(self.sheet_targets.values()))
        sheet = ET.fromstring(self.archive.read(target))
        rows: List[Tuple[int, Dict[str, str]]] = []
        for row in sheet.findall("main:sheetData/main:row", XML_NS):
            values: Dict[str, str] = {}
            for cell in row.findall("main:c", XML_NS):
                ref = cell.attrib.get("r", "")
                text = self._cell_value(cell)
                if text is not None:
                    values[ref] = text
            if values:
                rows.append((int(row.attrib["r"]), values))
        return rows

    def _cell_value(self, cell: ET.Element) -> str | None:
        value = cell.find("main:v", XML_NS)
        inline = cell.find("main:is", XML_NS)
        cell_type = cell.attrib.get("t")
        if cell_type == "inlineStr" and inline is not None:
            return "".join(node.text or "" for node in inline.iterfind(".//main:t", XML_NS))
        if value is None:
            return None
        text = value.text or ""
        if cell_type == "s":
            return self.shared_strings[int(text)]
        return text


def parse_ministry_budget_rows(rows: List[Tuple[int, Dict[str, str]]]) -> List[dict]:
    header_row = next(cells for _, cells in rows if any("Actuals" in text or "Budget Estimates" in text for text in cells.values()))
    totals_row = next(cells for _, cells in rows if any(text.strip().lower() == "total" for text in cells.values()))
    period_starts = sorted(
        (col_number(ref), value)
        for ref, value in header_row.items()
        if any(token in value for token in ("Actuals", "Budget Estimates", "Revised Estimates"))
    )
    total_columns = sorted(
        col_number(ref)
        for ref, value in totals_row.items()
        if value.strip().lower() == "total"
    )
    period_total_columns: Dict[str, int] = {}
    for total_column in total_columns:
        for index, (start_column, _) in enumerate(period_starts):
            next_start = period_starts[index + 1][0] if index + 1 < len(period_starts) else 10**9
            if start_column <= total_column < next_start and index < len(PERIOD_KEYS):
                period_total_columns[PERIOD_KEYS[index]] = total_column
                break

    first_period_column = min(column for column, _ in period_starts)
    parsed_rows: List[dict] = []
    for row_number, cells in rows:
        left_cells = sorted(
            ((col_number(ref), value.strip()) for ref, value in cells.items() if col_number(ref) < first_period_column),
            key=lambda item: item[0],
        )
        label = " ".join(value for _, value in left_cells if value and value != "...")
        numeric_by_column = {
            col_number(ref): parsed
            for ref, value in cells.items()
            if (parsed := parse_number(value)) is not None
        }
        parsed_rows.append(
            {
                "row_number": row_number,
                "label": re.sub(r"\s+", " ", label).strip(),
                "values": {
                    period: numeric_by_column.get(column)
                    for period, column in period_total_columns.items()
                },
            }
        )
    return parsed_rows


def parse_budget_at_a_glance_rows(rows: List[Tuple[int, Dict[str, str]]]) -> Dict[str, float | None]:
    row_map = {row_number: cells for row_number, cells in rows}
    header_row = row_map[5]
    ordered_period_columns = sorted(
        (col_number(ref), value)
        for ref, value in header_row.items()
        if any(token in value for token in ("Actuals", "Budget", "Revised"))
    )
    period_columns = {
        PERIOD_KEYS[index]: column
        for index, (column, _) in enumerate(ordered_period_columns[: len(PERIOD_KEYS)])
    }

    expenditure_row = next(
        cells
        for _, cells in rows
        if any("Total Expenditure" in value for value in cells.values())
    )
    numeric_by_column = {
        col_number(ref): parsed
        for ref, value in expenditure_row.items()
        if (parsed := parse_number(value)) is not None
    }
    return {
        period: numeric_by_column.get(column)
        for period, column in period_columns.items()
    }


def find_row(rows: Sequence[dict], label_fragment: str) -> dict | None:
    wanted = label_fragment.lower()
    for row in rows:
        if wanted in row["label"].lower():
            return row
    return None


def sum_rows(rows: Sequence[dict], label_fragments: Sequence[str]) -> Dict[str, float]:
    totals = {period: 0.0 for period in PERIOD_KEYS}
    for label_fragment in label_fragments:
        row = find_row(rows, label_fragment)
        if not row:
            continue
        for period in PERIOD_KEYS:
            value = row["values"].get(period)
            if value is not None:
                totals[period] += value
    return totals


class IndiaDomesticSignalBuilder:
    def __init__(self, http_client: HttpResourceClient | None = None) -> None:
        self.http = http_client or HttpResourceClient()

    def build(self, base_signals: Dict[str, dict]) -> Tuple[Dict[str, dict], dict]:
        errors: List[str] = []
        signals: Dict[str, dict] = {}
        source_names: List[str] = []

        try:
            budget_context = self._fetch_budget_context()
            source_names.extend(
                [
                    "India Budget Portal",
                    "Ministry of Environment, Forests and Climate Change budget workbook",
                    "Ministry of New and Renewable Energy budget workbook",
                ]
            )
        except Exception as exc:  # noqa: BLE001
            budget_context = None
            errors.append(f"India Budget sources unavailable: {exc}")

        try:
            ogd_generation = self._fetch_ogd_resource(INDIA_OGD_GENERATION_URL)
            ogd_capacity = self._fetch_ogd_resource(INDIA_OGD_CAPACITY_URL)
            source_names.append("India Open Government Data")
        except Exception as exc:  # noqa: BLE001
            ogd_generation = {}
            ogd_capacity = {}
            errors.append(f"India OGD sources unavailable: {exc}")

        try:
            mnre_context = self._fetch_mnre_context()
            source_names.append("MNRE official pages")
        except Exception as exc:  # noqa: BLE001
            mnre_context = {}
            errors.append(f"MNRE sources unavailable: {exc}")

        try:
            fsi_context = self._fetch_fsi_context()
            source_names.append("Forest Survey of India")
        except Exception as exc:  # noqa: BLE001
            fsi_context = {}
            errors.append(f"FSI sources unavailable: {exc}")

        try:
            cea_context = self._fetch_cea_context()
            source_names.append("Central Electricity Authority")
        except Exception as exc:  # noqa: BLE001
            cea_context = {}
            errors.append(f"CEA sources unavailable: {exc}")

        try:
            ceew_context = self._fetch_ceew_context()
            source_names.append("CEEW industrial emissions dataset")
        except Exception as exc:  # noqa: BLE001
            ceew_context = {}
            errors.append(f"CEEW sources unavailable: {exc}")

        try:
            cse_context = self._fetch_cse_context()
            source_names.append("CSE Climate India 2025")
        except Exception as exc:  # noqa: BLE001
            cse_context = {}
            errors.append(f"CSE report unavailable: {exc}")

        try:
            teri_context = self._fetch_teri_context()
            source_names.append("TERI solar potential report")
        except Exception as exc:  # noqa: BLE001
            teri_context = {}
            errors.append(f"TERI report unavailable: {exc}")

        if budget_context:
            green_budget = self._build_green_budget_signal(budget_context)
            signals["green_budget_priority"] = green_budget

            adaptation_signal = self._build_adaptation_signal(budget_context)
            signals["adaptation_spending"] = adaptation_signal

            governance_signal = self._build_environmental_governance_signal(
                budget_context,
                fsi_context,
            )
            signals["environmental_governance"] = blend_payloads(
                base_signals.get("environmental_governance"),
                governance_signal,
            )

            forest_signal = self._build_forest_signal(budget_context, fsi_context)
            signals["forest_and_land_change"] = blend_payloads(
                base_signals.get("forest_and_land_change"),
                forest_signal,
            )

            implementation_signal = self._build_implementation_signal(
                budget_context,
                ogd_generation,
                ogd_capacity,
                mnre_context,
                fsi_context,
                cea_context,
            )
            signals["implementation_delivery"] = blend_payloads(
                base_signals.get("implementation_delivery"),
                implementation_signal,
            )

            legislative_signal = self._build_legislative_signal(
                budget_context,
                ogd_generation,
                ogd_capacity,
                mnre_context,
            )
            signals["legislative_momentum"] = legislative_signal

            clean_signal = self._build_clean_investment_signal(
                budget_context,
                ogd_generation,
                ogd_capacity,
                mnre_context,
                cea_context,
                teri_context,
            )
            signals["clean_investment_momentum"] = blend_payloads(
                base_signals.get("clean_investment_momentum"),
                clean_signal,
                domestic_weight=0.7,
            )

            sector_signal = self._build_sector_alignment_signal(
                budget_context,
                ogd_generation,
                ogd_capacity,
                mnre_context,
                cea_context,
            )
            signals["sectoral_alignment"] = blend_payloads(
                base_signals.get("sectoral_alignment"),
                sector_signal,
                domestic_weight=0.7,
            )

        if cse_context:
            disaster_signal = self._build_disaster_signal(cse_context)
            signals["disaster_extremes"] = blend_payloads(
                base_signals.get("disaster_extremes"),
                disaster_signal,
                domestic_weight=0.75,
            )

        if ceew_context:
            industry_signal = self._build_industrial_signal(ceew_context)
            signals["industrial_expansion_pressure"] = blend_payloads(
                base_signals.get("industrial_expansion_pressure"),
                industry_signal,
                domestic_weight=0.6,
            )

        source_log = {
            "signals_produced": len(signals),
            "errors": errors,
            "source_names": sorted(set(source_names)),
            "used_sources": {
                "budget": bool(budget_context),
                "ogd": bool(ogd_generation or ogd_capacity),
                "mnre": bool(mnre_context),
                "fsi": bool(fsi_context),
                "cea": bool(cea_context),
                "ceew": bool(ceew_context),
                "cse": bool(cse_context),
                "teri": bool(teri_context),
            },
        }
        return signals, source_log

    def _fetch_budget_context(self) -> dict:
        env_rows = parse_ministry_budget_rows(
            XlsxWorkbook(self.http.fetch_bytes(INDIA_ENV_BUDGET_XLSX)).rows()
        )
        mnre_rows = parse_ministry_budget_rows(
            XlsxWorkbook(self.http.fetch_bytes(INDIA_MNRE_BUDGET_XLSX)).rows()
        )
        total_expenditure = parse_budget_at_a_glance_rows(
            XlsxWorkbook(self.http.fetch_bytes(INDIA_BUDGET_AT_A_GLANCE_XLSX)).rows("BAAG")
        )

        env_total = find_row(env_rows, "Net")
        mnre_total = find_row(mnre_rows, "Net")
        if not env_total or env_total["row_number"] > 11 or not mnre_total or mnre_total["row_number"] > 11:
            raise ValueError("Unable to locate total ministry budgets in the workbooks.")

        adaptation_values = sum_rows(
            env_rows,
            [
                "Programme Component",
                "Environment Education, Awareness, Research and Skill Development",
                "Control of Pollution",
                "Green India Mission-National Afforestation Programme",
                "Forest Fire Prevention and Management",
                "Total - Conservation of Natural Resources and Ecosystems",
                "Total - Integrated Development of Wildlife Habitats",
            ],
        )
        governance_values = sum_rows(
            env_rows,
            [
                "Forest Survey of India",
                "Wildlife Crime Control Bureau",
                "Botanical Survey of India",
                "Zoological Survey of India",
                "National Green Tribunal",
                "Central Pollution Control Board",
                "Commission for Air Quality Management",
                "Indian Council of Forestry Research and Education",
                "Wildlife Institute of India",
                "Environmental Knowledge and Capacity Building",
            ],
        )
        forest_values = sum_rows(
            env_rows,
            [
                "National Afforestation and Eco-Development Board",
                "Forest Survey of India",
                "Green India Mission-National Afforestation Programme",
                "Forest Fire Prevention and Management",
                "Total - Conservation of Natural Resources and Ecosystems",
            ],
        )
        clean_values = sum_rows(
            mnre_rows,
            [
                "Total - Solar Energy",
                "Total - Programme for Wind and other Renewable Energy",
                "Green Energy Corridor",
                "National Green Hydrogen Mission",
                "Total - Bio Energy Programme",
                "Research and Development",
                "National Institute of Solar Energy",
                "National Institute of Wind Energy",
                "National Institute of Bio Energy",
            ],
        )
        tracked_scheme_labels = [
            "Total - Solar Energy",
            "Total - Programme for Wind and other Renewable Energy",
            "Green Energy Corridor",
            "National Green Hydrogen Mission",
            "Total - Bio Energy Programme",
            "PM Surya Ghar Muft Bijli Yojana",
            "Kisan Urja Suraksha evam Utthaan Mahabhiyan (KUSUM )",
            "Control of Pollution",
            "Green India Mission-National Afforestation Programme",
            "Forest Fire Prevention and Management",
            "Total - Integrated Development of Wildlife Habitats",
            "National Coastal Mission (NCM)",
        ]
        tracked_rows = [
            row
            for row in [*(find_row(mnre_rows, label) for label in tracked_scheme_labels[:7]), *(find_row(env_rows, label) for label in tracked_scheme_labels[7:])]
            if row
        ]

        combined_total = {
            period: (env_total["values"].get(period) or 0.0) + (mnre_total["values"].get(period) or 0.0)
            for period in PERIOD_KEYS
        }
        combined_share = {
            period: combined_total[period] / total_expenditure[period]
            for period in PERIOD_KEYS
            if total_expenditure.get(period)
        }
        clean_share = {
            period: clean_values[period] / combined_total[period]
            for period in PERIOD_KEYS
            if combined_total.get(period)
        }

        return {
            "env_total": env_total["values"],
            "mnre_total": mnre_total["values"],
            "combined_total": combined_total,
            "combined_share": combined_share,
            "total_expenditure": total_expenditure,
            "adaptation_values": adaptation_values,
            "governance_values": governance_values,
            "forest_values": forest_values,
            "clean_values": clean_values,
            "clean_share": clean_share,
            "tracked_rows": tracked_rows,
            "evidence_refs": [
                INDIA_BUDGET_URL,
                INDIA_BUDGET_AT_A_GLANCE_XLSX,
                INDIA_ENV_BUDGET_XLSX,
                INDIA_MNRE_BUDGET_XLSX,
            ],
        }

    def _fetch_ogd_resource(self, url: str) -> dict:
        text = self.http.fetch_text(url)

        def extract(field: str) -> str | None:
            match = re.search(rf"{field}:\"(.*?)\"", text)
            return decode_nuxt_value(match.group(1)) if match else None

        updated = extract("updated_date")
        return {
            "url": url,
            "title": extract("title") or extract("field_meta_title"),
            "note": strip_html(extract("field_note") or ""),
            "updated_year": normalize_year_label(updated or ""),
            "updated_raw": updated,
            "datafile": extract("field_datafile"),
            "reference_url": extract("field_reference_url"),
            "meta_fields": extract("field_meta_field"),
        }

    def _fetch_mnre_context(self) -> dict:
        annual_text = self.http.fetch_text(INDIA_MNRE_ANNUAL_REPORT_URL)
        renewable_text = self.http.fetch_text(INDIA_MNRE_RENEWABLE_URL)
        latest_stats = re.search(
            r'href="([^"]+pdf)"[^>]*>RE-Statistics ([0-9]{4}-[0-9]{2})',
            renewable_text,
            flags=re.IGNORECASE,
        )
        annual_year = normalize_year_label(strip_html(annual_text[:1000]))
        return {
            "annual_report_url": INDIA_MNRE_ANNUAL_REPORT_URL,
            "installed_capacity_url": INDIA_MNRE_INSTALLED_CAPACITY_URL,
            "renewable_url": INDIA_MNRE_RENEWABLE_URL,
            "latest_stats_url": latest_stats.group(1) if latest_stats else None,
            "latest_stats_year": normalize_year_label(latest_stats.group(2)) if latest_stats else None,
            "annual_report_year": annual_year,
        }

    def _fetch_fsi_context(self) -> dict:
        text = self.http.fetch_text(INDIA_FSI_REPORT_URL)
        pdf_links = re.findall(r'href="(http://fsi\.nic\.in/uploads/isfr2023/[^"]+\.pdf)"', text, flags=re.IGNORECASE)
        return {
            "url": INDIA_FSI_REPORT_URL,
            "report_year": 2023 if "ISFR 2023" in text or "forest-report-2023" in text else None,
            "pdf_links": pdf_links[:4],
        }

    def _fetch_cea_context(self) -> dict:
        text = self.http.fetch_text(INDIA_CEA_ANNUAL_REPORT_URL, use_curl_fallback=True)
        modified_match = re.search(r'article:modified_time" content="([^"]+)"', text)
        return {
            "url": INDIA_CEA_ANNUAL_REPORT_URL,
            "report_year": normalize_year_label(modified_match.group(1)) if modified_match else None,
        }

    def _fetch_ceew_context(self) -> dict:
        page_text = self.http.fetch_text(INDIA_CEEW_DASHBOARD_URL)
        workbook = XlsxWorkbook(self.http.fetch_bytes(INDIA_CEEW_DATASET_URL))
        emissions_rows = workbook.rows("Energy Use Emissions")
        gva_rows = workbook.rows("GVA")
        emissions_totals = self._sum_sheet_totals_by_year(emissions_rows)
        gva_totals = self._sum_sheet_totals_by_year(gva_rows)
        shared_years = sorted(set(emissions_totals).intersection(gva_totals))
        intensity = {
            year: emissions_totals[year] / gva_totals[year]
            for year in shared_years
            if gva_totals[year]
        }
        enterprises = extract_first_number(r"more than ([0-9]+) lakh formal sector enterprises", page_text)
        fuels = extract_first_number(r"more than ([0-9]+) fuels", page_text)
        return {
            "intensity": intensity,
            "enterprises_lakh": enterprises,
            "fuel_count": fuels,
            "evidence_refs": [INDIA_CEEW_DASHBOARD_URL, INDIA_CEEW_DATASET_URL],
        }

    def _sum_sheet_totals_by_year(self, rows: List[Tuple[int, Dict[str, str]]]) -> Dict[int, float]:
        header_row = rows[1][1]
        year_by_column = {
            col_letters(ref): normalize_year_label(value)
            for ref, value in header_row.items()
            if normalize_year_label(value) is not None
        }
        totals = {year: 0.0 for year in year_by_column.values()}
        for _, cells in rows[2:]:
            for ref, value in cells.items():
                year = year_by_column.get(col_letters(ref))
                parsed = parse_number(value)
                if year is not None and parsed is not None:
                    totals[year] += parsed
        return totals

    def _fetch_cse_context(self) -> dict:
        text = self.http.fetch_text(INDIA_CSE_REPORT_URL)
        body = strip_html(text)
        current_days_pct = extract_first_number(r"on ([0-9]+) per cent of the days", body)
        current_deaths = extract_first_number(r"claimed ([0-9,]+) lives", body)
        current_crops = extract_first_number(r"affected ([0-9.]+) million hectares of crops", body)
        current_houses = extract_first_number(r"destroyed ([0-9,]+) houses", body)
        previous_days = extract_first_number(r"in 2024[^.]*occurred on ([0-9,]+) days", body)
        previous_deaths = extract_first_number(r"resulting in ([0-9,]+) deaths", body)
        previous_crops = extract_first_number(r"losses across ([0-9.]+) million ha", body)
        return {
            "days_pct": current_days_pct,
            "deaths": current_deaths,
            "crop_mha": current_crops,
            "houses": current_houses,
            "previous_days": previous_days,
            "previous_deaths": previous_deaths,
            "previous_crop_mha": previous_crops,
            "url": INDIA_CSE_REPORT_URL,
        }

    def _fetch_teri_context(self) -> dict:
        text = self.http.fetch_text(INDIA_TERI_SOLAR_URL)
        description_match = re.search(
            r'<meta name="description" content="([^"]+)"',
            text,
            flags=re.IGNORECASE,
        )
        body = strip_html(text)
        description = html.unescape(description_match.group(1)) if description_match else body[:400]
        total_potential = extract_first_number(r"total solar potential at ([0-9,]+) gigawatts", description)
        rooftop = extract_first_number(r"rooftop solar PV with a combined potential of ([0-9,]+) GW", body)
        agripv = extract_first_number(r"Agri-PV.*?with ([0-9,]+) GW", body)
        urban = extract_first_number(r"urban PV with ([0-9,]+) GW", body)
        return {
            "total_potential_gw": total_potential,
            "rooftop_gw": rooftop,
            "agripv_gw": agripv,
            "urban_gw": urban,
            "url": INDIA_TERI_SOLAR_URL,
        }

    def _build_green_budget_signal(self, context: dict) -> dict:
        share = context["combined_share"]
        historical, current, trajectory = score_from_budget_points(
            share.get("actual"),
            share.get("budget"),
            share.get("revised"),
            share.get("future"),
            lambda value: scale_positive(value, 0.002, 0.010),
        )
        note = (
            "India Budget workbooks show the combined net allocation for the environment and MNRE ministries "
            f"rising from {context['combined_total']['actual']:.2f} crore in actual 2024-25 to "
            f"{context['combined_total']['future']:.2f} crore in budget estimates 2026-27."
        )
        return build_signal_payload(historical, current, trajectory, note, context["evidence_refs"])

    def _build_adaptation_signal(self, context: dict) -> dict:
        values = context["adaptation_values"]
        historical, current, trajectory = score_from_budget_points(
            values["actual"],
            values["budget"],
            values["revised"],
            values["future"],
            lambda value: scale_positive(value, 100.0, 2500.0),
        )
        note = (
            "Environment ministry adaptation and resilience lines cover coastal mission, pollution control, "
            "Green India, forest-fire prevention, ecosystem conservation, and wildlife habitats."
        )
        return build_signal_payload(historical, current, trajectory, note, context["evidence_refs"])

    def _build_environmental_governance_signal(self, context: dict, fsi_context: dict) -> dict:
        values = context["governance_values"]
        historical, current, trajectory = score_from_budget_points(
            values["actual"],
            values["budget"],
            values["revised"],
            values["future"],
            lambda value: scale_positive(value, 100.0, 1800.0),
        )
        recency = recency_score(fsi_context.get("report_year"))
        current = clamp(mean([current, recency]))
        future = clamp(current + trajectory)
        future = clamp(mean([future, recency]))
        trajectory = clamp(future - current)
        refs = context["evidence_refs"] + [fsi_context.get("url")] + fsi_context.get("pdf_links", [])
        note = (
            "Domestic governance institutions such as FSI, CPCB, the National Green Tribunal, survey bodies, "
            "and forestry research institutes now supplement the global proxy."
        )
        return build_signal_payload(historical, current, trajectory, note, refs)

    def _build_forest_signal(self, context: dict, fsi_context: dict) -> dict:
        values = context["forest_values"]
        historical, current, trajectory = score_from_budget_points(
            values["actual"],
            values["budget"],
            values["revised"],
            values["future"],
            lambda value: scale_positive(value, 50.0, 500.0),
        )
        current = clamp(mean([current, recency_score(fsi_context.get("report_year"))]))
        future = clamp(current + trajectory)
        trajectory = clamp(future - current)
        note = (
            "Forest and land signals now incorporate India’s forest-related scheme budgets plus the latest "
            "Forest Survey of India report page and report links."
        )
        refs = context["evidence_refs"] + [fsi_context.get("url")] + fsi_context.get("pdf_links", [])
        return build_signal_payload(historical, current, trajectory, note, refs)

    def _build_implementation_signal(
        self,
        context: dict,
        ogd_generation: dict,
        ogd_capacity: dict,
        mnre_context: dict,
        fsi_context: dict,
        cea_context: dict,
    ) -> dict:
        combined_total = context["combined_total"]
        execution_ratio = combined_total["revised"] / max(combined_total["budget"], 1.0)
        future_ratio = combined_total["future"] / max(combined_total["revised"], 1.0)
        source_score = mean(
            [
                recency_score(ogd_generation.get("updated_year")),
                recency_score(ogd_capacity.get("updated_year")),
                recency_score(mnre_context.get("latest_stats_year") or mnre_context.get("annual_report_year")),
                recency_score(fsi_context.get("report_year")),
                recency_score(cea_context.get("report_year")),
            ]
        )
        historical = clamp(source_score * 0.75)
        current = mean([scale_positive(execution_ratio, 0.75, 1.05), source_score])
        future = mean([scale_positive(future_ratio, 0.85, 1.45), source_score])
        note = (
            "Implementation delivery now uses domestic execution ratios from ministry budgets plus recency from "
            "OGD, MNRE, FSI, and CEA source updates."
        )
        refs = unique_refs(
            context["evidence_refs"]
            + [
                ogd_generation.get("url"),
                ogd_generation.get("reference_url"),
                ogd_capacity.get("url"),
                ogd_capacity.get("reference_url"),
                mnre_context.get("annual_report_url"),
                mnre_context.get("renewable_url"),
                mnre_context.get("installed_capacity_url"),
                mnre_context.get("latest_stats_url"),
                fsi_context.get("url"),
                cea_context.get("url"),
            ]
        )
        return build_direct_signal(historical, current, future, note, refs)

    def _build_legislative_signal(
        self,
        context: dict,
        ogd_generation: dict,
        ogd_capacity: dict,
        mnre_context: dict,
    ) -> dict:
        tracked_rows = context["tracked_rows"]
        actual_to_budget = 0
        revised_active = 0
        future_growth = 0
        total = len(tracked_rows) or 1
        for row in tracked_rows:
            values = row["values"]
            actual = values.get("actual") or 0.0
            budget = values.get("budget") or 0.0
            revised = values.get("revised") or 0.0
            future = values.get("future") or revised
            if budget > max(actual, 1.0) * 1.05:
                actual_to_budget += 1
            if revised > 0.0:
                revised_active += 1
            if future > max(revised, 1.0) * 1.05:
                future_growth += 1

        source_score = mean(
            [
                recency_score(ogd_generation.get("updated_year")),
                recency_score(ogd_capacity.get("updated_year")),
                recency_score(mnre_context.get("latest_stats_year") or mnre_context.get("annual_report_year")),
                recency_score(2026),
            ]
        )
        historical = mean([scale_positive(actual_to_budget / total, 0.2, 0.9), source_score])
        current = mean([scale_positive(revised_active / total, 0.4, 1.0), source_score])
        future = mean([scale_positive(future_growth / total, 0.2, 0.9), source_score])
        note = (
            "Policy momentum now reflects whether tracked climate and environment schemes persist or expand "
            "across the latest domestic budget cycle."
        )
        refs = unique_refs(
            context["evidence_refs"]
            + [
                ogd_generation.get("url"),
                ogd_capacity.get("url"),
                mnre_context.get("annual_report_url"),
                mnre_context.get("latest_stats_url"),
            ]
        )
        return build_direct_signal(historical, current, future, note, refs)

    def _build_clean_investment_signal(
        self,
        context: dict,
        ogd_generation: dict,
        ogd_capacity: dict,
        mnre_context: dict,
        cea_context: dict,
        teri_context: dict,
    ) -> dict:
        values = context["clean_values"]
        historical, current, trajectory = score_from_budget_points(
            values["actual"],
            values["budget"],
            values["revised"],
            values["future"],
            lambda value: scale_positive(value, 500.0, 35000.0),
        )
        teri_bonus = mean(
            [
                metric_score(teri_context.get("total_potential_gw"), 2000.0, 12000.0, positive=True),
                metric_score(teri_context.get("rooftop_gw"), 100.0, 1200.0, positive=True),
                metric_score(teri_context.get("agripv_gw"), 500.0, 5000.0, positive=True),
            ]
        )
        current = clamp(mean([current, teri_bonus]))
        future = clamp(mean([clamp(current + trajectory), teri_bonus]))
        trajectory = clamp(future - current)
        note = (
            "Domestic clean-investment momentum now uses MNRE programme budgets, OGD renewable datasets, "
            "and TERI’s solar potential assessment."
        )
        refs = unique_refs(
            context["evidence_refs"]
            + [
                ogd_generation.get("url"),
                ogd_generation.get("datafile"),
                ogd_capacity.get("url"),
                ogd_capacity.get("datafile"),
                mnre_context.get("annual_report_url"),
                mnre_context.get("renewable_url"),
                mnre_context.get("installed_capacity_url"),
                mnre_context.get("latest_stats_url"),
                cea_context.get("url"),
                teri_context.get("url"),
            ]
        )
        return build_signal_payload(historical, current, trajectory, note, refs)

    def _build_sector_alignment_signal(
        self,
        context: dict,
        ogd_generation: dict,
        ogd_capacity: dict,
        mnre_context: dict,
        cea_context: dict,
    ) -> dict:
        share = context["clean_share"]
        historical, current, trajectory = score_from_budget_points(
            share.get("actual"),
            share.get("budget"),
            share.get("revised"),
            share.get("future"),
            lambda value: scale_positive(value, 0.25, 0.9),
        )
        monitoring = mean(
            [
                recency_score(ogd_generation.get("updated_year")),
                recency_score(ogd_capacity.get("updated_year")),
                recency_score(mnre_context.get("latest_stats_year") or mnre_context.get("annual_report_year")),
                recency_score(cea_context.get("report_year")),
            ]
        )
        current = clamp(mean([current, monitoring]))
        future = clamp(mean([clamp(current + trajectory), monitoring]))
        trajectory = clamp(future - current)
        note = (
            "Sectoral alignment now reflects how much of India’s combined environment and energy-climate budget "
            "is landing in clean-energy, corridor, hydrogen, and bioenergy lines."
        )
        refs = unique_refs(
            context["evidence_refs"]
            + [
                ogd_generation.get("url"),
                ogd_capacity.get("url"),
                mnre_context.get("renewable_url"),
                mnre_context.get("latest_stats_url"),
                cea_context.get("url"),
            ]
        )
        return build_signal_payload(historical, current, trajectory, note, refs)

    def _build_disaster_signal(self, context: dict) -> dict:
        current_score = mean(
            [
                metric_score((context.get("days_pct") or 0.0) / 100.0, 0.45, 1.0, positive=False),
                metric_score(context.get("deaths"), 500.0, 5000.0, positive=False),
                metric_score(context.get("crop_mha"), 0.5, 10.0, positive=False),
                metric_score(context.get("houses"), 1000.0, 120000.0, positive=False),
            ]
        )
        historical_score = mean(
            [
                metric_score((context.get("previous_days") or 0.0) / 365.0, 0.45, 1.0, positive=False),
                metric_score(context.get("previous_deaths"), 500.0, 5000.0, positive=False),
                metric_score(context.get("previous_crop_mha"), 0.5, 10.0, positive=False),
            ]
        )
        future_score = clamp(current_score + (current_score - historical_score) * 0.5)
        note = (
            "CSE’s Climate India 2025 assessment reports extreme weather on "
            f"{int(context['days_pct'])}% of days in the first nine months of 2025, "
            f"{int(context['deaths']):,} lives lost, {context['crop_mha']:.2f} million hectares of crops affected, "
            f"and {int(context['houses']):,} houses damaged."
        )
        return build_direct_signal(historical_score, current_score, future_score, note, [context["url"]])

    def _build_industrial_signal(self, context: dict) -> dict:
        ratios = context["intensity"]
        low = min(ratios.values()) * 0.95
        high = max(ratios.values()) * 1.05
        historical, current, trajectory = score_windows_from_series(
            ratios,
            lambda value: scale_negative(value, low, high),
        )
        enterprise_note = (
            f" The domestic dataset covers more than {int(context['enterprises_lakh'])} lakh formal-sector enterprises "
            f"and more than {int(context['fuel_count'])} fuels."
            if context.get("enterprises_lakh") and context.get("fuel_count")
            else ""
        )
        note = (
            "The CEEW industrial energy and emissions workbook provides a domestic historical baseline of "
            "emissions intensity across states and sectors between 2005 and 2015."
            f"{enterprise_note}"
        )
        return build_signal_payload(historical, current, trajectory, note, context["evidence_refs"])
