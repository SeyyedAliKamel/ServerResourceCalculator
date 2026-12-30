const state = {
  lang: "en",
  theme: "dark",
  meta: null,
  dataset: null,
  latestRow: null,
  trainResult: null,
  livePrediction: null,
  aiAdvice: null,
};

const $ = (id) => document.getElementById(id);

function tr(key) {
  return state.meta?.i18n?.[state.lang]?.[key] || state.meta?.i18n?.en?.[key] || key;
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

function applyTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  $("theme-toggle").textContent = theme === "dark" ? "🌙" : "☀️";
  redrawAllCharts();
}

function applyLanguage() {
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "fa" ? "rtl" : "ltr";
  $("lang-en").classList.toggle("active", state.lang === "en");
  $("lang-fa").classList.toggle("active", state.lang === "fa");

  $("app-title").textContent = tr("app_title");
  $("app-subtitle").textContent = tr("app_subtitle");
  $("lbl-sidebar-config").textContent = tr("sidebar_config");
  $("lbl-dataset-source").textContent = tr("dataset_source");
  $("lbl-upload-csv").textContent = tr("upload_csv_label");

  const dsSelect = $("builtin-dataset");
  if (dsSelect && state.meta.builtin_datasets) {
    const prevDs = dsSelect.value || state.meta.builtin_datasets[0]?.id || "";
    dsSelect.innerHTML = state.meta.builtin_datasets
      .map((d) => `<option value="${escapeHtml(d.id)}">${escapeHtml(d[`name_${state.lang}`] || d.name_en)}</option>`)
      .join("");
    if ([...dsSelect.options].some((o) => o.value === prevDs)) dsSelect.value = prevDs;
  }
  $("lbl-target-metric").textContent = tr("target_metric");
  $("lbl-horizon").textContent = tr("forecast_horizon");
  $("lbl-train-ratio").textContent = tr("train_ratio");
  $("lbl-gemini-key").textContent = tr("gemini_key_label");
  $("gemini-status").textContent = state.meta.gemini_configured
    ? (state.lang === "fa" ? "✓ کلید در .env تنظیم شده است." : "✓ Configured in .env (override optional)")
    : tr("gemini_key_help");

  const prevTarget = $("target-metric").value || "cpu_usage_pct";
  $("target-metric").innerHTML = `
    <option value="cpu_usage_pct">${escapeHtml(tr("metric_cpu"))}</option>
    <option value="ram_usage_pct">${escapeHtml(tr("metric_ram"))}</option>
    <option value="disk_io_mbps">${escapeHtml(tr("metric_disk"))}</option>
    <option value="network_mbps">${escapeHtml(tr("metric_net"))}</option>
  `;
  $("target-metric").value = prevTarget;

  $("tab-btn-dataset").textContent = `📊 ${tr("tab_dataset")}`;
  $("tab-btn-train").textContent = `🤖 ${tr("tab_train")}`;
  $("tab-btn-predict").textContent = `🔮 ${tr("tab_predict")}`;

  $("lbl-dataset-overview").textContent = tr("dataset_overview");
  $("lbl-col-mapping").textContent = tr("col_mapping");
  $("lbl-trace-chart").textContent = tr("trace_preview_chart");
  $("lbl-training-summary").textContent = tr("training_summary");
  $("btn-run-train").textContent = `🚀 ${tr("run_training_btn")}`;
  $("btn-export-md").textContent = `📄 ${tr("download_md")}`;
  $("btn-export-json").textContent = `🧾 ${tr("download_json")}`;
  $("lbl-actual-vs-pred").textContent = tr("actual_vs_pred");
  $("lbl-feature-importance").textContent = tr("feature_importance");

  $("lbl-live-inputs").textContent = tr("live_inputs_header");
  $("btn-load-last").textContent = `📥 ${tr("load_last_row_btn")}`;
  $("lbl-live-cpu").textContent = tr("live_cpu");
  $("lbl-live-ram").textContent = tr("live_ram");
  $("lbl-live-disk").textContent = tr("live_disk");
  $("lbl-live-net").textContent = tr("live_net");
  $("lbl-live-req").textContent = tr("live_req");
  $("lbl-live-hour").textContent = tr("live_hour");
  $("lbl-live-cpu-delta").textContent = tr("live_cpu_delta");
  $("lbl-live-model").textContent = tr("live_model_select");
  $("btn-run-predict").textContent = `🔮 ${tr("run_predict_btn")}`;
  $("btn-explain-forecast").textContent = `✨ ${tr("ai_explain_forecast_btn")}`;
  $("lbl-forecast-output").textContent = tr("forecast_output");

  $("lbl-ai-header").textContent = tr("ai_advisor_header");
  $("lbl-ai-query").textContent = tr("ai_query_label");
  $("ai-query").placeholder = tr("ai_query_placeholder");
  $("btn-ask-ai").textContent = `✨ ${tr("ai_ask_btn")}`;

  if (state.dataset) renderDataset();
  if (state.trainResult) renderTrainResult();
  if (state.livePrediction) renderLivePrediction();
  if (state.aiAdvice) renderAiAdvice();
}

