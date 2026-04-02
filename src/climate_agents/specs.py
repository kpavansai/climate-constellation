from __future__ import annotations

from .models import FactorAgentSpec, SubAgentSpec


FACTOR_SPECS = [
    FactorAgentSpec(
        key="political",
        label="Political",
        description="How government stability, administrative capacity, and international positioning shape climate action.",
        weight=1.0,
        sub_agents=[
            SubAgentSpec(
                key="regime_stability",
                label="Regime Stability",
                signal_keys=["governance_stability"],
                climate_channels=["policy continuity", "long-term decarbonization planning"],
            ),
            SubAgentSpec(
                key="mandate_continuity",
                label="Mandate Continuity",
                signal_keys=["policy_continuity"],
                climate_channels=["implementation certainty", "investment confidence"],
            ),
            SubAgentSpec(
                key="conflict_and_security",
                label="Conflict and Security",
                signal_keys=["conflict_pressure"],
                climate_channels=["infrastructure disruption", "adaptation capacity"],
            ),
            SubAgentSpec(
                key="climate_diplomacy",
                label="Climate Diplomacy",
                signal_keys=["climate_diplomacy"],
                climate_channels=["international cooperation", "cross-border mitigation"],
            ),
            SubAgentSpec(
                key="state_capacity",
                label="State Capacity",
                signal_keys=["administrative_capacity"],
                climate_channels=["delivery of environmental programs", "regulatory enforcement"],
            ),
        ],
    ),
    FactorAgentSpec(
        key="policy",
        label="Policy",
        description="How legislation, implementation, and regulatory direction move climate outcomes.",
        weight=1.05,
        sub_agents=[
            SubAgentSpec(
                key="legislative_momentum",
                label="Legislative Momentum",
                signal_keys=["legislative_momentum"],
                climate_channels=["climate law coverage", "sector transitions"],
            ),
            SubAgentSpec(
                key="implementation_tracking",
                label="Implementation Tracking",
                signal_keys=["implementation_delivery"],
                climate_channels=["delivery quality", "execution gaps"],
            ),
            SubAgentSpec(
                key="sectoral_alignment",
                label="Sectoral Alignment",
                signal_keys=["sectoral_alignment"],
                climate_channels=["energy", "transport", "industry", "land use"],
            ),
            SubAgentSpec(
                key="enforcement_and_compliance",
                label="Enforcement and Compliance",
                signal_keys=["enforcement_quality"],
                climate_channels=["compliance", "real-world emissions outcomes"],
            ),
            SubAgentSpec(
                key="policy_predictability",
                label="Policy Predictability",
                signal_keys=["policy_predictability"],
                climate_channels=["investment certainty", "multi-year transition planning"],
            ),
        ],
    ),
    FactorAgentSpec(
        key="economic",
        label="Economic",
        description="How budgets, subsidies, industrial growth, and investment mix influence climate pressure.",
        weight=1.1,
        sub_agents=[
            SubAgentSpec(
                key="budget_priority",
                label="Budget Priority",
                signal_keys=["green_budget_priority"],
                climate_channels=["public finance direction", "sector allocation"],
            ),
            SubAgentSpec(
                key="fossil_lock_in",
                label="Fossil Lock-In",
                signal_keys=["fossil_lock_in"],
                climate_channels=["carbon intensity", "transition drag"],
            ),
            SubAgentSpec(
                key="industrial_expansion",
                label="Industrial Expansion",
                signal_keys=["industrial_expansion_pressure"],
                climate_channels=["manufacturing emissions", "resource extraction pressure"],
            ),
            SubAgentSpec(
                key="clean_investment",
                label="Clean Investment",
                signal_keys=["clean_investment_momentum"],
                climate_channels=["renewables", "efficiency", "green infrastructure"],
            ),
            SubAgentSpec(
                key="adaptation_finance",
                label="Adaptation Finance",
                signal_keys=["adaptation_spending"],
                climate_channels=["resilience spending", "loss-and-damage readiness"],
            ),
        ],
    ),
    FactorAgentSpec(
        key="environmental",
        label="Environmental",
        description="How physical climate indicators, ecosystems, and environmental governance interact.",
        weight=1.2,
        sub_agents=[
            SubAgentSpec(
                key="atmosphere_and_temperature",
                label="Atmosphere and Temperature",
                signal_keys=["warming_and_temperature_pressure"],
                climate_channels=["heat stress", "temperature anomaly trends"],
            ),
            SubAgentSpec(
                key="land_and_forests",
                label="Land and Forests",
                signal_keys=["forest_and_land_change"],
                climate_channels=["deforestation", "biodiversity", "carbon sinks"],
            ),
            SubAgentSpec(
                key="water_and_oceans",
                label="Water and Oceans",
                signal_keys=["water_and_ocean_stress"],
                climate_channels=["river systems", "ocean stress", "flood and drought cycles"],
            ),
            SubAgentSpec(
                key="disasters_and_extremes",
                label="Disasters and Extremes",
                signal_keys=["disaster_extremes"],
                climate_channels=["cyclones", "floods", "wildfire", "extreme rainfall"],
            ),
            SubAgentSpec(
                key="environmental_governance",
                label="Environmental Governance",
                signal_keys=["environmental_governance"],
                climate_channels=["environmental protection plans", "forest and land management"],
            ),
        ],
    ),
    FactorAgentSpec(
        key="geographical",
        label="Geographical",
        description="How landscape, topography, coasts, river systems, and human geography shape vulnerability.",
        weight=1.1,
        sub_agents=[
            SubAgentSpec(
                key="terrain_and_landscape",
                label="Terrain and Landscape",
                signal_keys=["terrain_fragility"],
                climate_channels=["slope instability", "land degradation", "terrain fragility"],
            ),
            SubAgentSpec(
                key="river_basin_and_waterways",
                label="River Basin and Waterways",
                signal_keys=["watershed_dependence"],
                climate_channels=["river systems", "upstream-downstream sensitivity"],
            ),
            SubAgentSpec(
                key="coastal_interface",
                label="Coastal Interface",
                signal_keys=["coastal_exposure"],
                climate_channels=["sea-level rise", "storm surge", "ocean interaction"],
            ),
            SubAgentSpec(
                key="human_geography",
                label="Human Geography",
                signal_keys=["mobility_and_displacement"],
                climate_channels=["migration", "relocation", "population pressure"],
            ),
            SubAgentSpec(
                key="urban_land_pressure",
                label="Urban Land Pressure",
                signal_keys=["urban_land_pressure"],
                climate_channels=["urban heat islands", "land conversion", "resource demand"],
            ),
        ],
    ),
    FactorAgentSpec(
        key="transboundary",
        label="Transboundary",
        description="How one country's choices transmit climate pressure or risk into another country.",
        weight=1.15,
        sub_agents=[
            SubAgentSpec(
                key="cross_border_emissions",
                label="Cross-Border Emissions",
                signal_keys=["imported_emissions_exposure", "exported_pollution_footprint"],
                climate_channels=["outsourced emissions", "spillover pollution"],
            ),
            SubAgentSpec(
                key="shared_ecosystems",
                label="Shared Ecosystems",
                signal_keys=["shared_basin_dependency"],
                climate_channels=["shared watersheds", "ecosystem coupling"],
            ),
            SubAgentSpec(
                key="hazard_propagation",
                label="Hazard Propagation",
                signal_keys=["regional_hazard_propagation"],
                climate_channels=["regional extreme-weather linkages", "knock-on losses"],
            ),
            SubAgentSpec(
                key="supply_chain_transfer",
                label="Supply Chain Transfer",
                signal_keys=["supply_chain_climate_leakage"],
                climate_channels=["embodied carbon", "resource displacement"],
            ),
            SubAgentSpec(
                key="regional_responsibility",
                label="Regional Responsibility",
                signal_keys=["climate_diplomacy", "shared_basin_dependency"],
                climate_channels=["collective mitigation", "shared adaptation planning"],
            ),
        ],
    ),
]

