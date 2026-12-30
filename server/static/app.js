const state = {
  lang: "en",
  theme: "dark",
  meta: null,
  multiProjectMode: false,
  serverProjects: [],
  lastAiEstimate: null,
  calcTimer: null,
};

const $ = (id) => document.getElementById(id);

function tr(key) {
  const dict = state.meta?.i18n?.[state.lang] || state.meta?.i18n?.en || {};
  return dict[key] || key;
}

function localizedName(item) {
  if (!item) return "";
  return item[`name_${state.lang}`] || item.name_en || "";
}

function showToast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 2500);
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

function populateSelect(selectEl, itemsMapOrArr, isArray = false) {
  const prev = selectEl.value;
  selectEl.innerHTML = "";
  if (isArray) {
    for (const item of itemsMapOrArr) {
      const opt = document.createElement("option");
      opt.value = item.id;
      opt.textContent = localizedName(item);
      selectEl.appendChild(opt);
    }
  } else {
    for (const [key, item] of Object.entries(itemsMapOrArr)) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = localizedName(item);
      selectEl.appendChild(opt);
    }
  }
  if (prev && [...selectEl.options].some((o) => o.value === prev)) {
    selectEl.value = prev;
  }
}

function applyTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  $("theme-toggle").textContent = theme === "dark" ? "🌙" : "☀️";
}

function syncStatusBadges() {
  $("badge-high-io").classList.toggle("hidden", !$("high-io-enabled").checked);
  $("badge-gpu").classList.toggle("hidden", !$("gpu-enabled").checked);
  const activeText = state.lang === "fa" ? "فعال" : "Active";
  $("badge-high-io").textContent = activeText;
  $("badge-gpu").textContent = activeText;
}