function drawLineChart(canvas, labels, seriesList, yMinOpt = null, yMaxOpt = null) {
  if (!canvas || !seriesList.length || !seriesList[0].data.length) return;
  const dpr = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 720;
  const height = Number(canvas.dataset.height || canvas.getAttribute("height")) || 210;
  canvas.style.height = `${height}px`;
  canvas.width = width * dpr;
  canvas.height = height * dpr;

  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  const isLight = state.theme === "light";
  const gridColor = isLight ? "rgba(15,23,42,0.09)" : "rgba(148,163,184,0.14)";
  const textColor = isLight ? "#475569" : "#94a3b8";

  const pad = { top: 14, right: 16, bottom: 26, left: 46 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);

  const allVals = seriesList.flatMap((s) => s.data);
  let yMin = yMinOpt !== null ? yMinOpt : Math.min(...allVals);
  let yMax = yMaxOpt !== null ? yMaxOpt : Math.max(...allVals);
  if (yMax === yMin) yMax = yMin + 1;
  const ySpan = yMax - yMin;

  // Grid & Y labels
  ctx.font = "11px Inter, Segoe UI, sans-serif";
  ctx.fillStyle = textColor;
  ctx.strokeStyle = gridColor;
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    const val = yMax - (ySpan * i) / 4;
    ctx.fillText(val.toFixed(val >= 100 ? 0 : 1), 6, y + 4);
  }

  // X boundary labels
  if (labels && labels.length > 1) {
    ctx.fillText(String(labels[0]).slice(-5), pad.left, height - 6);
    const midLabel = String(labels[Math.floor(labels.length / 2)]).slice(-5);
    ctx.fillText(midLabel, pad.left + plotW / 2 - 14, height - 6);
    const endLabel = String(labels[labels.length - 1]).slice(-5);
    ctx.fillText(endLabel, width - pad.right - 36, height - 6);
  }

  // Lines
  for (const s of seriesList) {
    ctx.save();
    ctx.strokeStyle = s.color;
    ctx.lineWidth = s.width || 2;
    if (s.dash) ctx.setLineDash(s.dash);
    ctx.beginPath();
    const n = s.data.length;
    for (let i = 0; i < n; i++) {
      const x = pad.left + (n === 1 ? 0 : (i / (n - 1)) * plotW);
      const y = pad.top + ((yMax - s.data[i]) / ySpan) * plotH;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  }
}

function redrawAllCharts() {
  if (state.dataset) {
    drawLineChart(
      $("canvas-preview"),
      state.dataset.preview_timestamps,
      [
        { data: state.dataset.preview_series.cpu_usage_pct, color: "#06b6d4", width: 2 },
        { data: state.dataset.preview_series.ram_usage_pct, color: "#8b5cf6", width: 2 },
      ],
      0,
      100
    );
  }
  if (state.trainResult) {
    const trRes = state.trainResult;
    const bestPred = trRes.predicted_series_by_model[trRes.best_model_id] || [];
    const ridgePred = trRes.predicted_series_by_model.ridge || [];
    drawLineChart($("canvas-compare"), trRes.test_timestamps, [
      { data: trRes.actual_series, color: "#10b981", width: 2.3 },
      { data: bestPred, color: "#6366f1", width: 2, dash: [5, 3] },
      { data: ridgePred, color: "#f59e0b", width: 1.4, dash: [2, 3] },
    ]);
  }
}

