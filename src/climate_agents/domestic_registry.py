from __future__ import annotations

from typing import Dict, List


def source(
    title: str,
    publisher: str,
    kind: str,
    url: str,
    why: str,
    signal_targets: List[str],
    keywords: List[str],
    status: str = "connector active",
) -> dict:
    return {
        "title": title,
        "publisher": publisher,
        "kind": kind,
        "status": status,
        "why": why,
        "url": url,
        "signal_targets": list(signal_targets),
        "keywords": list(keywords),
    }


COUNTRY_SOURCE_MANIFESTS: Dict[str, dict] = {
    "CHN": {
        "government": [
            source(
                "Ministry of Ecology and Environment",
                "Ministry of Ecology and Environment of China",
                "Government",
                "https://english.mee.gov.cn/",
                "Used to trace environmental regulation, plan updates, and implementation signals.",
                ["legislative_momentum", "environmental_governance", "implementation_delivery"],
                ["climate", "ecology", "environment", "plan", "policy", "monitoring", "emissions"],
            ),
            source(
                "National Energy Administration",
                "National Energy Administration of China",
                "Government",
                "https://english.nea.gov.cn/",
                "Used to track power-sector transition, renewable deployment, and energy policy direction.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["renewable", "solar", "wind", "grid", "power", "coal", "energy"],
            ),
            source(
                "National Bureau of Statistics",
                "National Bureau of Statistics of China",
                "Government",
                "https://www.stats.gov.cn/english/",
                "Used to ground delivery, industrial direction, and sector reporting cadence.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "report", "data", "industry", "energy", "investment", "yearbook"],
            ),
        ],
        "independent": [
            source(
                "Energy Foundation China",
                "Energy Foundation China",
                "Think tank",
                "https://www.efchina.org/En",
                "Adds country-focused independent transition analysis beyond the official reporting layer.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["net zero", "decarbonization", "energy transition", "renewable", "industry", "policy"],
            ),
        ],
    },
    "USA": {
        "government": [
            source(
                "EPA Climate Indicators",
                "United States Environmental Protection Agency",
                "Government",
                "https://www.epa.gov/climate-indicators",
                "Used to trace environmental conditions, reporting cadence, and climate governance signals.",
                ["environmental_governance", "implementation_delivery"],
                ["climate", "indicator", "emissions", "heat", "flood", "temperature", "data"],
            ),
            source(
                "U.S. Energy Information Administration",
                "U.S. Energy Information Administration",
                "Government",
                "https://www.eia.gov/",
                "Used to track energy mix, fossil lock-in, and clean-investment direction.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["energy", "renewable", "solar", "wind", "oil", "gas", "coal"],
            ),
            source(
                "NOAA Climate",
                "National Oceanic and Atmospheric Administration",
                "Government",
                "https://www.climate.gov/",
                "Used to ground reporting cadence and climate-risk communication.",
                ["implementation_delivery", "adaptation_spending"],
                ["climate", "resilience", "coastal", "adaptation", "extreme weather", "heat"],
            ),
        ],
        "independent": [
            source(
                "RMI Energy Transition Analysis",
                "RMI",
                "Think tank",
                "https://rmi.org/",
                "Adds independent transition, buildings, mobility, and grid analysis.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["clean energy", "grid", "electrification", "decarbonization", "efficiency"],
            ),
        ],
    },
    "IND": {
        "government": [
            source(
                "Renewable energy generation by state and union territory",
                "Open Government Data Platform India",
                "Government",
                "https://www.data.gov.in/resource/stateut-wise-details-renewable-energy-re-generation-country-2019-20-2023-24",
                "Useful for tracing state-level clean power momentum and how sectoral policy is landing on the ground.",
                ["clean_investment_momentum", "implementation_delivery", "sectoral_alignment"],
                ["renewable", "generation", "solar", "wind", "state", "energy"],
            ),
            source(
                "Year-wise renewable energy installed capacity",
                "Open Government Data Platform India",
                "Government",
                "https://ap.data.gov.in/resource/year-wise-details-increase-renewable-energy-installed-capacity-2021-22-2023-24",
                "Supports clean investment, power-sector transition, and implementation tracking.",
                ["clean_investment_momentum", "implementation_delivery", "sectoral_alignment"],
                ["renewable", "capacity", "installed", "solar", "wind", "energy"],
            ),
            source(
                "Union Budget portal",
                "Government of India",
                "Government",
                "https://www.indiabudget.gov.in/",
                "Needed for tracking climate-relevant allocations, subsidy direction, and sector budget shifts.",
                ["green_budget_priority", "adaptation_spending", "legislative_momentum"],
                ["budget", "allocation", "climate", "green", "scheme", "mission", "resilience"],
            ),
            source(
                "Forest Survey of India report 2023",
                "Forest Survey of India",
                "Government",
                "https://www.fsi.nic.in/forest-report-2023",
                "Adds domestic evidence for forest cover, land degradation, and carbon sink analysis.",
                ["environmental_governance", "forest_and_land_change", "implementation_delivery"],
                ["forest", "land", "afforestation", "mangrove", "degradation", "survey"],
            ),
            source(
                "CEA annual report",
                "Central Electricity Authority",
                "Government",
                "https://cea.nic.in/annual-report/?lang=en",
                "Helps connect grid expansion, thermal dependence, and renewable transition outcomes.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["electricity", "grid", "thermal", "renewable", "generation", "capacity"],
            ),
            source(
                "MNRE annual report",
                "Ministry of New and Renewable Energy",
                "Government",
                "https://mnre.gov.in/en/annual-report-2024-25/",
                "Provides programmatic detail for renewables, implementation progress, and policy direction.",
                ["clean_investment_momentum", "legislative_momentum", "implementation_delivery"],
                ["renewable", "solar", "wind", "green hydrogen", "mission", "implementation"],
            ),
        ],
        "independent": [
            source(
                "Industrial energy and emissions dashboard",
                "Council on Energy, Environment and Water",
                "Think tank",
                "https://www.ceew.in/data/industrial-energy-emissions-dashboard",
                "Helps link industrial growth, sector emissions intensity, and mitigation leverage points.",
                ["sectoral_alignment", "clean_investment_momentum", "implementation_delivery"],
                ["industry", "emissions", "energy", "efficiency", "transition", "dashboard"],
            ),
            source(
                "Climate India 2025 extreme weather assessment",
                "Centre for Science and Environment",
                "Think tank",
                "https://www.cseindia.org/india-experienced-extreme-weather-events-on-99-per-cent-of-the-days-in-the-first-nine-months-of-2025-says-cse-and-down-to-earth-s-climate-india-2025-report-an-annual-assessment-of-extreme-weather-events-12940",
                "Useful for ground-truthing disaster, heat, and flood narratives against domestic reporting.",
                ["adaptation_spending", "environmental_governance"],
                ["extreme weather", "flood", "heat", "climate", "resilience", "adaptation"],
            ),
            source(
                "India solar potential reassessment",
                "The Energy and Resources Institute",
                "Think tank",
                "https://www.teriin.org/press-release/teri-unveils-report-reassessing-indias-solar-potential-total-estimated-capacity",
                "Adds context on renewable potential and long-run transition headroom beyond current deployment.",
                ["clean_investment_momentum", "sectoral_alignment"],
                ["solar", "renewable", "potential", "capacity", "transition", "clean energy"],
            ),
        ],
    },
    "RUS": {
        "government": [
            source(
                "Ministry of Natural Resources and Environment",
                "Ministry of Natural Resources and Environment of the Russian Federation",
                "Government",
                "https://eng.mnr.gov.ru/",
                "Used to track environmental policy, land management, and official regulatory updates.",
                ["legislative_momentum", "environmental_governance", "implementation_delivery"],
                ["environment", "nature", "policy", "program", "forest", "resource"],
            ),
            source(
                "Ministry of Energy",
                "Ministry of Energy of the Russian Federation",
                "Government",
                "https://minenergo.gov.ru/",
                "Used to trace energy direction, fossil dependence, and transition signals.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["energy", "oil", "gas", "coal", "power", "renewable"],
            ),
            source(
                "Rosstat",
                "Federal State Statistics Service",
                "Government",
                "https://rosstat.gov.ru/",
                "Used to ground industrial, economic, and reporting cadence signals.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "industry", "economy", "report", "data", "investment"],
            ),
        ],
        "independent": [
            source(
                "Skolkovo Energy Centre",
                "Skolkovo Energy Centre",
                "Think tank",
                "https://energy.skolkovo.ru/en/",
                "Adds independent analysis on energy systems, transition economics, and industrial pathways.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["energy transition", "industry", "power", "decarbonization", "efficiency"],
            ),
        ],
    },
    "JPN": {
        "government": [
            source(
                "Ministry of the Environment",
                "Ministry of the Environment Japan",
                "Government",
                "https://www.env.go.jp/en/",
                "Used to track environmental law, carbon policy, and plan implementation.",
                ["legislative_momentum", "environmental_governance", "implementation_delivery"],
                ["environment", "climate", "law", "plan", "biodiversity", "policy"],
            ),
            source(
                "Agency for Natural Resources and Energy",
                "Agency for Natural Resources and Energy",
                "Government",
                "https://www.enecho.meti.go.jp/en/",
                "Used to track power policy, energy security, and renewable investment direction.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["energy", "renewable", "power", "grid", "hydrogen", "efficiency"],
            ),
            source(
                "Statistics Bureau of Japan",
                "Statistics Bureau of Japan",
                "Government",
                "https://www.stat.go.jp/english/",
                "Used to ground implementation cadence and sector reporting coverage.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "data", "economy", "industry", "report"],
            ),
        ],
        "independent": [
            source(
                "Institute for Global Environmental Strategies",
                "Institute for Global Environmental Strategies",
                "Think tank",
                "https://www.iges.or.jp/en",
                "Adds independent climate-policy and transition analysis from a Japan-based institution.",
                ["legislative_momentum", "clean_investment_momentum", "adaptation_spending"],
                ["climate policy", "mitigation", "adaptation", "energy transition", "net zero"],
            ),
        ],
    },
    "DEU": {
        "government": [
            source(
                "Federal Environment Agency",
                "Umweltbundesamt",
                "Government",
                "https://www.umweltbundesamt.de/en",
                "Used to track environmental governance, compliance, and scientific reporting.",
                ["environmental_governance", "implementation_delivery", "legislative_momentum"],
                ["environment", "emissions", "air", "climate", "policy", "compliance"],
            ),
            source(
                "Federal Ministry for Economic Affairs and Climate Action",
                "BMWK",
                "Government",
                "https://www.bmwk.de/Navigation/EN/Home/home.html",
                "Used to track energy transition direction, industrial policy, and climate action delivery.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["climate action", "energy", "industry", "renewable", "hydrogen", "investment"],
            ),
            source(
                "Destatis",
                "Federal Statistical Office of Germany",
                "Government",
                "https://www.destatis.de/EN/Home/_node.html",
                "Used to ground economic, industrial, and implementation reporting cadence.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "economy", "industry", "data", "report"],
            ),
        ],
        "independent": [
            source(
                "Agora Energiewende",
                "Agora Energiewende",
                "Think tank",
                "https://www.agora-energiewende.org/",
                "Adds independent energy-transition and power-sector analysis.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["power sector", "renewable", "grid", "transition", "industry", "decarbonization"],
            ),
        ],
    },
    "IDN": {
        "government": [
            source(
                "Ministry of Environment and Forestry",
                "Ministry of Environment and Forestry of Indonesia",
                "Government",
                "https://www.menlhk.go.id/",
                "Used to track forest governance, land-use policy, and environmental planning.",
                ["environmental_governance", "forest_and_land_change", "legislative_momentum"],
                ["forest", "land", "environment", "mangrove", "policy", "emissions"],
            ),
            source(
                "Ministry of Energy and Mineral Resources",
                "Ministry of Energy and Mineral Resources of Indonesia",
                "Government",
                "https://www.esdm.go.id/en",
                "Used to trace coal, power, and renewable transition direction.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["energy", "coal", "renewable", "power", "mineral", "solar"],
            ),
            source(
                "Statistics Indonesia",
                "Badan Pusat Statistik",
                "Government",
                "https://www.bps.go.id/",
                "Used to ground industrial reporting and implementation cadence.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "industry", "economy", "report", "data"],
            ),
        ],
        "independent": [
            source(
                "Institute for Essential Services Reform",
                "IESR",
                "Think tank",
                "https://iesr.or.id/en",
                "Adds independent transition analysis on coal phase-down and clean-energy pathways.",
                ["clean_investment_momentum", "sectoral_alignment", "adaptation_spending"],
                ["energy transition", "coal", "renewable", "solar", "net zero", "policy"],
            ),
        ],
    },
    "SAU": {
        "government": [
            source(
                "Ministry of Environment, Water and Agriculture",
                "Ministry of Environment, Water and Agriculture",
                "Government",
                "https://www.mewa.gov.sa/en/Pages/default.aspx",
                "Used to trace water stress, environmental management, and adaptation signaling.",
                ["environmental_governance", "adaptation_spending", "implementation_delivery"],
                ["water", "environment", "agriculture", "climate", "adaptation", "desert"],
            ),
            source(
                "Ministry of Energy",
                "Ministry of Energy of Saudi Arabia",
                "Government",
                "https://www.energy.gov.sa/en/",
                "Used to trace energy-sector direction, hydrocarbons, and transition investments.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["energy", "oil", "gas", "renewable", "hydrogen", "power"],
            ),
            source(
                "General Authority for Statistics",
                "General Authority for Statistics",
                "Government",
                "https://www.stats.gov.sa/en",
                "Used to ground industrial and economic reporting cadence.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "economy", "industry", "report", "data"],
            ),
        ],
        "independent": [
            source(
                "KAPSARC",
                "KAPSARC",
                "Think tank",
                "https://www.kapsarc.org/",
                "Adds independent energy and transition analysis rooted in Saudi Arabia.",
                ["clean_investment_momentum", "sectoral_alignment", "adaptation_spending"],
                ["energy", "transition", "hydrogen", "policy", "power", "emissions"],
            ),
        ],
    },
    "IRN": {
        "government": [
            source(
                "Department of Environment",
                "Department of Environment of Iran",
                "Government",
                "https://www.doe.ir/Portal/home/",
                "Used to trace environmental regulation, land, and ecosystem governance.",
                ["environmental_governance", "legislative_momentum", "implementation_delivery"],
                ["environment", "pollution", "conservation", "climate", "policy", "air"],
            ),
            source(
                "Ministry of Energy",
                "Ministry of Energy of Iran",
                "Government",
                "https://en.moe.gov.ir/",
                "Used to trace power, water, and energy-system direction.",
                ["clean_investment_momentum", "sectoral_alignment", "adaptation_spending"],
                ["energy", "water", "power", "renewable", "electricity", "grid"],
            ),
            source(
                "Statistical Center of Iran",
                "Statistical Center of Iran",
                "Government",
                "https://www.amar.org.ir/english",
                "Used to ground implementation cadence and economic reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "economy", "industry", "report", "data"],
            ),
        ],
        "independent": [
            source(
                "Institute for International Energy Studies",
                "Institute for International Energy Studies",
                "Think tank",
                "https://www.iies.org/en",
                "Adds Iranian energy-system analysis beyond the official line ministries.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["energy", "oil", "gas", "power", "policy", "transition"],
            ),
        ],
    },
    "KOR": {
        "government": [
            source(
                "Ministry of Environment",
                "Ministry of Environment of the Republic of Korea",
                "Government",
                "https://eng.me.go.kr/eng/web/main.do",
                "Used to trace environmental law, compliance, and carbon-management direction.",
                ["environmental_governance", "legislative_momentum", "implementation_delivery"],
                ["environment", "climate", "carbon", "policy", "law", "air"],
            ),
            source(
                "Ministry of Trade, Industry and Energy",
                "Ministry of Trade, Industry and Energy",
                "Government",
                "https://english.motie.go.kr/",
                "Used to trace industrial strategy, energy transition, and power-sector alignment.",
                ["clean_investment_momentum", "sectoral_alignment", "legislative_momentum"],
                ["industry", "energy", "renewable", "hydrogen", "power", "transition"],
            ),
            source(
                "Statistics Korea",
                "Statistics Korea",
                "Government",
                "https://kostat.go.kr/portal/eng/index.action",
                "Used to ground delivery cadence and sector reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "economy", "industry", "report", "data"],
            ),
        ],
        "independent": [
            source(
                "Korea Environment Institute",
                "Korea Environment Institute",
                "Think tank",
                "https://www.kei.re.kr/eng/",
                "Adds independent environmental and policy analysis from a Korea-based institute.",
                ["environmental_governance", "clean_investment_momentum", "adaptation_spending"],
                ["environment", "policy", "climate", "transition", "adaptation", "research"],
            ),
        ],
    },
    "BGD": {
        "government": [
            source(
                "Ministry of Environment, Forest and Climate Change",
                "Ministry of Environment, Forest and Climate Change Bangladesh",
                "Government",
                "https://moefcc.gov.bd/",
                "Used to trace climate planning, adaptation policy, and environmental governance in Bangladesh.",
                ["legislative_momentum", "environmental_governance", "adaptation_spending"],
                ["climate change", "environment", "forest", "adaptation", "policy", "resilience", "delta"],
            ),
            source(
                "Power Division",
                "Power Division Bangladesh",
                "Government",
                "https://powerdivision.gov.bd/",
                "Used to trace energy-system direction, power expansion, and transition signals.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["power", "energy", "electricity", "renewable", "grid", "solar", "coal"],
            ),
            source(
                "Bangladesh Bureau of Statistics",
                "Bangladesh Bureau of Statistics",
                "Government",
                "https://bbs.gov.bd/",
                "Used to ground implementation cadence and country-level reporting coverage.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "data", "economy", "report", "survey"],
            ),
            source(
                "Bangladesh Water Development Board",
                "Bangladesh Water Development Board",
                "Government",
                "https://www.bwdb.gov.bd/",
                "Used to trace river, delta, flood, and water-system governance signals.",
                ["adaptation_spending", "implementation_delivery"],
                ["river", "delta", "flood", "water", "embankment", "basin", "salinity"],
            ),
        ],
        "independent": [
            source(
                "International Centre for Climate Change and Development",
                "ICCCAD",
                "Think tank",
                "https://www.icccad.net/",
                "Adds Bangladesh-focused adaptation, migration, and loss-and-damage analysis.",
                ["adaptation_spending", "environmental_governance", "implementation_delivery"],
                ["adaptation", "loss and damage", "migration", "coastal", "flood", "resilience", "delta"],
            ),
        ],
    },
    "PAK": {
        "government": [
            source(
                "Ministry of Climate Change and Environmental Coordination",
                "Ministry of Climate Change and Environmental Coordination",
                "Government",
                "https://mocc.gov.pk/",
                "Used to trace climate law, adaptation planning, and environmental governance.",
                ["legislative_momentum", "environmental_governance", "adaptation_spending"],
                ["climate", "environment", "adaptation", "policy", "resilience", "flood"],
            ),
            source(
                "Power Division",
                "Power Division Pakistan",
                "Government",
                "https://power.gov.pk/",
                "Used to trace power-sector direction, energy planning, and transition signals.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["power", "energy", "electricity", "renewable", "grid", "solar", "coal"],
            ),
            source(
                "Pakistan Bureau of Statistics",
                "Pakistan Bureau of Statistics",
                "Government",
                "https://www.pbs.gov.pk/",
                "Used to ground implementation cadence and economic reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "data", "economy", "report", "industry"],
            ),
        ],
        "independent": [
            source(
                "Sustainable Development Policy Institute",
                "Sustainable Development Policy Institute",
                "Think tank",
                "https://sdpi.org/",
                "Adds Pakistan-focused climate and development analysis outside the government reporting layer.",
                ["adaptation_spending", "clean_investment_momentum", "legislative_momentum"],
                ["climate", "development", "energy", "adaptation", "policy", "resilience"],
            ),
        ],
    },
    "PHL": {
        "government": [
            source(
                "Department of Environment and Natural Resources",
                "Department of Environment and Natural Resources",
                "Government",
                "https://denr.gov.ph/",
                "Used to trace land, forest, coastal, and environmental-governance signals.",
                ["environmental_governance", "legislative_momentum", "forest_and_land_change"],
                ["environment", "natural resources", "forest", "coastal", "policy", "biodiversity"],
            ),
            source(
                "Department of Energy",
                "Department of Energy Philippines",
                "Government",
                "https://www.doe.gov.ph/",
                "Used to trace power-sector direction, energy security, and renewables momentum.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["energy", "power", "renewable", "electricity", "solar", "coal", "grid"],
            ),
            source(
                "Philippine Statistics Authority",
                "Philippine Statistics Authority",
                "Government",
                "https://psa.gov.ph/",
                "Used to ground implementation cadence and country reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "report", "data", "economy", "industry"],
            ),
            source(
                "National Disaster Risk Reduction and Management Council",
                "NDRRMC",
                "Government",
                "https://ndrrmc.gov.ph/",
                "Used to trace disaster response, adaptation, and resilience signaling.",
                ["adaptation_spending", "implementation_delivery"],
                ["disaster", "risk reduction", "resilience", "storm", "flood", "response"],
            ),
        ],
        "independent": [
            source(
                "Manila Observatory",
                "Manila Observatory",
                "Think tank",
                "https://www.observatory.ph/",
                "Adds independent climate-risk and resilience analysis rooted in the Philippines.",
                ["adaptation_spending", "environmental_governance", "implementation_delivery"],
                ["climate", "resilience", "risk", "weather", "adaptation", "coastal"],
            ),
        ],
    },
    "NGA": {
        "government": [
            source(
                "Federal Ministry of Environment",
                "Federal Ministry of Environment Nigeria",
                "Government",
                "https://environment.gov.ng/",
                "Used to trace environmental law, climate planning, and adaptation signals.",
                ["legislative_momentum", "environmental_governance", "adaptation_spending"],
                ["environment", "climate", "policy", "adaptation", "resilience", "flood"],
            ),
            source(
                "Federal Ministry of Power",
                "Federal Ministry of Power Nigeria",
                "Government",
                "https://power.gov.ng/",
                "Used to trace power access, energy planning, and clean-transition direction.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["power", "energy", "electricity", "renewable", "grid", "solar", "gas"],
            ),
            source(
                "National Bureau of Statistics",
                "National Bureau of Statistics Nigeria",
                "Government",
                "https://nigerianstat.gov.ng/",
                "Used to ground implementation cadence and economic reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "data", "economy", "industry", "report"],
            ),
        ],
        "independent": [
            source(
                "Nigeria Climate Innovation Center",
                "Nigeria Climate Innovation Center",
                "Think tank",
                "https://www.ncic.org.ng/",
                "Adds local clean-energy and resilience analysis from a Nigeria-based innovation platform.",
                ["clean_investment_momentum", "adaptation_spending", "sectoral_alignment"],
                ["climate", "innovation", "clean energy", "solar", "adaptation", "resilience"],
            ),
        ],
    },
    "VNM": {
        "government": [
            source(
                "Ministry of Natural Resources and Environment",
                "Ministry of Natural Resources and Environment Vietnam",
                "Government",
                "https://monre.gov.vn/",
                "Used to trace climate planning, water, land, and environmental-governance direction.",
                ["legislative_momentum", "environmental_governance", "adaptation_spending"],
                ["climate", "environment", "water", "land", "policy", "adaptation", "coastal"],
            ),
            source(
                "Ministry of Industry and Trade",
                "Ministry of Industry and Trade Vietnam",
                "Government",
                "https://moit.gov.vn/",
                "Used to trace industrial growth, power direction, and energy transition signals.",
                ["clean_investment_momentum", "sectoral_alignment", "implementation_delivery"],
                ["industry", "trade", "energy", "power", "renewable", "coal", "solar"],
            ),
            source(
                "General Statistics Office",
                "General Statistics Office of Vietnam",
                "Government",
                "https://www.gso.gov.vn/en/",
                "Used to ground implementation cadence and country reporting.",
                ["implementation_delivery", "green_budget_priority"],
                ["statistics", "report", "data", "economy", "industry"],
            ),
        ],
        "independent": [
            source(
                "GreenID Vietnam",
                "Green Innovation and Development Centre",
                "Think tank",
                "https://greenidvietnam.org.vn/",
                "Adds independent transition and community-energy analysis from Vietnam.",
                ["clean_investment_momentum", "adaptation_spending", "sectoral_alignment"],
                ["renewable", "energy transition", "community energy", "coal", "climate", "adaptation"],
            ),
        ],
    },
}