function applyLanguage() {
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "fa" ? "rtl" : "ltr";
  $("lang-en").classList.toggle("active", state.lang === "en");
  $("lang-fa").classList.toggle("active", state.lang === "fa");

  $("app-title").textContent = tr("app_title");
  $("app-subtitle").textContent = tr("app_subtitle");
  $("lbl-server-config").textContent = tr("server_config_header");
  $("lbl-platform").textContent = tr("platform");
  $("lbl-headroom").textContent = tr("headroom");
  $("lbl-ha-mode").textContent = tr("ha_mode");
  $("lbl-db-repl").textContent = tr("db_repl");
  $("lbl-multi-toggle").textContent = tr("multi_project_toggle");
  $("lbl-multi-help").textContent = tr("multi_project_help");
  $("lbl-gemini-key").textContent = tr("gemini_key_label");
  $("gemini-status").textContent = state.meta.gemini_configured
    ? (state.lang === "fa" ? "✓ کلید در .env تنظیم شده است." : "✓ Configured in .env (override optional)")
    : tr("gemini_key_help");

  $("tab-btn-calc").textContent = `🧮 ${tr("tab_calculator")}`;
  $("tab-btn-ai").textContent = `✨ ${tr("tab_ask_ai")}`;

  $("lbl-load-preset").textContent = tr("load_preset");
  $("btn-apply-preset").textContent = tr("apply_preset");
  $("lbl-project-details").textContent = tr("project_details");
  $("lbl-project-name").textContent = tr("project_name");
  $("lbl-scale-mode").textContent = tr("scale_mode");
  $("lbl-scale-example-opt").textContent = tr("scale_mode_example");
  $("lbl-scale-exact-opt").textContent = tr("scale_mode_exact");
  $("lbl-scale-example").textContent = tr("scale_example");
  $("lbl-daily-users").textContent = tr("daily_users");
  $("lbl-concurrent-users").textContent = tr("concurrent_users");
  $("lbl-rps-ex").textContent = tr("rps_override");
  $("lbl-rps-exact").textContent = tr("rps_override");

  $("lbl-frontend-section").textContent = tr("frontend_section");
  $("lbl-frontend-pkg").textContent = tr("frontend_package");
  $("lbl-offload-cdn").textContent = tr("offload_cdn");
  $("lbl-build-spike").textContent = tr("include_build_spike");

  $("lbl-backend-section").textContent = tr("backend_section");
  $("lbl-backend-fw").textContent = tr("backend_framework");
  $("lbl-include-db").textContent = tr("include_db");
  $("lbl-db-size").textContent = tr("db_size_gb");
  $("lbl-cache-hit").textContent = tr("cache_hit_ratio");

  $("lbl-high-io-summary").textContent = tr("high_io_toggle");
  $("lbl-high-io-toggle").textContent = tr("high_io_toggle");
  $("lbl-target-iops").textContent = tr("target_iops");
  $("lbl-target-mbps").textContent = tr("target_mbps");
  $("lbl-rw-ratio").textContent = tr("rw_ratio");
  $("lbl-storage-tier").textContent = tr("storage_tier");
  $("lbl-storage-repl").textContent = tr("storage_repl");

  $("lbl-gpu-summary").textContent = tr("gpu_toggle");
  $("lbl-gpu-toggle").textContent = tr("gpu_toggle");
  $("lbl-gpu-workload").textContent = tr("gpu_workload");
  $("lbl-model-params").textContent = tr("model_params");
  $("lbl-quantization").textContent = tr("quantization");
  $("lbl-gpu-streams").textContent = tr("gpu_streams");

  $("lbl-custom-summary").textContent = tr("custom_ai_section");
  $("lbl-custom-vcpu").textContent = tr("custom_vcpu");
  $("lbl-custom-ram").textContent = tr("custom_ram");
  $("lbl-custom-disk").textContent = tr("custom_disk");
  $("lbl-custom-iops").textContent = tr("custom_iops");
  $("lbl-custom-bw").textContent = tr("custom_bw");
  $("lbl-custom-gpu").textContent = tr("custom_gpu_vram");

  $("btn-add-project").textContent = `➕ ${tr("add_project_btn")}`;
  $("btn-clear-projects").textContent = `🗑️ ${tr("clear_projects")}`;
  $("lbl-results-header").textContent = tr("results_header");
  $("lbl-per-node-caption").textContent = tr("per_node_caption");
  $("lbl-breakdown-header").textContent = tr("breakdown_header");
  $("lbl-tiers-header").textContent = tr("tiers_header");
  $("btn-export-md").textContent = `📄 ${tr("download_md")}`;
  $("btn-export-json").textContent = `🧾 ${tr("download_json")}`;

  $("lbl-ai-intro").textContent = tr("ai_intro");
  $("lbl-ai-query").textContent = tr("ai_query_label");
  $("ai-query").placeholder = tr("ai_query_placeholder");
  $("btn-ask-ai").textContent = `✨ ${tr("ai_ask_btn")}`;

  const bm = state.meta.benchmarks;
  populateSelect($("platform"), bm.platforms);
  populateSelect($("scale-example"), bm.scale_examples);
  populateSelect($("frontend-package"), bm.frontend_packages);
  populateSelect($("backend-framework"), bm.backend_frameworks);
  populateSelect($("storage-tier"), bm.storage_profiles);
  populateSelect($("gpu-workload"), bm.gpu_workloads);

  const prevHa = $("ha-mode").value || "none";
  $("ha-mode").innerHTML = `
    <option value="none">${escapeHtml(tr("ha_none"))}</option>
    <option value="n_plus_1">${escapeHtml(tr("ha_n_plus_1"))}</option>
    <option value="active_active">${escapeHtml(tr("ha_active_active"))}</option>
  `;
  $("ha-mode").value = prevHa;

  const prevPreset = $("preset-select").value || "__none__";
  $("preset-select").innerHTML = `<option value="__none__">${escapeHtml(tr("preset_none"))}</option>`;
  for (const p of state.meta.presets) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = localizedName(p);
    $("preset-select").appendChild(opt);
  }
  $("preset-select").value = prevPreset;

  syncStatusBadges();
  renderProjectList();
  if (state.lastAiEstimate) renderAiResult(state.lastAiEstimate);
  scheduleCalculate();
}