function renderDataset() {
  const ds = state.dataset;
  $("dataset-filename").textContent = `${ds.dataset_name} — ${ds.row_count.toLocaleString()} rows`;
  const st = ds.stats;
  $("dataset-metrics").innerHTML = `
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("rows_count"))}</div><div class="metric-value">${ds.row_count.toLocaleString()}</div><div class="metric-sub">${ds.raw_columns.length} cols</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("mean_cpu"))}</div><div class="metric-value">${st.cpu_usage_pct.mean}%</div><div class="metric-sub">peak ${st.cpu_usage_pct.max}%</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("mean_ram"))}</div><div class="metric-value">${st.ram_usage_pct.mean}%</div><div class="metric-sub">peak ${st.ram_usage_pct.max}%</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("mean_disk"))}</div><div class="metric-value">${st.disk_io_mbps.mean}</div><div class="metric-sub">peak ${st.disk_io_mbps.max} MB/s</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("mean_net"))}</div><div class="metric-value">${st.network_mbps.mean}</div><div class="metric-sub">peak ${st.network_mbps.max} Mbps</div></div>
  `;

  $("mapping-badges").innerHTML = Object.entries(ds.detected_mapping)
    .map(([k, v]) => `<span class="badge">${escapeHtml(k)} → ${escapeHtml(v || "inferred")}</span>`)
    .join("");

  requestAnimationFrame(redrawAllCharts);
}

function renderTrainResult() {
  const res = state.trainResult;
  $("train-split-info").textContent =
    `${res.dataset_name} | ${res.target_metric} | Train: ${res.train_rows} | Test: ${res.test_rows} | Horizon: +${res.forecast_horizon}`;

  const bestObj = res.models.find((m) => m.is_best);
  $("leg-best-model").textContent = bestObj ? (state.lang === "fa" ? bestObj.name_fa : bestObj.name_en) : res.best_model_id;

  $("train-table-wrap").innerHTML = `
    <table>
      <thead>
        <tr>
          <th>${escapeHtml(tr("col_model"))}</th>
          <th>${escapeHtml(tr("col_mae"))}</th>
          <th>${escapeHtml(tr("col_rmse"))}</th>
          <th>${escapeHtml(tr("col_r2"))}</th>
          <th>${escapeHtml(tr("col_mape"))}</th>
          <th>${escapeHtml(tr("col_time"))}</th>
        </tr>
      </thead>
      <tbody>
        ${res.models
          .map((m) => {
            const name = state.lang === "fa" ? m.name_fa : m.name_en;
            const badge = m.is_best ? ` <span class="best-pill">★ ${escapeHtml(tr("best_model_badge"))}</span>` : "";
            return `
              <tr class="${m.is_best ? "best-row" : ""}">
                <td><strong>${escapeHtml(name)}</strong>${badge}</td>
                <td>${m.mae}</td>
                <td>${m.rmse}</td>
                <td>${m.r2}</td>
                <td>${m.mape}%</td>
                <td>${m.train_time_ms}</td>
              </tr>
            `;
          })
          .join("")}
      </tbody>
    </table>
  `;

  const maxImp = Math.max(...res.feature_importances.map((f) => f.importance), 0.01);
  $("importance-bars").innerHTML = res.feature_importances
    .map(
      (f) => `
      <div class="imp-row">
        <code>${escapeHtml(f.feature)}</code>
        <div class="imp-track"><div class="imp-fill" style="width:${(f.importance / maxImp) * 100}%"></div></div>
        <span>${(f.importance * 100).toFixed(1)}%</span>
      </div>
    `
    )
    .join("");

  requestAnimationFrame(redrawAllCharts);
}

