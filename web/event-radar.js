(async function () {
  const radarHost = document.querySelector("[data-event-radar]");
  const weeklyHost = document.querySelector("[data-weekly-intelligence]");
  const calibrationHost = document.querySelector("[data-forecast-calibration]");
  if (!radarHost && !weeklyHost && !calibrationHost) return;

  const escape = value => String(value ?? "").replace(/[&<>\"']/g, character => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "\"": "&quot;",
    "'": "&#39;",
  }[character]));

  const date = value => {
    if (!value) return "—";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? escape(value)
      : parsed.toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" });
  };

  const dateOnly = iso => {
    if (!iso) return "—";
    const parts = String(iso).split("-");
    return parts.length === 3 ? parts.reverse().join("/") : String(iso);
  };

  // Os itens do radar vêm de manchete de terceiro e de documento da CVM: o
  // texto é escapado, mas escapar não desarma um esquema de URL. Um link
  // "javascript:..." sobrevive ao escape e vira execução ao clique. A CSP
  // bloqueia isso hoje; esta é a segunda tranca, e ela não depende de header.
  const link = value => {
    try {
      const url = new URL(String(value ?? ""), location.origin);
      return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
    } catch (_) { return ""; }
  };

  // Valores que entram em atributo (state, status) são gerados pelo coletor e
  // não pelo terceiro, mas atributo sem escape é uma classe de bug, não um
  // caso: se algum dia um desses campos passar a vir de fora, o escape já está
  // aqui em vez de precisar ser lembrado.
  const attr = value => escape(String(value ?? "").replace(/[^a-z0-9_-]/gi, ""));

  const fmtNumber = (value, digits = 0) => {
    const num = Number(value);
    if (!Number.isFinite(num)) return "—";
    return num.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  };

  const fmtPct = (value, digits = 2, signed = false) => {
    const num = Number(value);
    if (!Number.isFinite(num)) return "—";
    const pctVal = num * 100;
    const prefix = signed && pctVal > 0 ? "+" : "";
    return `${prefix}${pctVal.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`;
  };

  const fmtPpFromBps = (bps, digits = 2) => {
    const num = Number(bps);
    if (!Number.isFinite(num)) return "—";
    const pp = num / 100;
    const prefix = pp > 0 ? "+" : "";
    return `${prefix}${pp.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })} pp`;
  };

  const stateLabel = {
    normal: "Normal",
    atencao: "Atenção",
    alerta: "Alerta",
    critico: "Crítico",
    sem_coleta: "Sem coleta",
  };

  const priorityLabel = {
    critica_carteira: "Crítica na carteira",
    alta_carteira: "Alta prioridade",
    monitorar: "Monitorar",
    informativo: "Informativo",
  };

  const directionLabel = {
    negativo: "Negativo",
    positivo: "Positivo",
    misto: "Misto",
    incerto: "Incerto",
  };

  const macroLabel = {
    juros_selic: "Juros / Selic",
    inflacao: "Inflação",
    cambio: "Câmbio",
    fiscal: "Fiscal",
    mercado_b3: "Mercado / B3",
    nenhum: "Sem canal macro",
  };

  const profileLabel = {
    arrojado: "Arrojado",
    equilibrado: "Equilibrado",
    conservador: "Conservador",
    ultraconservador: "Ultraconservador",
  };

  const bandLabel = {
    dentro_da_faixa: "Dentro da faixa",
    abaixo_p10: "Abaixo de p10",
    acima_p90: "Acima de p90",
  };

  const bandClass = {
    dentro_da_faixa: "inside",
    abaixo_p10: "below",
    acima_p90: "above",
  };

  const renderRankingCard = (item, index, eventMap) => {
    const matched = eventMap.get(item.id);
    const affectedProfiles = matched?.portfolio_impact?.affected_profiles || [];
    const tickersText = item.impacted_tickers?.length ? item.impacted_tickers.join(" · ") : "macro / mercado geral";
    const priorityText = priorityLabel[item.priority_band] || String(item.priority_band || "monitorar");
    const stateText = stateLabel[item.state] || String(item.state || "normal");
    const directionText = directionLabel[item.impact_direction] || String(item.impact_direction || "incerto");
    const macroText = macroLabel[item.macro_channel] || String(item.macro_channel || "nenhum");
    const maxWeight = Number(item.max_profile_weight);
    const maxWeightText = Number.isFinite(maxWeight) && maxWeight > 0
      ? `Peso máx. na carteira: ${fmtPct(maxWeight, 2, false)}`
      : "Sem peso direto na carteira atual";
    const href = matched ? link(matched.url) : "";
    const fonteLink = href
      ? `<a class="radar-rank-link" href="${escape(href)}" target="_blank" rel="noopener noreferrer">Abrir fonte</a>`
      : "";

    const macroFallback = item.macro_channel && item.macro_channel !== "nenhum"
      ? `Canal macro: ${macroText}`
      : "Exposição indireta / monitoramento";
    const profileChips = affectedProfiles.length
      ? affectedProfiles.map(entry => {
        const profName = profileLabel[entry.profile] || String(entry.profile || "");
        const weightStr = fmtPct(entry.direct_weight, 2, false);
        return `<span class="radar-profile-chip">${escape(profName)} · ${escape(weightStr)}</span>`;
      }).join("")
      : `<span class="radar-rank-note">${escape(macroFallback)}</span>`;

    return `<article class="radar-rank-item ${attr(item.state)}">
      <div class="radar-rank-top">
        <div class="radar-rank-badges">
          <span class="radar-rank-pos">#${Number(index + 1)}</span>
          <span class="radar-priority-pill ${attr(item.priority_band)}">${escape(priorityText)}</span>
          <span class="radar-score-pill">Escore ${escape(fmtNumber(item.impact_score, 2))}</span>
        </div>
        <time>${date(item.published_at)}</time>
      </div>
      <h4>${escape(item.title)}</h4>
      <div class="radar-rank-meta">
        <span>${escape(stateText)} · mat. ${Number(item.materiality) || 0}/100</span>
        <span>Impacto: ${escape(directionText)}</span>
        <span>${escape(item.source)}</span>
        <span>${escape(tickersText)}</span>
        <span>${escape(maxWeightText)}</span>
      </div>
      <div class="radar-rank-profiles">${profileChips}</div>
      ${fonteLink}
    </article>`;
  };

  const renderRadar = async () => {
    if (!radarHost) return;
    try {
      const response = await fetch("./event_radar.json", { cache: "no-store" });
      if (!response.ok) throw new Error("indisponível");
      const data = await response.json();
      const run = data.consolidations[0];
      const sourcesOk = run.source_status.filter(item => item.status === "ok").length;
      const sourcesFailed = run.source_status.length - sourcesOk;
      const items = (data.latest_items || []).slice(0, 8);
      const latestUsesGemini = items.some(item => item.classification?.classifier?.startsWith("gemini:"));

      const eventMap = new Map();
      (data.events || []).forEach(item => { if (item?.id) eventMap.set(item.id, item); });
      (data.latest_items || []).forEach(item => { if (item?.id && !eventMap.has(item.id)) eventMap.set(item.id, item); });

      const cards = items.length ? items.map(item => {
        const analysis = item.classification;
        const tickers = analysis.impacted_tickers?.length ? analysis.impacted_tickers.join(" · ") : "mercado geral";
        const confidencePct = fmtNumber(Number(analysis.confidence) * 100, 0);
        const href = link(item.url);
        const fonte = href
          ? `<a href="${escape(href)}" target="_blank" rel="noopener noreferrer">Abrir fonte</a>`
          : `<span class="radar-event-sem-link">Sem link utilizável na fonte</span>`;
        return `<article class="radar-event ${attr(item.state)}"><div class="radar-event-top"><span>${stateLabel[item.state] || attr(item.state)} · ${Number(analysis.materiality) || 0}/100</span><time>${date(item.published_at)}</time></div><h4>${escape(item.title)}</h4><p>${escape(analysis.summary)}</p><div class="radar-event-meta"><span>${escape(item.source)}</span><span>${escape(tickers)}</span><span>confiança ${escape(confidencePct)}%</span></div>${fonte}</article>`;
      }).join("") : `<p class="radar-empty">Nenhum item novo na consolidação mais recente.</p>`;

      const sourceRows = run.source_status.map(item => `<li><span>${escape(item.source)}</span><b class="${attr(item.status)}">${item.status === "ok" ? `${Number(item.items) || 0} item(ns)` : "indisponível"}</b></li>`).join("");

      const ranking = Array.isArray(data.portfolio_impact_ranking) ? data.portfolio_impact_ranking : [];
      const topRanked = ranking.slice(0, 5).map((item, idx) => renderRankingCard(item, idx, eventMap)).join("");
      const extraRanked = ranking.slice(5).map((item, idx) => renderRankingCard(item, idx + 5, eventMap)).join("");
      const rankingBlock = ranking.length
        ? `<section class="radar-ranking" aria-label="Ranking de impacto na carteira">
            <div class="radar-ranking-head">
              <div>
                <span class="weekly-intel-kicker">IMPACTO PONDERADO NA CARTEIRA</span>
                <h3>Eventos ordenados por peso e perfis atingidos</h3>
              </div>
              <p class="radar-ranking-note">Top ${Number(ranking.length)} eventos classificados por materialidade, canal macro e peso nos perfis.</p>
            </div>
            <div class="radar-ranking-list">${topRanked}</div>
            ${extraRanked ? `<details class="radar-ranking-more"><summary>Ver todos os ${Number(ranking.length)} eventos ranqueados</summary><div class="radar-ranking-list">${extraRanked}</div></details>` : ""}
          </section>`
        : "";

      radarHost.innerHTML = `<div class="radar-summary"><div><span>ESTADO DA CONSOLIDAÇÃO</span><strong class="radar-state ${attr(run.state)}">${stateLabel[run.state] || attr(run.state)}</strong><small>${Number(run.new_items) || 0} novo(s) nesta execução · ${items.length} recente(s) exibido(s)</small></div><div><span>ÚLTIMA EXECUÇÃO</span><strong>${date(run.run_at)}</strong><small>próximas: 00h10 e 12h10</small></div><div><span>CLASSIFICAÇÃO</span><strong>${latestUsesGemini ? "Gemini + validação" : "Regras de contingência"}</strong><small>${sourcesOk} fontes disponíveis · ${sourcesFailed} indisponível(is)</small></div></div><div class="radar-grid"><div class="radar-events">${cards}</div><aside class="radar-sources"><h4>Fontes consultadas</h4><ul>${sourceRows}</ul><p>O radar prioriza revisão humana. Não altera pesos nem transmite ordens.</p><code>${escape(String(data.record_sha256 ?? "").slice(0, 16))}…</code></aside></div>${rankingBlock}`;
    } catch (_) {
      radarHost.innerHTML = `<p class="live-error">O radar de eventos não pôde ser carregado agora.</p>`;
    }
  };

  const renderWeekly = async () => {
    if (!weeklyHost) return;
    try {
      const response = await fetch("./weekly_intelligence_latest.json", { cache: "no-store" });
      if (!response.ok) throw new Error("indisponível");
      const data = await response.json();
      const run = data.latest_run || {};
      const highlights = Array.isArray(data.top_impact_events) ? data.top_impact_events : [];
      const fvaSummary = data.forecast_vs_actual?.coverage_summary || {};
      const fvaAsOf = dateOnly(data.forecast_vs_actual?.as_of);

      const renderHighlight = (item, idx) => {
        const priorityText = priorityLabel[item.priority_band] || String(item.priority_band || "monitorar");
        const stateText = stateLabel[item.state] || String(item.state || "normal");
        const directionText = directionLabel[item.impact_direction] || String(item.impact_direction || "incerto");
        const tickers = item.impacted_tickers?.length ? item.impacted_tickers.join(" · ") : (macroLabel[item.macro_channel] || "macro / geral");
        return `<article class="weekly-highlight">
          <div class="weekly-highlight-top">
            <div class="radar-rank-badges">
              <span class="radar-rank-pos">#${Number(idx + 1)}</span>
              <span class="radar-priority-pill ${attr(item.priority_band)}">${escape(priorityText)}</span>
              <span class="radar-score-pill">Escore ${escape(fmtNumber(item.impact_score, 2))}</span>
            </div>
            <time>${date(item.published_at)}</time>
          </div>
          <h4>${escape(item.title)}</h4>
          <div class="weekly-highlight-meta">
            <span>${escape(stateText)} · mat. ${Number(item.materiality) || 0}/100</span>
            <span>Impacto: ${escape(directionText)}</span>
            <span>${escape(item.source)}</span>
            <span>${escape(tickers)}</span>
          </div>
        </article>`;
      };

      const visibleHighlights = highlights.slice(0, 3).map(renderHighlight).join("");
      const extraHighlights = highlights.slice(3).map((item, idx) => renderHighlight(item, idx + 3)).join("");
      const stateText = stateLabel[data.radar_state] || String(data.radar_state || "—");
      const shaShort = String(data.record_sha256 ?? "").slice(0, 16);

      weeklyHost.innerHTML = `<section class="weekly-intel" aria-label="Resumo semanal de inteligência">
        <div class="weekly-intel-head">
          <div>
            <span class="weekly-intel-kicker">RELATÓRIO SEMANAL DE INTELIGÊNCIA</span>
            <h3>Semana ${escape(data.week)} · Radar em estado ${escape(stateText)}</h3>
          </div>
          <span class="weekly-intel-meta">Gerado em ${date(data.generated_at)}</span>
        </div>
        <div class="weekly-metrics">
          <div class="weekly-metric">
            <span>DEDUPLICAÇÃO NA COLETA</span>
            <strong>${Number(run.new_items) || 0} novo(s) · ${Number(run.duplicates_merged) || 0} mesclado(s)</strong>
            <small>Última execução: ${date(run.run_at)} · Coleta ${escape(run.collection)} (${escape(run.sources_ok)} fontes)</small>
          </div>
          <div class="weekly-metric">
            <span>DESTAQUES DA SEMANA</span>
            <strong>${Number(highlights.length)} evento(s) priorizado(s)</strong>
            <small>Ordenados por impacto na carteira, materialidade e canal macro.</small>
          </div>
          <div class="weekly-metric">
            <span>COBERTURA 2026</span>
            <strong>${Number(fvaSummary.main_profiles_within_band) || 0}/${Number(fvaSummary.main_profiles_evaluated) || 0} principais na faixa</strong>
            <small>${Number(fvaSummary.all_profiles_within_band) || 0}/${Number(fvaSummary.evaluated_profiles) || 0} considerando todos os perfis (até ${escape(fvaAsOf)}).</small>
          </div>
        </div>
        <p class="weekly-highlights-title">Destaques semanais de maior impacto</p>
        <div class="weekly-highlights">${visibleHighlights || `<p class="radar-empty">Sem destaques semanais registrados.</p>`}</div>
        ${extraHighlights ? `<details class="radar-ranking-more"><summary>Ver todos os ${Number(highlights.length)} destaques semanais</summary><div class="weekly-highlights">${extraHighlights}</div></details>` : ""}
        <div class="weekly-intel-foot">
          <span>${escape(data.policy)}</span>
          <code>${escape(shaShort)}…</code>
        </div>
      </section>`;
    } catch (_) {
      weeklyHost.innerHTML = `<p class="live-error">O resumo semanal de inteligência não pôde ser carregado agora.</p>`;
    }
  };

  const renderCalibration = async () => {
    if (!calibrationHost) return;
    try {
      const response = await fetch("./forecast_vs_actual.json", { cache: "no-store" });
      if (!response.ok) throw new Error("indisponível");
      const data = await response.json();
      const cov = data.coverage_summary || {};
      const profilesMap = data.latest_by_profile || {};
      const orderedKeys = ["arrojado", "equilibrado", "conservador", "ultraconservador"];
      const keys = orderedKeys.filter(key => profilesMap[key]).concat(
        Object.keys(profilesMap).filter(key => !orderedKeys.includes(key))
      );

      const rows = keys.map(key => {
        const item = profilesMap[key];
        const name = profileLabel[key] || String(key);
        const lateTag = item.in_late_band_group ? `<span class="fc-calib-late">banda tardia</span>` : "";
        const actualStr = fmtPct(item.actual_return, 2, true);
        const p10Str = fmtPct(item.predicted_p10, 2, true);
        const p50Str = fmtPct(item.predicted_p50, 2, true);
        const p90Str = fmtPct(item.predicted_p90, 2, true);
        const devStr = fmtPpFromBps(item.error_vs_p50_bps, 2);
        const cdiStr = fmtPpFromBps(item.excess_vs_cdi_bps, 2);
        const devClass = Number(item.error_vs_p50_bps) < 0 ? "fc-calib-neg" : "fc-calib-pos";
        const actClass = Number(item.actual_return) < 0 ? "fc-calib-neg" : "fc-calib-pos";
        const posKey = String(item.band_position || "");
        const posLabel = bandLabel[posKey] || posKey;
        const posClass = bandClass[posKey] || "below";
        return `<tr>
          <td><span class="fc-calib-profile">${escape(name)}</span>${lateTag}</td>
          <td class="num">${Number(item.sessions) || 0}</td>
          <td class="num ${actClass}">${escape(actualStr)}</td>
          <td class="num">${escape(p10Str)}</td>
          <td class="num">${escape(p50Str)}</td>
          <td class="num">${escape(p90Str)}</td>
          <td class="num ${devClass}">${escape(devStr)}</td>
          <td class="num">${escape(cdiStr)}</td>
          <td><span class="fc-band-badge ${attr(posClass)}">${escape(posLabel)}</span></td>
        </tr>`;
      }).join("");

      const lateList = Array.isArray(cov.late_band_profiles) && cov.late_band_profiles.length
        ? cov.late_band_profiles.map(name => profileLabel[name] || String(name)).join(", ")
        : "nenhum";
      const shaShort = String(data.record_sha256 ?? "").slice(0, 16);

      calibrationHost.innerHTML = `<article class="fc-calib-card">
        <div class="fc-calib-head">
          <div>
            <span class="fc-calib-kicker">CALIBRAÇÃO 2026 · PREVISTO VS REALIZADO</span>
            <h3>Desvio e enquadramento por perfil até ${escape(dateOnly(data.as_of))}</h3>
          </div>
          <div class="fc-calib-summary">
            <span class="fc-calib-chip">Ex-ante: ${Number(cov.main_profiles_within_band) || 0}/${Number(cov.main_profiles_evaluated) || 0} na faixa</span>
            <span class="fc-calib-chip">Todos: ${Number(cov.all_profiles_within_band) || 0}/${Number(cov.evaluated_profiles) || 0} na faixa</span>
          </div>
        </div>
        <div class="fc-calib-scroll">
          <table class="fc-calib-table">
            <thead>
              <tr>
                <th scope="col">Perfil</th>
                <th scope="col" class="num">Pregões</th>
                <th scope="col" class="num">Realizado YTD</th>
                <th scope="col" class="num">p10</th>
                <th scope="col" class="num">p50</th>
                <th scope="col" class="num">p90</th>
                <th scope="col" class="num">Desvio vs p50</th>
                <th scope="col" class="num">Excesso vs CDI</th>
                <th scope="col">Status na faixa</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
        <div class="fc-calib-foot">
          <span>${escape(data.methodology_note)} Banda tardia separada: ${escape(lateList)}.</span>
          <code>${escape(shaShort)}…</code>
        </div>
      </article>`;
    } catch (_) {
      calibrationHost.innerHTML = `<p class="live-error">A calibração de 2026 não pôde ser carregada agora.</p>`;
    }
  };

  await Promise.all([renderWeekly(), renderRadar(), renderCalibration()]);
}());