function getScaleMode() {
  return document.querySelector('input[name="scale-mode"]:checked')?.value || "example";
}

function syncScaleVisibility() {
  const mode = getScaleMode();
  $("scale-example-row").classList.toggle("hidden", mode !== "example");
  $("scale-exact-row").classList.toggle("hidden", mode !== "exact");
}

function readServerConfig() {
  return {
    platform: $("platform").value || "linux_vps",
    headroom_percent: Number($("headroom").value),
    ha_redundancy: $("ha-mode").value || "none",
    db_replication_multiplier: Number($("db-repl").value),
  };
}

function readCurrentProject() {
  const mode = getScaleMode();
  const rpsRaw = Number(mode === "example" ? $("rps-override-ex").value : $("rps-override-exact").value);
  return {
    project_name: $("project-name").value.trim() || "Project",
    scale_mode: mode,
    scale_example: $("scale-example").value || "startup_saas",
    daily_users: Number($("daily-users").value) || 0,
    concurrent_users: Number($("concurrent-users").value) || 0,
    rps_override: rpsRaw > 0 ? rpsRaw : null,
    frontend_package: $("frontend-package").value || "react_vite_spa",
    offload_static_to_cdn: $("offload-cdn").checked,
    include_build_spike: $("build-spike").checked,
    backend_framework: $("backend-framework").value || "fastapi_python",
    include_database: $("include-db").checked,
    db_size_gb: Number($("db-size").value) || 0,
    cache_hit_ratio: Number($("cache-hit").value) || 0,
    high_io_enabled: $("high-io-enabled").checked,
    target_iops: Number($("target-iops").value) || 0,
    target_throughput_mbps: Number($("target-mbps").value) || 0,
    read_write_ratio: $("rw-ratio").value || "70/30",
    storage_tier: $("storage-tier").value || "nvme_gen4",
    storage_replication_factor: Number($("storage-repl").value) || 1.0,
    gpu_enabled: $("gpu-enabled").checked,
    gpu_workload: $("gpu-workload").value || "llm_inference",
    model_billions_params: Number($("model-params").value) || 7.0,
    quantization: $("quantization").value || "int4",
    gpu_concurrent_streams: Number($("gpu-streams").value) || 1,
    custom_vcpu: Number($("custom-vcpu").value) || 0,
    custom_ram_gb: Number($("custom-ram").value) || 0,
    custom_disk_gb: Number($("custom-disk").value) || 0,
    custom_iops: Number($("custom-iops").value) || 0,
    custom_bandwidth_gb: Number($("custom-bw").value) || 0,
    custom_gpu_vram_gb: Number($("custom-gpu-vram").value) || 0,
  };
}