function renderLivePrediction() {
  const p = state.livePrediction;
  $("forecast-results").classList.remove("hidden");
  $("forecast-metrics").innerHTML = `
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("metric_cpu"))}</div><div class="metric-value">${p.predicted_cpu_pct}%</div><div class="metric-sub">+${p.forecast_horizon} step(s)</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("metric_ram"))}</div><div class="metric-value">${p.predicted_ram_pct}%</div><div class="metric-sub">${escapeHtml(p.model_used)}</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("metric_disk"))}</div><div class="metric-value">${p.predicted_disk_io_mbps}</div><div class="metric-sub">MB/s</div></div>
    <div class="metric-card"><div class="metric-label">${escapeHtml(tr("metric_net"))}</div><div class="metric-value">${p.predicted_network_mbps}</div><div class="metric-sub">Mbps</div></div>
  `;

  const statusMap = {
    overload: tr("status_overload"),
    healthy: tr("status_healthy"),
    underutilized: tr("status_underutilized"),
  };
  const banner = $("scaling-banner");
  banner.className = `scaling-banner ${p.scaling_status}`;
  const recText = state.lang === "fa" ? p.recommendation_fa : p.recommendation_en;
  banner.innerHTML = `<strong>${escapeHtml(statusMap[p.scaling_status])}:</strong> ${escapeHtml(recText)}`;
}

function renderAiAdvice() {
  const a = state.aiAdvice;
  const box = $("ai-result-card");
  box.classList.remove("hidden");
  box.innerHTML = `
    <h3>${escapeHtml(a.title)}</h3>
    <p>${escapeHtml(a.summary)}</p>
    <p><span class="best-pill">${escapeHtml(a.scaling_action)}</span></p>
    ${a.key_drivers?.length ? `<p><strong>${escapeHtml(tr("ai_drivers"))}:</strong></p><ul>${a.key_drivers.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
    ${a.recommendations?.length ? `<p><strong>${escapeHtml(tr("ai_recommendations"))}:</strong></p><ul>${a.recommendations.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
    ${a.retrieved_sources?.length ? `<p><strong>${escapeHtml(tr("ai_sources"))}:</strong> ${a.retrieved_sources.map((s) => `<span class="badge">${escapeHtml(s)}</span>`).join("")}</p>` : ""}
  `;
}

function fillLatestRow(row) {
  if (!row) return;
  $("live-cpu").value = row.cpu_usage_pct;
  $("live-ram").value = row.ram_usage_pct;
  $("live-disk").value = row.disk_io_mbps;
  $("live-net").value = row.network_mbps;
  $("live-req").value = row.active_requests;
  $("live-cpu-delta").value = row.cpu_trend_delta;
}

async function runTraining(silent = false) {
  const btn = $("btn-run-train");
  btn.disabled = true;
  try {
    const res = await fetch("/api/train", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_metric: $("target-metric").value,
        forecast_horizon: Number($("forecast-horizon").value),
        train_ratio: Number($("train-ratio").value) / 100.0,
        lags: [1, 2, 3, 6],
      }),
    });
    if (res.ok) {
      state.trainResult = await res.json();
      $("live-model").value = state.trainResult.best_model_id;
      renderTrainResult();
      if (!silent) showToast(tr("train_done_toast"));
    }
  } finally {
    btn.disabled = false;
  }
}

async function runPredict() {
  const btn = $("btn-run-predict");
  btn.disabled = true;
  try {
    const res = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        cpu_usage_pct: Number($("live-cpu").value) || 0,
        ram_usage_pct: Number($("live-ram").value) || 0,
        disk_io_mbps: Number($("live-disk").value) || 0,
        network_mbps: Number($("live-net").value) || 0,
        active_requests: Number($("live-req").value) || 0,
        hour_of_day: Number($("live-hour").value) || 0,
        cpu_trend_delta: Number($("live-cpu-delta").value) || 0,
        ram_trend_delta: 0.5,
        forecast_horizon: Number($("forecast-horizon").value),
        model_id: $("live-model").value,
      }),
    });
    if (res.ok) {
      state.livePrediction = await res.json();
      renderLivePrediction();
    }
  } finally {
    btn.disabled = false;
  }
}

