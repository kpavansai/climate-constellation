const FACTOR_OPTIONS = [
  { value: "political", label: "Political" },
  { value: "policy", label: "Policy" },
  { value: "economic", label: "Economic" },
  { value: "environmental", label: "Environmental" },
  { value: "geographical", label: "Geographical" },
  { value: "transboundary", label: "Transboundary" },
];

const SIGNAL_OPTIONS = {
  political: [
    { value: "", label: "All political indicators" },
    { value: "governance_stability", label: "Governance Stability" },
    { value: "conflict_pressure", label: "Conflict Pressure" },
    { value: "climate_diplomacy", label: "Climate Diplomacy" },
    { value: "administrative_capacity", label: "Administrative Capacity" },
    { value: "policy_continuity", label: "Policy Continuity" },
  ],
  policy: [
    { value: "", label: "All policy indicators" },
    { value: "legislative_momentum", label: "Legislative Momentum" },
    { value: "implementation_delivery", label: "Implementation Delivery" },
    { value: "sectoral_alignment", label: "Sectoral Alignment" },
    { value: "enforcement_quality", label: "Enforcement Quality" },
    { value: "policy_predictability", label: "Policy Predictability" },
  ],
  economic: [
    { value: "", label: "All economic indicators" },
    { value: "green_budget_priority", label: "Green Budget Priority" },
    { value: "fossil_lock_in", label: "Fossil Lock-In" },
    { value: "industrial_expansion_pressure", label: "Industrial Expansion Pressure" },
    { value: "clean_investment_momentum", label: "Clean Investment Momentum" },
    { value: "adaptation_spending", label: "Adaptation Spending" },
  ],
  environmental: [
    { value: "", label: "All environmental indicators" },
    { value: "warming_and_temperature_pressure", label: "Warming and Temperature Pressure" },
    { value: "forest_and_land_change", label: "Forest and Land Change" },
    { value: "water_and_ocean_stress", label: "Water and Ocean Stress" },
    { value: "disaster_extremes", label: "Disaster Extremes" },
    { value: "environmental_governance", label: "Environmental Governance" },
  ],
  geographical: [
    { value: "", label: "All geographical indicators" },
    { value: "terrain_fragility", label: "Terrain Fragility" },
    { value: "watershed_dependence", label: "Watershed Dependence" },
    { value: "coastal_exposure", label: "Coastal Exposure" },
    { value: "mobility_and_displacement", label: "Mobility and Displacement" },
    { value: "urban_land_pressure", label: "Urban Land Pressure" },
  ],
  transboundary: [
    { value: "", label: "All transboundary indicators" },
    { value: "imported_emissions_exposure", label: "Imported Emissions Exposure" },
    { value: "exported_pollution_footprint", label: "Exported Pollution Footprint" },
    { value: "shared_basin_dependency", label: "Shared Basin Dependency" },
    { value: "regional_hazard_propagation", label: "Regional Hazard Propagation" },
    { value: "supply_chain_climate_leakage", label: "Supply Chain Climate Leakage" },
  ],
};

function emptyBundle() {
  return {
    reports: [],
    country_labs: {},
    linkages: [],
    metadata: {},
    global_temperature: null,
    report_count: 0,
  };
}

const state = {
  countries: [],
  baseline: emptyBundle(),
  scenario: null,
  selected: new Set(),
  query: "",
  loading: false,
  scenarioLoading: false,
};

const elements = {
  countryList: document.getElementById("country-list"),
  summaryGrid: document.getElementById("summary-grid"),
  linkageGrid: document.getElementById("linkage-grid"),
  reportGrid: document.getElementById("report-grid"),
  statusText: document.getElementById("status-text"),
  selectionCount: document.getElementById("selection-count"),
  search: document.getElementById("country-search"),
  runButton: document.getElementById("run-analysis"),
  selectAll: document.getElementById("select-all"),
  selectEmitters: document.getElementById("select-emitters"),
  selectVulnerable: document.getElementById("select-vulnerable"),
  clearSelection: document.getElementById("clear-selection"),
  scenarioPrompt: document.getElementById("scenario-prompt"),
  scenarioSource: document.getElementById("scenario-source"),
  scenarioFocus: document.getElementById("scenario-focus"),
  scenarioFactor: document.getElementById("scenario-factor"),
  scenarioSignal: document.getElementById("scenario-signal"),
  scenarioDelta: document.getElementById("scenario-delta"),
  scenarioDeltaValue: document.getElementById("scenario-delta-value"),
  runPromptScenario: document.getElementById("run-prompt-scenario"),
  runManualScenario: document.getElementById("run-manual-scenario"),
  resetScenario: document.getElementById("reset-scenario"),
  scenarioStatus: document.getElementById("scenario-status"),
  scenarioResults: document.getElementById("scenario-results"),
};