function loadProjectIntoForm(cfg) {
  $("project-name").value = cfg.project_name || "Main Project";
  const mode = cfg.scale_mode || "example";
  document.querySelectorAll('input[name="scale-mode"]').forEach((r) => {
    r.checked = r.value === mode;
  });
  syncScaleVisibility();

  if (cfg.scale_example) $("scale-example").value = cfg.scale_example;
  $("daily-users").value = cfg.daily_users ?? 5000;
  $("concurrent-users").value = cfg.concurrent_users ?? 150;
  const rpsVal = cfg.rps_override ?? 0;
  $("rps-override-ex").value = rpsVal;
  $("rps-override-exact").value = rpsVal;

  $("frontend-package").value = cfg.frontend_package || "react_vite_spa";
  $("offload-cdn").checked = Boolean(cfg.offload_static_to_cdn);
  $("build-spike").checked = Boolean(cfg.include_build_spike);
  $("backend-framework").value = cfg.backend_framework || "fastapi_python";
  $("include-db").checked = cfg.include_database !== false;
  $("db-size").value = cfg.db_size_gb ?? 12;
  $("cache-hit").value = cfg.cache_hit_ratio ?? 0.3;
  $("cache-hit-val").textContent = `${Math.round((cfg.cache_hit_ratio ?? 0.3) * 100)}%`;

  $("high-io-enabled").checked = Boolean(cfg.high_io_enabled);
  $("details-high-io").open = Boolean(cfg.high_io_enabled);
  $("target-iops").value = cfg.target_iops ?? 5000;
  $("target-mbps").value = cfg.target_throughput_mbps ?? 250;
  $("rw-ratio").value = cfg.read_write_ratio || "70/30";
  $("storage-tier").value = cfg.storage_tier || "nvme_gen4";
  $("storage-repl").value = cfg.storage_replication_factor ?? 1.0;
  $("storage-repl-val").textContent = `${Number($("storage-repl").value).toFixed(1)}x`;

  $("gpu-enabled").checked = Boolean(cfg.gpu_enabled);
  $("details-gpu").open = Boolean(cfg.gpu_enabled);
  $("gpu-workload").value = cfg.gpu_workload || "llm_inference";
  $("model-params").value = cfg.model_billions_params ?? 7;
  $("quantization").value = cfg.quantization || "int4";
  $("gpu-streams").value = cfg.gpu_concurrent_streams ?? 4;

  $("custom-vcpu").value = cfg.custom_vcpu ?? 0;
  $("custom-ram").value = cfg.custom_ram_gb ?? 0;
  $("custom-disk").value = cfg.custom_disk_gb ?? 0;
  $("custom-iops").value = cfg.custom_iops ?? 0;
  $("custom-bw").value = cfg.custom_bandwidth_gb ?? 0;
  $("custom-gpu-vram").value = cfg.custom_gpu_vram_gb ?? 0;
  $("details-custom").open =
    (cfg.custom_vcpu || 0) > 0 || (cfg.custom_ram_gb || 0) > 0 || (cfg.custom_disk_gb || 0) > 0;

  syncStatusBadges();
  scheduleCalculate();
}

function getActiveProjects() {
  return state.multiProjectMode ? state.serverProjects : [readCurrentProject()];
}

function renderProjectList() {
  $("lbl-added-projects").innerHTML = `${escapeHtml(tr("added_projects"))} (<span id="project-count">${state.serverProjects.length}</span>)`;
  const list = $("project-list");
  list.innerHTML = "";
  if (!state.serverProjects.length) {
    list.innerHTML = `<p class="hint">${escapeHtml(tr("no_projects_yet"))}</p>`;
    return;
  }
  state.serverProjects.forEach((p, idx) => {
    const div = document.createElement("div");
    div.className = "project-item";
    div.innerHTML = `
      <div>
        <strong>${idx + 1}. ${escapeHtml(p.project_name)}</strong>
        <div class="hint">Frontend: <code>${escapeHtml(p.frontend_package)}</code> | Backend: <code>${escapeHtml(p.backend_framework)}</code></div>
      </div>
      <button type="button" class="btn btn-danger" data-remove="${idx}">${escapeHtml(tr("remove_project"))}</button>
    `;
    div.querySelector("[data-remove]").addEventListener("click", () => {
      state.serverProjects.splice(idx, 1);
      renderProjectList();
      scheduleCalculate();
    });
    list.appendChild(div);
  });
}

function scheduleCalculate() {
  clearTimeout(state.calcTimer);
  state.calcTimer = setTimeout(runCalculate, 120);
}

async function runCalculate() {
  const projects = getActiveProjects();
  const resultsCard = $("results-section");
  if (!projects.length) {
    resultsCard.classList.add("hidden");
    return;
  }
  resultsCard.classList.remove("hidden");

  const res = await fetch("/api/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      server_config: readServerConfig(),
      projects,
      lang: state.lang,
    }),
  });
  if (!res.ok) return;
  const data = await res.json();
  renderResults(data);
}