async function askAi(customPrompt = null) {
  const query = (customPrompt ?? $("ai-query").value).trim();
  if (!query) return;
  const btn = $("btn-ask-ai");
  btn.disabled = true;
  try {
    const res = await fetch("/api/ai/advise", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        lang: state.lang,
        api_key: $("gemini-key").value.trim() || null,
      }),
    });
    if (res.ok) {
      state.aiAdvice = await res.json();
      renderAiAdvice();
    }
  } finally {
    btn.disabled = false;
  }
}

async function init() {
  const res = await fetch("/api/meta");
  state.meta = await res.json();
  state.dataset = state.meta.dataset;
  state.latestRow = state.meta.latest_row;

  $("theme-toggle").addEventListener("click", () => applyTheme(state.theme === "dark" ? "light" : "dark"));
  document.querySelectorAll(".lang-btn").forEach((b) =>
    b.addEventListener("click", () => {
      state.lang = b.dataset.lang;
      applyLanguage();
    })
  );

  document.querySelectorAll(".tab-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
      requestAnimationFrame(redrawAllCharts);
    })
  );

  $("forecast-horizon").addEventListener("input", () => {
    $("horizon-val").textContent = $("forecast-horizon").value;
  });
  $("train-ratio").addEventListener("input", () => {
    $("train-ratio-val").textContent = `${$("train-ratio").value}%`;
  });

  $("builtin-dataset").addEventListener("change", async (e) => {
    const dsId = e.target.value;
    const r = await fetch(`/api/dataset/select/${encodeURIComponent(dsId)}`, { method: "POST" });
    if (r.ok) {
      const payload = await r.json();
      state.dataset = payload.dataset;
      state.latestRow = payload.latest_row;
      fillLatestRow(state.latestRow);
      renderDataset();
      await runTraining(true);
      showToast(tr("dataset_loaded_toast"));
    }
  });

  $("csv-upload").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    const r = await fetch("/api/dataset/upload", { method: "POST", body: formData });
    if (r.ok) {
      const payload = await r.json();
      state.dataset = payload.dataset;
      state.latestRow = payload.latest_row;
      fillLatestRow(state.latestRow);
      renderDataset();
      await runTraining(true);
      showToast(tr("dataset_loaded_toast"));
    } else {
      const err = await r.json();
      showToast(err.detail || "Upload failed");
    }
  });

  $("btn-run-train").addEventListener("click", () => runTraining(false));
  $("btn-load-last").addEventListener("click", () => fillLatestRow(state.latestRow));
  $("btn-run-predict").addEventListener("click", runPredict);

  $("btn-explain-forecast").addEventListener("click", async () => {
    if (!state.livePrediction) await runPredict();
    const prompt =
      state.lang === "fa"
        ? "نتایج پیش‌بینی فعلی و مدل‌های آموزش‌داده‌شده را تحلیل کن و بگو چه اقدام مقیاس‌دهی ابری پیشنهاد می‌شود."
        : "Analyze the current live forecast and trained model metrics, and explain what cloud scaling action should be taken.";
    await askAi(prompt);
  });

  document.querySelectorAll(".chip").forEach((c) =>
    c.addEventListener("click", () => {
      $("ai-query").value = c.dataset.query;
    })
  );
  $("btn-ask-ai").addEventListener("click", () => askAi());

  $("btn-export-md").addEventListener("click", () => {
    window.location.href = `/api/export/markdown?lang=${state.lang}`;
  });
  $("btn-export-json").addEventListener("click", () => {
    window.location.href = "/api/export/json";
  });

  window.addEventListener("resize", redrawAllCharts);

  applyTheme("dark");
  applyLanguage();
  fillLatestRow(state.latestRow);
  await runTraining(true);
  await runPredict();
}

init();
