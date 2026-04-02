# Climate Multi-Agent Dashboard

This repository now contains a parallel agent framework for the climate-intelligence system you described: political, policy, economic, environmental, geographical, and transboundary agents all run in parallel for a configurable country cohort, then feed two validation agents and a final synthesis agent.

The current code now has a hybrid live-data layer. The dashboard still keeps the seed dataset in `data/sample_country_signals.json` as a fallback for signals without stable public APIs, but it can overlay real data from official sources into the same agent schema before serving reports.

## What is implemented

- Parallel top-level agents for:
  - Political
  - Policy
  - Economic
  - Environmental
  - Geographical
  - Transboundary
- Department-style sub-agents under each top-level agent.
- Two independent validators:
  - Reference Validation
  - Consistency Validation
- A final synthesis agent that produces:
  - Overall climate direction
  - Governance readiness
  - Transition momentum
  - Physical risk
  - Transboundary pressure
  - Suggested investment priorities
- Seed country cohort covering major emitters, major consumers, and climate-vulnerable countries.
- Live data ingestion from official/public APIs where stable coverage exists.
- Container packaging for hosting.

## Live Sources

The real-data overlay currently pulls from:

- World Bank Indicators API:
  - governance stability
  - administrative capacity
  - policy predictability proxies
  - enforcement quality proxies
  - renewable energy share
  - CO2 per capita
  - forest area share
  - urban growth
  - freshwater availability
- NASA POWER API:
  - temperature anomaly proxy
  - heat-extremes proxy
  - precipitation-volatility proxy
- UNHCR Population API:
  - displacement and mobility pressure proxy

This means the dashboard now has real live coverage for a meaningful subset of the signal graph, while the remaining unsupported signals still fall back to the seed file instead of being fabricated.

## Architecture

`data/country_profiles.json`

- The configurable country cohort.
- The current file is a seed priority list rather than an authoritative ranking.

`data/sample_country_signals.json`

- Base fallback dataset.
- Signals not yet backed by stable live APIs still come from here.

`data/live_country_signals.json`

- Live overlay file generated from the official APIs.
- It only needs to contain the signals that are genuinely supported by real sources.
- The repository merges it on top of the base seed file.

`src/climate_agents/specs.py`

- The agent topology.
- Each factor agent defines its sub-agents and the climate channels it affects.

`src/climate_agents/orchestrator.py`

- The parallel execution engine.
- Factor agents run in parallel for each country.
- Validation agents run in parallel after factor analysis.
- Final synthesis combines the outputs into a country-level direction report.

`src/climate_agents/live_data.py`

- Live source adapters and normalization logic.
- Fetches official/public API data and writes an overlay JSON matching the signal schema.
- Keeps source URLs as evidence references so the dashboard can surface them.

## Run it

```bash
PYTHONPATH=src python3 -m climate_agents.cli --country IND
```

Run a subset:

```bash
PYTHONPATH=src python3 -m climate_agents.cli --country USA --country BGD
```

Emit JSON:

```bash
PYTHONPATH=src python3 -m climate_agents.cli --json
```

Run tests:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

Run the local browser dashboard:

```bash
PYTHONPATH=src python3 -m climate_agents.dashboard
```

Then open:

```text
http://127.0.0.1:8000
```

You can change the port if needed:

```bash
PYTHONPATH=src python3 -m climate_agents.dashboard --port 8010
```

Refresh the live overlay first:

```bash
PYTHONPATH=src python3 -m climate_agents.ingest_live
```

Start the dashboard and refresh live data on boot:

```bash
PYTHONPATH=src python3 -m climate_agents.dashboard --refresh-live
```

## How this maps to your goal

The scaffold is designed for the exact idea you described:

- Climate change is treated as a system of interacting forces, not a single-variable event.
- Every factor can be decomposed into departments or sub-agents.
- Historical, present, and forward direction are represented in every normalized signal.
- Cross-border transmission is first-class via the transboundary agent.
- Independent validators sit between the factor agents and the final presentation layer.
- Real official data can now feed into the existing signal graph instead of everything staying synthetic.

## Hosting

For a container host, the repo now includes:

- `Dockerfile`
- `.dockerignore`
- `render.yaml`

Local container run:

```bash
docker build -t climate-constellation .
docker run -p 8000:8000 climate-constellation
```

The server binds to `0.0.0.0` inside the container and reads `PORT` automatically for cloud hosts.

## Coverage Gaps

This is a real integration, but not full-domain saturation yet. The live overlay currently does not have stable verified public API coverage for every signal, especially:

- climate diplomacy
- legislative momentum
- green budget priority
- adaptation spending
- coastal exposure
- transboundary emissions and supply-chain leakage

Those signals still use the seed fallback until we add more source adapters.

## What to plug in next

To make this production-grade, the next layer should add real data ingestion and normalization pipelines for each department. Suggested source families:

- Political: governance indicators, election databases, conflict datasets, diplomatic alignment datasets.
- Policy: national legislation trackers, implementation scorecards, NDC updates, regulatory enforcement data.
- Economic: budgets, public expenditure, subsidy datasets, energy investment, industrial output, adaptation finance.
- Environmental: temperature, precipitation, sea level, forests, land degradation, desertification, biodiversity, air and water quality, disasters.
- Geographical: DEM/topography, coastlines, river basins, ocean systems, urban expansion, migration and relocation.
- Transboundary: trade-embedded emissions, shared basin data, atmospheric transport, hazard propagation, supply chain dependencies.

For the evidence layer you explicitly want, the next ingestion wave should prioritize:

- UN system and affiliated bodies
- International organizations
- Government statistical releases
- National forest and land-use reports
- Multilateral development banks
- Major think tanks and research institutes

## Suggested next build phase

1. Add source adapters that ingest raw data and reports into a common evidence schema.
2. Add UN and think-tank report feeds with stable public APIs or RSS/metadata endpoints.
3. Replace remaining seed-only signals with country-time-series normalization pipelines.
4. Add a graph or temporal model on top of the agent outputs for forecasting.
5. Add a storage layer for evidence, snapshots, and country reports.