def build_country_source_groups() -> Dict[str, List[dict]]:
    groups: Dict[str, List[dict]] = {}
    for country_code, manifest in COUNTRY_SOURCE_MANIFESTS.items():
        country_groups: List[dict] = []
        government_sources = list(manifest.get("government", []))
        independent_sources = list(manifest.get("independent", []))
        if government_sources:
            country_groups.append(
                {
                    "label": "Domestic government sources",
                    "description": "Official country-level ministries, statistics offices, and sector portals used for micro-level tracing.",
                    "sources": government_sources,
                }
            )
        if independent_sources:
            country_groups.append(
                {
                    "label": "Domestic and country-focused independent analysis",
                    "description": "Independent research organizations and policy platforms used to cross-check domestic direction.",
                    "sources": independent_sources,
                }
            )
        groups[country_code] = country_groups
    return groups


COUNTRY_SOURCE_GROUPS = build_country_source_groups()


def source_groups_for(country_code: str) -> List[dict]:
    return [
        {
            "label": group["label"],
            "description": group["description"],
            "sources": [dict(source) for source in group["sources"]],
        }
        for group in COUNTRY_SOURCE_GROUPS.get(country_code.upper(), [])
    ]


def source_names_for_country(country_code: str) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for group in COUNTRY_SOURCE_GROUPS.get(country_code.upper(), []):
        for entry in group["sources"]:
            publisher = entry["publisher"]
            if publisher not in seen:
                seen.add(publisher)
                ordered.append(publisher)
    return ordered