function buildShareBar(title, segments) {
  const total = segments.reduce((acc, s) => acc + s.val, 0);
  if (total <= 0) return "";
  const active = segments.filter((s) => s.val > 0);
  return `
    <div class="share-box">
      <div class="share-title">${escapeHtml(title)}</div>
      <div class="share-track">
        ${active
          .map((s) => `<div class="share-seg" style="width:${(s.val / total) * 100}%; background:${s.color}" title="${escapeHtml(s.label)}: ${s.val}"></div>`)
          .join("")}
      </div>
      <div class="share-legend">
        ${active
          .map((s) => `<span class="legend-item"><span class="legend-dot" style="background:${s.color}"></span>${escapeHtml(s.label)} (${Math.round((s.val / total) * 100)}%)</span>`)
          .join("")}
      </div>
    </div>
  `;
}

function renderResults(data) {
  const rec = data.recommended;
  const gpuText = rec.gpu_vram_gb > 0 ? `${rec.gpu_count}x (${rec.gpu_vram_gb} GB)` : (state.lang === "fa" ? "ندارد" : "None");
  $("metrics-grid").innerHTML = `
    <div class="metric-card"><div class="metric-label">⚡ ${escapeHtml(tr("metric_vcpu"))}</div><div class="metric-value">${data.recommended_vcpu_int}</div><div class="metric-sub">raw ${rec.vcpu}</div></div>
    <div class="metric-card"><div class="metric-label">🧠 ${escapeHtml(tr("metric_ram"))}</div><div class="metric-value">${data.recommended_ram_gb_int} GB</div><div class="metric-sub">raw ${rec.ram_gb} GB</div></div>
    <div class="metric-card"><div class="metric-label">💾 ${escapeHtml(tr("metric_disk"))}</div><div class="metric-value">${data.recommended_disk_gb_int} GB</div><div class="metric-sub">${escapeHtml(data.recommended_storage_tier)}</div></div>
    <div class="metric-card"><div class="metric-label">🚀 ${escapeHtml(tr("metric_iops"))}</div><div class="metric-value">${rec.iops.toLocaleString()}</div><div class="metric-sub">${rec.throughput_mbps} MB/s</div></div>
    <div class="metric-card"><div class="metric-label">🌐 ${escapeHtml(tr("metric_bw"))}</div><div class="metric-value">${Math.round(rec.monthly_bandwidth_gb).toLocaleString()} GB</div><div class="metric-sub">/ mo</div></div>
    <div class="metric-card"><div class="metric-label">🎮 ${escapeHtml(tr("metric_gpu"))}</div><div class="metric-value">${escapeHtml(gpuText)}</div><div class="metric-sub">${escapeHtml(tr("metric_nodes"))}: ${data.node_count}</div></div>
  `;

  $("warnings-box").innerHTML = (data.warnings || [])
    .map((w) => `<div class="warning-banner">⚠️ ${escapeHtml(w)}</div>`)
    .join("");

  // Aggregate subsystem share bars across all projects + OS
  const feVcpu = data.projects.reduce((s, p) => s + p.frontend.vcpu, 0);
  const beVcpu = data.projects.reduce((s, p) => s + p.backend.vcpu, 0);
  const dbVcpu = data.projects.reduce((s, p) => s + p.database_io.vcpu, 0);
  const gpuVcpu = data.projects.reduce((s, p) => s + p.gpu.vcpu + p.custom.vcpu, 0);

  const feRam = data.projects.reduce((s, p) => s + p.frontend.ram_gb, 0);
  const beRam = data.projects.reduce((s, p) => s + p.backend.ram_gb, 0);
  const dbRam = data.projects.reduce((s, p) => s + p.database_io.ram_gb, 0);
  const gpuRam = data.projects.reduce((s, p) => s + p.gpu.ram_gb + p.custom.ram_gb, 0);

  const cpuTitle = state.lang === "fa" ? "سهم مصرف vCPU بین بخش‌ها" : "vCPU Share by Subsystem";
  const ramTitle = state.lang === "fa" ? "سهم مصرف RAM بین بخش‌ها" : "RAM Share by Subsystem";

  $("share-bars").innerHTML =
    buildShareBar(cpuTitle, [
      { label: tr("sub_frontend"), val: feVcpu, color: "var(--fe-color)" },
      { label: tr("sub_backend"), val: beVcpu, color: "var(--be-color)" },
      { label: tr("sub_db_io"), val: dbVcpu, color: "var(--db-color)" },
      { label: tr("sub_gpu"), val: gpuVcpu, color: "var(--gpu-color)" },
      { label: "OS", val: data.platform_overhead.vcpu, color: "var(--os-color)" },
    ]) +
    buildShareBar(ramTitle, [
      { label: tr("sub_frontend"), val: feRam, color: "var(--fe-color)" },
      { label: tr("sub_backend"), val: beRam, color: "var(--be-color)" },
      { label: tr("sub_db_io"), val: dbRam, color: "var(--db-color)" },
      { label: tr("sub_gpu"), val: gpuRam, color: "var(--gpu-color)" },
      { label: "OS", val: data.platform_overhead.ram_gb, color: "var(--os-color)" },
    ]);

  const bContainer = $("breakdown-container");
  bContainer.innerHTML = "";
  for (const p of data.projects) {
    const rows = [
      [tr("sub_frontend"), p.frontend],
      [tr("sub_backend"), p.backend],
      [tr("sub_db_io"), p.database_io],
      [tr("sub_gpu"), p.gpu],
    ];
    if (p.custom.vcpu > 0 || p.custom.ram_gb > 0 || p.custom.disk_gb > 0) {
      rows.push([tr("sub_custom"), p.custom]);
    }

    const box = document.createElement("div");
    box.className = "breakdown-box";
    box.innerHTML = `
      <div class="breakdown-title">📦 ${escapeHtml(p.project_name)} — ${p.subtotal.vcpu} vCPU | ${p.subtotal.ram_gb} GB RAM | ${p.subtotal.disk_gb} GB Disk</div>
      <table>
        <thead>
          <tr>
            <th>${escapeHtml(tr("col_subsystem"))}</th>
            <th>${escapeHtml(tr("col_vcpu"))}</th>
            <th>${escapeHtml(tr("col_ram"))}</th>
            <th>${escapeHtml(tr("col_disk"))}</th>
            <th>${escapeHtml(tr("col_iops"))}</th>
            <th>${escapeHtml(tr("col_bw"))}</th>
            <th>${escapeHtml(tr("col_gpu"))}</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              ([name, sub]) => `
            <tr>
              <td>${escapeHtml(name)}</td>
              <td>${sub.vcpu}</td>
              <td>${sub.ram_gb}</td>
              <td>${sub.disk_gb}</td>
              <td>${sub.iops.toLocaleString()}</td>
              <td>${sub.monthly_bandwidth_gb}</td>
              <td>${sub.gpu_vram_gb}</td>
            </tr>
          `
            )
            .join("")}
        </tbody>
      </table>
    `;
    bContainer.appendChild(box);
  }

  const po = data.platform_overhead;
  $("platform-overhead-line").textContent = `${tr("sub_platform")}: ${po.vcpu} vCPU | ${po.ram_gb} GB RAM | ${po.disk_gb} GB Disk`;

  const bestLabel = state.lang === "fa" ? "پیشنهاد برتر" : "Best Fit";
  $("tiers-grid").innerHTML = (data.recommended_tiers || [])
    .map(
      (tier, idx) => `
      <div class="tier-card ${idx === 0 ? "best-fit" : ""}">
        ${idx === 0 ? `<div class="best-badge">★ ${bestLabel}</div>` : ""}
        <div><strong>${escapeHtml(localizedName(tier))}</strong></div>
        <div class="tier-specs">
          <span class="spec-chip">${tier.vcpu} vCPU</span>
          <span class="spec-chip">${tier.ram_gb} GB RAM</span>
          <span class="spec-chip">${tier.disk_gb} GB</span>
          <span class="spec-chip">${tier.max_iops.toLocaleString()} IOPS</span>
          <span class="spec-chip">${tier.bandwidth_tb} TB BW</span>
          ${tier.gpu_count > 0 ? `<span class="spec-chip">${tier.gpu_count}x ${escapeHtml(tier.gpu_name)}</span>` : ""}
        </div>
        <div class="tier-nodes">${tier.node_count}x ${escapeHtml(state.lang === "fa" ? "نود" : (tier.node_count > 1 ? "nodes" : "node"))}</div>
      </div>
    `
    )
    .join("");
}