/* ── tab switcher (called via inline onclick) ── */
window.switchLabTab = function (btn, cardId, tab) {
  const card = document.getElementById(cardId);
  if (!card) return;
  card.querySelectorAll(".lab-tab-btn").forEach((b) => b.classList.remove("active"));
  card.querySelectorAll(".lab-tab-panel").forEach((p) => p.hidden = true);
  btn.classList.add("active");
  const panel = card.querySelector(`[data-panel="${tab}"]`);
  if (panel) panel.hidden = false;
};

function toneClass(score) {
  if (score >= 0.1) return "tone-positive";
  if (score <= -0.1) return "tone-negative";
  return "tone-neutral";
}

function scoreBar(score) {
  const pct = Math.max(4, Math.min(100, Math.round(((score + 1) / 2) * 100)));
  return `<div class="score-bar"><div class="score-bar-fill ${toneClass(score)}" style="width:${pct}%"></div></div>`;
}

function deltaClass(score) {
  if (score >= 0.03) return "delta-positive";
  if (score <= -0.03) return "delta-negative";
  return "delta-neutral";
}

function formatScore(score) {
  return `${score >= 0 ? "+" : ""}${Number(score).toFixed(2)}`;
}

function formatTemp(value) {
  return `${Number(value).toFixed(2)} C`;
}