async function downloadReport(kind) {
  const projects = getActiveProjects();
  if (!projects.length) return;
  const res = await fetch(`/api/export/${kind}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      server_config: readServerConfig(),
      projects,
      lang: state.lang,
    }),
  });
  if (!res.ok) return;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = kind === "markdown" ? "server_sizing_report.md" : "server_sizing_report.json";
  a.click();
  URL.revokeObjectURL(url);
}

function aiEstimateToProject(est) {
  return {
    project_name: (est.workload_title || "AI Workload").slice(0, 60),
    scale_mode: "exact",
    daily_users: 0,
    concurrent_users: 0,
    rps_override: 0,
    frontend_package: "none",
    backend_framework: "none",
    include_database: false,
    high_io_enabled: est.recommended_iops > 5000,
    target_iops: est.recommended_iops,
    storage_tier: est.recommended_iops > 15000 ? "nvme_gen4" : "sata_ssd",
    gpu_enabled: false,
    custom_vcpu: est.recommended_vcpu,
    custom_ram_gb: est.recommended_ram_gb,
    custom_disk_gb: est.recommended_disk_gb,
    custom_iops: est.recommended_iops,
    custom_bandwidth_gb: est.recommended_bandwidth_gb,
    custom_gpu_vram_gb: est.gpu_required ? est.recommended_gpu_vram_gb : 0,
  };
}

function renderAiResult(est) {
  const box = $("ai-result-card");
  box.classList.remove("hidden");
  box.innerHTML = `
    <h3>${escapeHtml(est.workload_title)}</h3>
    <p>${escapeHtml(est.summary)}</p>
    <div class="metrics-grid">
      <div class="metric-card"><div class="metric-label">vCPU</div><div class="metric-value">${est.recommended_vcpu}</div></div>
      <div class="metric-card"><div class="metric-label">RAM</div><div class="metric-value">${est.recommended_ram_gb} GB</div></div>
      <div class="metric-card"><div class="metric-label">Disk</div><div class="metric-value">${est.recommended_disk_gb} GB</div></div>
      <div class="metric-card"><div class="metric-label">IOPS</div><div class="metric-value">${est.recommended_iops.toLocaleString()}</div></div>
      <div class="metric-card"><div class="metric-label">GPU VRAM</div><div class="metric-value">${est.gpu_required ? est.recommended_gpu_vram_gb : 0} GB</div></div>
    </div>
    ${est.retrieved_sources?.length ? `<p><strong>${escapeHtml(tr("ai_sources"))}:</strong> ${est.retrieved_sources.map((s) => `<span class="badge">${escapeHtml(s)}</span>`).join("")}</p>` : ""}
    ${est.assumptions?.length ? `<p><strong>${escapeHtml(tr("ai_assumptions"))}:</strong></p><ul>${est.assumptions.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
    ${est.caveats?.length ? est.caveats.map((c) => `<div class="warning-banner">⚠️ ${escapeHtml(c)}</div>`).join("") : ""}
    <button type="button" id="btn-apply-ai" class="btn btn-primary">${escapeHtml(state.multiProjectMode ? tr("ai_add_multi") : tr("ai_apply_single"))}</button>
  `;
  $("btn-apply-ai").addEventListener("click", () => {
    const spec = aiEstimateToProject(est);
    if (state.multiProjectMode) {
      state.serverProjects.push(spec);
      renderProjectList();
      scheduleCalculate();
      showToast(tr("ai_added_toast"));
    } else {
      loadProjectIntoForm(spec);
      showToast(tr("ai_loaded_toast"));
    }
    document.querySelector('[data-tab="calc"]').click();
  });
}

async function init() {
  const res = await fetch("/api/meta");
  state.meta = await res.json();

  $("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.lang = btn.dataset.lang;
      applyLanguage();
    });
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  $("headroom").addEventListener("input", () => {
    $("headroom-val").textContent = `${$("headroom").value}%`;
  });
  $("db-repl").addEventListener("input", () => {
    $("db-repl-val").textContent = `${Number($("db-repl").value).toFixed(1)}x`;
  });
  $("cache-hit").addEventListener("input", () => {
    $("cache-hit-val").textContent = `${Math.round(Number($("cache-hit").value) * 100)}%`;
  });
  $("storage-repl").addEventListener("input", () => {
    $("storage-repl-val").textContent = `${Number($("storage-repl").value).toFixed(1)}x`;
  });

  document.querySelectorAll('input[name="scale-mode"]').forEach((r) => {
    r.addEventListener("change", () => {
      syncScaleVisibility();
      scheduleCalculate();
    });
  });

  $("multi-project-toggle").addEventListener("change", (e) => {
    state.multiProjectMode = e.target.checked;
    $("multi-project-panel").classList.toggle("hidden", !state.multiProjectMode);
    if (state.lastAiEstimate) renderAiResult(state.lastAiEstimate);
    renderProjectList();
    scheduleCalculate();
  });

  $("btn-add-project").addEventListener("click", () => {
    state.serverProjects.push(readCurrentProject());
    renderProjectList();
    scheduleCalculate();
    showToast(tr("project_added_toast"));
  });

  $("btn-clear-projects").addEventListener("click", () => {
    state.serverProjects = [];
    renderProjectList();
    scheduleCalculate();
  });

  $("btn-apply-preset").addEventListener("click", () => {
    const id = $("preset-select").value;
    if (id === "__none__") return;
    const preset = state.meta.presets.find((p) => p.id === id);
    if (preset) loadProjectIntoForm(preset.config);
  });

  document.querySelectorAll(".sidebar input, .sidebar select, #tab-calc input, #tab-calc select").forEach((el) => {
    el.addEventListener("input", () => {
      syncStatusBadges();
      scheduleCalculate();
    });
    el.addEventListener("change", () => {
      syncStatusBadges();
      scheduleCalculate();
    });
  });

  $("btn-export-md").addEventListener("click", () => downloadReport("markdown"));
  $("btn-export-json").addEventListener("click", () => downloadReport("json"));

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      $("ai-query").value = chip.dataset.query;
    });
  });

  $("btn-ask-ai").addEventListener("click", async () => {
    const query = $("ai-query").value.trim();
    if (!query) return;
    const btn = $("btn-ask-ai");
    btn.disabled = true;
    const oldText = btn.textContent;
    btn.textContent = "...";
    try {
      const r = await fetch("/api/ai/estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          lang: state.lang,
          api_key: $("gemini-key").value.trim() || null,
        }),
      });
      if (r.ok) {
        state.lastAiEstimate = await r.json();
        renderAiResult(state.lastAiEstimate);
      }
    } finally {
      btn.disabled = false;
      btn.textContent = oldText;
    }
  });

  applyTheme("dark");
  applyLanguage();
  syncScaleVisibility();
}

init();