function average(values) {
  if (!values.length) return 0;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function percentFromScore(score) {
  return `${Math.max(8, Math.min(100, Math.round(((score + 1) / 2) * 100)))}%`;
}

function unique(values) {
  return [...new Set(values)];
}

function findCountry(code) {
  return state.countries.find((country) => country.code === code);
}

function getSelectedCountries() {
  const chosen = state.countries.filter((country) => state.selected.has(country.code));
  return chosen.length ? chosen : state.countries;
}

function getActiveBundle() {
  return state.scenario ? state.scenario.scenario : state.baseline;
}

function getActiveReports() {
  return getActiveBundle().reports || [];
}

function getActiveCountryLabs() {
  return getActiveBundle().country_labs || {};
}

function getActiveLinkages() {
  return getActiveBundle().linkages || [];
}

function getActiveTemperature() {
  if (state.scenario) {
    return {
      label: state.scenario.temperature.label,
      estimated_warming_c: state.scenario.temperature.scenario_estimated_warming_c,
      pressure_index: state.scenario.temperature.scenario_pressure_index,
      detail: `Baseline ${formatTemp(state.scenario.temperature.baseline_estimated_warming_c)}. Delta ${formatScore(state.scenario.temperature.delta_estimated_warming_c)} C.`,
    };
  }

  return state.baseline.global_temperature || {
    label: "Model-derived global temperature indicator",
    estimated_warming_c: 1.1,
    pressure_index: 0,
    detail: "Run the country analysis to calculate the current indicator.",
  };
}

function lookupBaselineReport(code) {
  return (state.baseline.reports || []).find((report) => report.country.code === code) || null;
}

function updateSelectionCount() {
  elements.selectionCount.textContent = `${state.selected.size} selected`;
}

function matchesQuery(country) {
  const haystack = `${country.name} ${country.code} ${country.groups.join(" ")}`.toLowerCase();
  return haystack.includes(state.query.toLowerCase());
}

function syncSelectOptions(select, options) {
  const previous = select.value;
  select.innerHTML = options
    .map((option) => `<option value="${option.value}">${option.label}</option>`)
    .join("");
  const stillExists = options.some((option) => option.value === previous);
  select.value = stillExists ? previous : options[0]?.value || "";
}

function renderScenarioSignalOptions() {
  const factor = elements.scenarioFactor.value || "political";
  syncSelectOptions(elements.scenarioSignal, SIGNAL_OPTIONS[factor] || SIGNAL_OPTIONS.political);
}

function renderScenarioCountryControls() {
  const countries = getSelectedCountries();
  const options = countries.map((country) => ({
    value: country.code,
    label: `${country.name} (${country.code})`,
  }));
  syncSelectOptions(elements.scenarioSource, options);
  syncSelectOptions(elements.scenarioFocus, options);
}

function renderCountryList() {
  updateSelectionCount();
  const visibleCountries = state.countries.filter(matchesQuery);

  elements.countryList.innerHTML = visibleCountries
    .map((country) => {
      const checked = state.selected.has(country.code) ? "checked" : "";
      const tags = country.groups
        .slice(0, 3)
        .map((group) => `<span class="tag">${group}</span>`)
        .join("");
      return `
        <label class="country-option">
          <input type="checkbox" data-country-code="${country.code}" ${checked}>
          <div>
            <strong>${country.name}</strong>
            <div class="country-code">${country.code}</div>
            <div class="country-tags">${tags}</div>
          </div>
        </label>
      `;
    })
    .join("");

  elements.countryList.querySelectorAll("input[type='checkbox']").forEach((checkbox) => {
    checkbox.addEventListener("change", (event) => {
      const code = event.target.dataset.countryCode;
      if (event.target.checked) {
        state.selected.add(code);
      } else {
        state.selected.delete(code);
      }
      updateSelectionCount();
      renderScenarioCountryControls();
    });
  });

  renderScenarioCountryControls();
}

function summarizeReports(reports) {
  const temperature = getActiveTemperature();
  if (!reports.length) {
    return [
      {
        label: "Countries analyzed",
        value: "0",
        detail: "Choose one or more countries and run the analysis.",
      },
      {
        label: "Average direction",
        value: "0.00",
        detail: "The mean overall score across the selected countries.",
      },
      {
        label: "Highest physical risk",
        value: "None",
        detail: "No country selected yet.",
      },
      {
        label: "Strongest governance",
        value: "None",
        detail: "No country selected yet.",
      },
      {
        label: "Global temperature",
        value: formatTemp(temperature.estimated_warming_c),
        detail: temperature.detail,
      },
    ];
  }

  const averageScore = average(reports.map((report) => report.final_direction.overall_score));
  const highestPhysicalRisk = reports.reduce((winner, report) => {
    if (!winner || report.final_direction.physical_risk > winner.final_direction.physical_risk) {
      return report;
    }
    return winner;
  }, null);
  const strongestGovernance = reports.reduce((winner, report) => {
    if (
      !winner ||
      report.final_direction.governance_readiness > winner.final_direction.governance_readiness
    ) {
      return report;
    }
    return winner;
  }, null);

  return [
    {
      label: "Countries analyzed",
      value: String(reports.length),
      detail: `${unique(reports.flatMap((report) => report.country.groups)).length} cohort tags represented.`,
    },
    {
      label: "Average direction",
      value: formatScore(averageScore),
      detail: "The mean overall direction score across the selected countries.",
    },
    {
      label: "Highest physical risk",
      value: highestPhysicalRisk.country.name,
      detail: `Physical risk ${formatScore(highestPhysicalRisk.final_direction.physical_risk)}.`,
    },
    {
      label: "Strongest governance",
      value: strongestGovernance.country.name,
      detail: `Governance readiness ${formatScore(strongestGovernance.final_direction.governance_readiness)}.`,
    },
    {
      label: "Global temperature",
      value: formatTemp(temperature.estimated_warming_c),
      detail: temperature.detail,
    },
  ];
}

function renderSummaryCards(reports) {
  const cards = summarizeReports(reports);
  elements.summaryGrid.innerHTML = cards
    .map(
      (card) => `
        <article class="summary-card">
          <p class="summary-label">${card.label}</p>
          <p class="summary-value">${card.value}</p>
          <p class="summary-detail">${card.detail}</p>
        </article>
      `
    )
    .join("");
}

function renderValidation(validation) {
  return `<span class="validation-pill ${toneClass(validation.score - 0.5)}">${validation.name}: ${validation.status}</span>`;
}

function renderSubResult(subResult) {
  return `
    <span class="sub-score-pill ${toneClass(subResult.score)}">
      ${subResult.label} ${formatScore(subResult.score)}
    </span>
  `;
}

function renderFactor(factor, baselineFactor = null) {
  const factorDelta = baselineFactor ? factor.score - baselineFactor.score : null;
  const pressures = factor.dominant_pressures.map((item) => `<span class="tag">${item}</span>`).join("");
  const levers = factor.positive_levers.map((item) => `<span class="tag">${item}</span>`).join("");
  const subResults = factor.sub_results.map(renderSubResult).join("");
  const evidence = [...new Set(factor.sub_results.flatMap((subResult) => subResult.evidence_refs))]
    .slice(0, 5)
    .map((ref) => {
      const label = ref.replace(/^https?:\/\//, "").replace(/\/$/, "");
      return `<a class="tag evidence-link" href="${ref}" target="_blank" rel="noreferrer">${label}</a>`;
    })
    .join("");

  return `
    <details class="factor-panel">
      <summary>
        <div class="factor-summary">
          <div class="factor-summary-left">
            <strong>${factor.label}</strong>
            ${scoreBar(factor.score)}
            <div class="factor-meta">
              <span>${factor.direction}</span>
              <span>Now ${formatScore(factor.current_score)}</span>
              <span>Future ${formatScore(factor.future_score)}</span>
              ${baselineFactor ? `<span>Δ ${formatScore(factorDelta)}</span>` : ""}
            </div>
          </div>
          <div class="factor-summary-right">
            ${baselineFactor ? `<span class="delta-badge ${deltaClass(factorDelta)}">${formatScore(factorDelta)}</span>` : ""}
            <span class="direction-pill ${toneClass(factor.score)}">${formatScore(factor.score)}</span>
          </div>
        </div>
      </summary>
      <div class="factor-panel-body">
        <p>${factor.summary}</p>
        ${pressures ? `<h5>Pressure points</h5><div class="country-tags">${pressures}</div>` : ""}
        ${levers ? `<h5>Positive levers</h5><div class="country-tags">${levers}</div>` : ""}
        <h5>Sub-agents</h5>
        <div class="sub-result-list">${subResults}</div>
        ${evidence ? `<h5>Sources</h5><div class="country-tags">${evidence}</div>` : ""}
      </div>
    </details>
  `;
}

function renderReasoningThread(step) {
  return `
    <article class="thread-step">
      <span class="thread-tone tone-${step.tone || "neutral"}">${step.title}</span>
      <p>${step.body}</p>
    </article>
  `;
}

function renderTrajectoryRow(item) {
  return `
    <div class="trajectory-row">
      <div class="trajectory-label">
        <strong>${item.label}</strong>
        <span>${item.direction}</span>
      </div>
      <div class="trajectory-bars">
        <span class="trajectory-chip tone-neutral" style="width:${percentFromScore(item.historical)}"><span>H</span><span>${formatScore(item.historical)}</span></span>
        <span class="trajectory-chip ${toneClass(item.current)}" style="width:${percentFromScore(item.current)}"><span>C</span><span>${formatScore(item.current)}</span></span>
        <span class="trajectory-chip ${toneClass(item.future)}" style="width:${percentFromScore(item.future)}"><span>F</span><span>${formatScore(item.future)}</span></span>
      </div>
    </div>
  `;
}

function renderSpotlightCard(item) {
  const evidence = (item.evidence_refs || [])
    .map((ref) => {
      const label = ref.replace(/^https?:\/\//, "").replace(/\/$/, "");
      return `<a class="tag evidence-link" href="${ref}" target="_blank" rel="noreferrer">${label}</a>`;
    })
    .join("");

  return `
    <article class="spotlight-card">
      <p class="spotlight-kicker">${item.factor}</p>
      <h5>${item.label}</h5>
      <div class="spotlight-metrics">
        <span>Hist ${formatScore(item.historical)}</span>
        <span>Now ${formatScore(item.current)}</span>
        <span>Proj ${formatScore(item.projected)}</span>
      </div>
      <p>${item.summary}</p>
      <div class="country-tags">
        <span class="tag">${item.status}</span>
      </div>
      ${evidence ? `<div class="country-tags">${evidence}</div>` : ""}
    </article>
  `;
}

function renderSourceGroup(group) {
  const sources = (group.sources || [])
    .map((source) => `
      <article class="source-card">
        <div class="source-topline">
          <span class="tag">${source.kind}</span>
          <span class="tag">${source.status}</span>
        </div>
        <h5>${source.title}</h5>
        <p class="source-publisher">${source.publisher}</p>
        <p>${source.why}</p>
        <a class="source-link" href="${source.url}" target="_blank" rel="noreferrer">${source.url.replace(/^https?:\/\//, "")}</a>
      </article>
    `)
    .join("");

  return `
    <section class="source-group">
      <div class="source-group-head">
        <h5>${group.label}</h5>
        <p>${group.description}</p>
      </div>
      <div class="source-grid">${sources}</div>
    </section>
  `;
}

function renderLinkages() {
  const reports = getActiveReports();
  const linkages = getActiveLinkages();

  if (!reports.length) {
    elements.linkageGrid.innerHTML = "";
    return;
  }

  if (!linkages.length) {
    elements.linkageGrid.innerHTML = `
      <article class="empty-state">
        <h4>Linkage explorer</h4>
        <p>Select countries that share borders, basins, or regional climate pathways to surface cross-country hypotheses.</p>
      </article>
    `;
    return;
  }

  const heading = state.scenario ? "Scenario-adjusted linkages" : "Linkage Explorer";
  const subcopy = state.scenario
    ? "These cross-border pathways are being recalculated after your scenario change."
    : "Working hypotheses that connect one country's pressures to another country's climate exposure.";

  elements.linkageGrid.innerHTML = `
    <section class="section-header linkage-header">
      <div>
        <p class="eyebrow">Cross-Border Signals</p>
        <h3>${heading}</h3>
      </div>
      <p class="status-text">${subcopy}</p>
    </section>
    <div class="linkage-cards">
      ${linkages
        .map(
          (item) => `
            <article class="linkage-card">
              <div class="linkage-topline">
                <span class="tag">${item.source_code} -> ${item.target_code}</span>
                <span class="direction-pill ${toneClass(-item.strength)}">Strength ${item.strength.toFixed(2)}</span>
              </div>
              <h4>${item.headline}</h4>
              <p>${item.pathway}</p>
              <div class="country-tags">
                ${item.tags.map((tag) => `<span class="tag">${tag}</span>`).join("")}
              </div>
              <p><strong>Why this matters:</strong> ${item.investment_case}</p>
              <p class="linkage-note">${item.note}</p>
            </article>
          `
        )
        .join("")}
    </div>
  `;
}

function renderImpactCard(item) {
  const factorTags = (item.top_factor_changes || [])
    .map((change) => `<span class="tag">${change.label} ${formatScore(change.delta)}</span>`)
    .join("");

  return `
    <article class="impact-card">
      <div class="impact-topline">
        <span class="tag">${item.role}</span>
        <span class="delta-badge ${deltaClass(item.overall_delta)}">${formatScore(item.overall_delta)}</span>
      </div>
      <h4>${item.country_name}</h4>
      <p class="metric-line"><strong>Transition</strong>${formatScore(item.transition_delta)}</p>
      <p class="metric-line"><strong>Physical risk</strong>${formatScore(item.physical_risk_delta)}</p>
      <p class="metric-line"><strong>Transboundary</strong>${formatScore(item.transboundary_delta)}</p>
      <div class="country-tags">${factorTags}</div>
    </article>
  `;
}

function renderNetworkCard(item) {
  const targetChange = item.top_target_change
    ? `<span class="tag">${item.top_target_change.label} ${formatScore(item.top_target_change.delta)}</span>`
    : `<span class="tag">No major target change</span>`;

  return `
    <article class="network-card">
      <div class="network-topline">
        <span class="tag">${item.source_code} -> ${item.target_code}</span>
        <span class="delta-badge ${deltaClass(item.strength_delta)}">${formatScore(item.strength_delta)}</span>
      </div>
      <h4>${item.headline}</h4>
      <p>${item.pathway}</p>
      <div class="country-tags">
        <span class="tag">Before ${item.strength_before.toFixed(2)}</span>
        <span class="tag">After ${item.strength_after.toFixed(2)}</span>
        ${targetChange}
      </div>
    </article>
  `;
}

function renderScenarioResults() {
  if (!state.scenario) {
    elements.scenarioResults.innerHTML = `
      <article class="empty-state">
        <h4>Scenario output</h4>
        <p>Type a question or apply a manual shift to see how one country's factor change propagates into the wider climate system.</p>
      </article>
    `;
    return;
  }

  const request = state.scenario.request || {};
  const temperature = state.scenario.temperature || {};
  const localLens = state.scenario.local_lens || {};
  const assumptions = (request.assumptions || [])
    .map((item) => `<span class="scenario-chip">${item}</span>`)
    .join("");
  const impactCards = (state.scenario.country_impacts || []).slice(0, 6).map(renderImpactCard).join("");
  const networkCards = (state.scenario.impact_network || []).slice(0, 6).map(renderNetworkCard).join("");
  const focusTags = (localLens.top_factor_changes || [])
    .map((change) => `<span class="tag">${change.label} ${formatScore(change.delta)}</span>`)
    .join("");

  elements.scenarioResults.innerHTML = `
    <section class="scenario-output-grid">
      <article class="scenario-output-card">
        <p class="eyebrow">Scenario Response</p>
        <h4>${request.title || "Scenario"}</h4>
        <p>${state.scenario.response_text}</p>
        <div class="scenario-chips">
          <span class="scenario-chip">Source ${request.source_country_code}</span>
          <span class="scenario-chip">Factor ${(request.factor_key || "").replace(/^./, (value) => value.toUpperCase())}</span>
          ${request.signal_key ? `<span class="scenario-chip">${request.signal_key.replaceAll("_", " ")}</span>` : ""}
          <span class="scenario-chip">Delta ${formatScore(request.delta || 0)}</span>
        </div>
        ${assumptions ? `<div class="scenario-chips">${assumptions}</div>` : ""}
      </article>

      <article class="scenario-output-card">
        <p class="eyebrow">Temperature Indicator</p>
        <h4>${temperature.label || "Model-derived global temperature indicator"}</h4>
        <div class="temp-value">${formatTemp(temperature.scenario_estimated_warming_c || 0)}</div>
        <p>${temperature.confidence_note || ""}</p>
        <div class="temp-comparison">
          <div class="temp-cell">
            <strong>Baseline</strong>
            <span>${formatTemp(temperature.baseline_estimated_warming_c || 0)}</span>
          </div>
          <div class="temp-cell">
            <strong>Scenario</strong>
            <span>${formatTemp(temperature.scenario_estimated_warming_c || 0)}</span>
          </div>
          <div class="temp-cell">
            <strong>Delta</strong>
            <span class="${deltaClass(temperature.delta_estimated_warming_c || 0)}">${formatScore(temperature.delta_estimated_warming_c || 0)} C</span>
          </div>
        </div>
      </article>

      <article class="scenario-output-card">
        <p class="eyebrow">Local Lens</p>
        <h4>${localLens.headline || "Local lens"}</h4>
        <p>${localLens.summary || "No local lens has been calculated yet."}</p>
        <div class="scenario-chips">
          <span class="scenario-chip">${localLens.directness || "direct"}</span>
          <span class="scenario-chip">${localLens.country_code || ""}</span>
        </div>
        <div class="country-tags">${focusTags}</div>
      </article>
    </section>

    <section>
      <div class="section-header">
        <div>
          <p class="eyebrow">Scenario Impact</p>
          <h3>Country Movement</h3>
        </div>
        <p class="status-text">These cards compare the baseline run with the scenario-adjusted run.</p>
      </div>
      <div class="impact-grid">${impactCards}</div>
    </section>

    <section>
      <div class="section-header">
        <div>
          <p class="eyebrow">Interlinkage Map</p>
          <h3>System Spillovers</h3>
        </div>
        <p class="status-text">This board shows where the source-country shift transmits most strongly into other countries.</p>
      </div>
      <div class="network-grid">${networkCards}</div>
    </section>
  `;
}

function renderCountryCard(report) {
  const activeLabs = getActiveCountryLabs();
  const lab = activeLabs[report.country.code];
  const cardId = `card-${report.country.code}`;
  const tags = report.country.groups.map((group) => `<span class="tag">${group}</span>`).join("");
  const validations = report.validations.map(renderValidation).join("");
  const priorities = report.final_direction.investment_priorities
    .map((item) => `<li>${item}</li>`)
    .join("");
  const baselineReport = state.scenario ? lookupBaselineReport(report.country.code) : null;
  const deltaMarkup = baselineReport
    ? `<span class="delta-badge ${deltaClass(report.final_direction.overall_score - baselineReport.final_direction.overall_score)}">Δ ${formatScore(report.final_direction.overall_score - baselineReport.final_direction.overall_score)}</span>`
    : "";
  const factors = report.factor_results
    .map((factor) => {
      const baselineFactor = baselineReport
        ? baselineReport.factor_results.find((item) => item.factor_key === factor.factor_key)
        : null;
      return renderFactor(factor, baselineFactor);
    })
    .join("");

  /* ── lab tabs ── */
  const labSection = lab ? (() => {
    const reasoning  = lab.reasoning_path.map(renderReasoningThread).join("");
    const trajectory = lab.factor_trajectory.map(renderTrajectoryRow).join("");
    const spotlights = lab.signal_spotlights.map(renderSpotlightCard).join("");
    const sourceGroups = lab.source_groups.map(renderSourceGroup).join("");
    const tabs = [
      { key: "reasoning",  label: "Reasoning" },
      { key: "trajectory", label: "Trajectory" },
      { key: "spotlights", label: "Spotlights" },
      { key: "sources",    label: "Sources" },
    ];
    const tabBtns = tabs
      .map((t, i) => `<button class="lab-tab-btn${i === 0 ? " active" : ""}" onclick="switchLabTab(this,'${cardId}','${t.key}')">${t.label}</button>`)
      .join("");
    return `
      <div class="country-lab">
        <div class="lab-tab-bar">${tabBtns}</div>
        <div class="lab-tab-panel" data-panel="reasoning">
          <div class="thread-grid">${reasoning}</div>
        </div>
        <div class="lab-tab-panel" data-panel="trajectory" hidden>
          <div class="trajectory-board">${trajectory}</div>
        </div>
        <div class="lab-tab-panel" data-panel="spotlights" hidden>
          <div class="spotlight-grid">${spotlights}</div>
        </div>
        <div class="lab-tab-panel" data-panel="sources" hidden>
          <div class="source-board">${sourceGroups}</div>
        </div>
      </div>`;
  })() : "";

  return `
    <article class="country-card" id="${cardId}">
      <header>
        <div class="card-title-group">
          <h4>${report.country.name}</h4>
          <div class="country-code">${report.country.code}</div>
          <div class="country-tags">${tags}</div>
        </div>
        <div class="card-header-right">
          ${deltaMarkup}
          <span class="direction-pill ${toneClass(report.final_direction.overall_score)}">
            ${report.final_direction.direction}
          </span>
        </div>
      </header>

      <p class="country-summary">${report.final_direction.summary}</p>

      <div class="metric-row">
        <div class="metric-tile">
          <span class="label">Overall</span>
          <span class="value">${formatScore(report.final_direction.overall_score)}</span>
          ${scoreBar(report.final_direction.overall_score)}
        </div>
        <div class="metric-tile">
          <span class="label">Transition</span>
          <span class="value">${formatScore(report.final_direction.transition_momentum)}</span>
          ${scoreBar(report.final_direction.transition_momentum)}
        </div>
        <div class="metric-tile">
          <span class="label">Phys. Risk</span>
          <span class="value">${formatScore(report.final_direction.physical_risk)}</span>
          ${scoreBar(report.final_direction.physical_risk)}
        </div>
      </div>

      <div class="validation-row">${validations}</div>

      ${labSection}

      <details class="factors-section">
        <summary class="factors-toggle">
          <span>Factor Analysis</span>
          <span class="factors-count">${report.factor_results.length} factors</span>
        </summary>
        <div class="factor-stack">${factors}</div>
      </details>

      <details class="factors-section">
        <summary class="factors-toggle">
          <span>Investment Priorities</span>
          <span class="factors-count">${report.final_direction.investment_priorities.length} items</span>
        </summary>
        <ul class="priority-list">${priorities}</ul>
      </details>
    </article>
  `;
}

function renderReports() {
  const reports = getActiveReports();
  renderSummaryCards(reports);
  renderScenarioResults();
  renderLinkages();

  if (!reports.length) {
    elements.reportGrid.innerHTML = `
      <div class="empty-state">
        <h4>No countries selected</h4>
        <p>Select one or more countries on the left and run the analysis.</p>
      </div>
    `;
    return;
  }

  elements.reportGrid.innerHTML = reports.map(renderCountryCard).join("");
}

async function fetchCountries() {
  const response = await fetch("/api/countries");
  if (!response.ok) {
    throw new Error("Unable to load country list.");
  }
  const countries = await response.json();
  state.countries = countries;
  state.selected = new Set(countries.map((country) => country.code));
  renderCountryList();
}

function setRunButtonsDisabled(disabled) {
  elements.runButton.disabled = disabled;
}

function setScenarioButtonsDisabled(disabled) {
  elements.runPromptScenario.disabled = disabled;
  elements.runManualScenario.disabled = disabled;
  elements.resetScenario.disabled = disabled;
}

async function fetchReports() {
  if (!state.selected.size) {
    state.baseline = emptyBundle();
    state.scenario = null;
    elements.statusText.textContent = "No countries selected yet.";
    elements.scenarioStatus.textContent = "Select at least one country to simulate a scenario.";
    renderReports();
    return;
  }

  state.loading = true;
  setRunButtonsDisabled(true);
  elements.statusText.textContent = "Running parallel agents...";

  const query = [...state.selected]
    .map((code) => `country=${encodeURIComponent(code)}`)
    .join("&");
  const response = await fetch(`/api/reports?${query}`);
  if (!response.ok) {
    throw new Error("Unable to run the analysis.");
  }

  state.baseline = await response.json();
  state.scenario = null;

  const overlay = state.baseline.metadata.overlay || {};
  const generatedAt = overlay.generated_at ? new Date(overlay.generated_at).toLocaleString() : null;
  elements.statusText.textContent = generatedAt
    ? `Showing ${state.baseline.report_count} country outlooks. Live overlay refreshed ${generatedAt}.`
    : `Showing ${state.baseline.report_count} country outlooks.`;
  elements.scenarioStatus.textContent =
    "Prompt a scenario or move one factor manually to see how the system reacts.";

  state.loading = false;
  setRunButtonsDisabled(false);
  renderReports();
}

function buildScenarioPayload(mode) {
  return {
    mode,
    countries: [...state.selected],
    prompt: elements.scenarioPrompt.value.trim(),
    source_country: elements.scenarioSource.value,
    focus_country: elements.scenarioFocus.value,
    factor: elements.scenarioFactor.value,
    signal_key: elements.scenarioSignal.value,
    delta: Number(elements.scenarioDelta.value),
  };
}

async function fetchScenario(mode) {
  if (!state.selected.size) {
    throw new Error("Select at least one country before running a scenario.");
  }
  if (mode === "prompt" && !elements.scenarioPrompt.value.trim()) {
    throw new Error("Write a prompt scenario or use the manual shift controls.");
  }

  state.scenarioLoading = true;
  setScenarioButtonsDisabled(true);
  elements.scenarioStatus.textContent = "Simulating country-to-country spillovers...";

  const response = await fetch("/api/scenario", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(buildScenarioPayload(mode)),
  });
  if (!response.ok) {
    throw new Error("Unable to run the scenario simulation.");
  }

  state.scenario = await response.json();
  elements.scenarioStatus.textContent = `${state.scenario.request.title} is now active. The country cards below show the scenario-adjusted outlooks.`;
  elements.statusText.textContent = "Showing scenario-adjusted country outlooks and recalculated spillovers.";
  state.scenarioLoading = false;
  setScenarioButtonsDisabled(false);
  renderReports();
}

function resetScenario() {
  state.scenario = null;
  elements.scenarioStatus.textContent =
    "Scenario reset. The dashboard is back on the baseline analysis.";
  const overlay = state.baseline.metadata.overlay || {};
  const generatedAt = overlay.generated_at ? new Date(overlay.generated_at).toLocaleString() : null;
  elements.statusText.textContent = generatedAt
    ? `Showing ${state.baseline.report_count} country outlooks. Live overlay refreshed ${generatedAt}.`
    : `Showing ${state.baseline.report_count} country outlooks.`;
  renderReports();
}

function selectWhere(predicate) {
  state.selected = new Set(state.countries.filter(predicate).map((country) => country.code));
  renderCountryList();
}

function handleError(error, surface = "main") {
  console.error(error);
  state.loading = false;
  state.scenarioLoading = false;
  setRunButtonsDisabled(false);
  setScenarioButtonsDisabled(false);
  if (surface === "scenario") {
    elements.scenarioStatus.textContent = error.message;
  } else {
    elements.statusText.textContent = error.message;
  }
}

function wireEvents() {
  elements.search.addEventListener("input", (event) => {
    state.query = event.target.value;
    renderCountryList();
  });

  elements.runButton.addEventListener("click", () => {
    fetchReports().catch((error) => handleError(error, "main"));
  });

  elements.selectAll.addEventListener("click", () => {
    selectWhere(() => true);
  });

  elements.selectEmitters.addEventListener("click", () => {
    selectWhere((country) => country.groups.includes("major-emitter"));
  });

  elements.selectVulnerable.addEventListener("click", () => {
    selectWhere((country) => country.groups.includes("vulnerable"));
  });

  elements.clearSelection.addEventListener("click", () => {
    state.selected = new Set();
    state.baseline = emptyBundle();
    state.scenario = null;
    renderCountryList();
    renderReports();
    elements.statusText.textContent = "No countries selected yet.";
    elements.scenarioStatus.textContent = "Select at least one country to simulate a scenario.";
  });

  elements.scenarioFactor.addEventListener("change", () => {
    renderScenarioSignalOptions();
  });

  elements.scenarioDelta.addEventListener("input", (event) => {
    elements.scenarioDeltaValue.textContent = Number(event.target.value).toFixed(2);
  });

  elements.runPromptScenario.addEventListener("click", () => {
    fetchScenario("prompt").catch((error) => handleError(error, "scenario"));
  });

  elements.runManualScenario.addEventListener("click", () => {
    fetchScenario("manual").catch((error) => handleError(error, "scenario"));
  });

  elements.resetScenario.addEventListener("click", () => {
    resetScenario();
  });

  elements.scenarioPrompt.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      fetchScenario("prompt").catch((error) => handleError(error, "scenario"));
    }
  });
}

function seedScenarioControls() {
  syncSelectOptions(elements.scenarioFactor, FACTOR_OPTIONS);
  renderScenarioSignalOptions();
  renderScenarioCountryControls();
  elements.scenarioDeltaValue.textContent = Number(elements.scenarioDelta.value).toFixed(2);
}

async function init() {
  wireEvents();
  seedScenarioControls();
  try {
    await fetchCountries();
    await fetchReports();
  } catch (error) {
    handleError(error, "main");
  }
}

init();
