const searchForm = document.querySelector("#search-form");
const topicInput = document.querySelector("#topic");
const sendButton = document.querySelector("#send-button");
const researchButton = document.querySelector("#research-button");
const analyzeButton = document.querySelector("#analyze-button");
const pdfButton = document.querySelector("#pdf-button");
const docxButton = document.querySelector("#docx-button");
const csvButton = document.querySelector("#csv-button");
const welcome = document.querySelector("#welcome");
const conversationElement = document.querySelector("#conversation");
const workspace = document.querySelector("#workspace");
const analysisSection = document.querySelector("#analysis");
const paperList = document.querySelector("#paper-list");
const statusMessage = document.querySelector("#status");
const globalStatus = document.querySelector("#global-status");
const pagination = document.querySelector("#pagination");
const previousPageButton = document.querySelector("#previous-page");
const nextPageButton = document.querySelector("#next-page");
const pageIndicator = document.querySelector("#page-indicator");
const workflowPill = document.querySelector("#workflow-pill");

const problemTopicInput = document.querySelector("#problem-topic-input");
const runProblemBtn = document.querySelector("#run-problem-btn");
const goDiscoverBtn = document.querySelector("#go-discover-btn");
const collectMultiBtn = document.querySelector("#collect-multi-btn");
const filterYearMin = document.querySelector("#filter-year-min");
const filterYearMax = document.querySelector("#filter-year-max");
const filterAuthor = document.querySelector("#filter-author");
const filterKeyword = document.querySelector("#filter-keyword");
const filterReliable = document.querySelector("#filter-reliable");
const selectTopBtn = document.querySelector("#select-top-btn");
const clearSelectBtn = document.querySelector("#clear-select-btn");
const cleaningBanner = document.querySelector("#cleaning-summary-banner");

const pdfUploadInput = document.querySelector("#pdf-upload-input");
const pdfUploadBtn = document.querySelector("#pdf-upload-btn");
const uploadedPdfsList = document.querySelector("#uploaded-pdfs-list");
const refreshAnalyticsBtn = document.querySelector("#refresh-analytics-btn");

const PAGE_SIZE = 20;
const MAX_SELECTED = 50;
const MAX_CHAT_MESSAGES = 12;

let papers = [];
let uploadedPdfs = [];
let lastCleaningSummary = null;
let filteredIndices = [];
let selectedPaperIndices = new Set();
let currentAnalysis = null;
let currentProblem = null;
let currentAnalytics = null;
let currentQuery = "";
let currentPage = 1;
let resultSource = "";
let chatMessages = [];
let chartInstances = {};

function appendText(parent, tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

async function readJson(response) {
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "The request could not be completed.");
  return payload;
}

function showStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("error", isError);
  statusMessage.classList.remove("hidden");
  globalStatus.textContent = message;
  globalStatus.classList.toggle("error", isError);
  globalStatus.classList.remove("hidden");
}

function hideStatus() {
  statusMessage.classList.add("hidden");
  globalStatus.classList.add("hidden");
}

function switchView(viewName) {
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("hidden", sec.id !== `view-${viewName}`);
  });
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  if (viewName === "analytics" && papers.length && !currentAnalytics) {
    refreshAnalytics();
  }
}

function updatePipelineProgress(activeStep) {
  const order = ["topic", "collect", "clean", "analyze", "compare", "interpret", "gaps", "report"];
  const activeIdx = order.indexOf(activeStep);
  document.querySelectorAll(".pipeline-step").forEach((el) => {
    const idx = order.indexOf(el.dataset.step);
    el.classList.toggle("done", idx >= 0 && idx < activeIdx);
    el.classList.toggle("active", idx === activeIdx);
  });
}

function updateWorkflowPill() {
  const selected = selectedPaperIndices.size;
  const stage = currentAnalysis ? "Synthesis ready" : papers.length ? `${selected} selected` : "Ready";
  workflowPill.textContent = `${papers.length} papers · ${stage}`;
}

// --- Navigation Bindings ---
document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});
document.querySelectorAll(".quick-card").forEach((card) => {
  card.addEventListener("click", () => switchView(card.dataset.jump));
});

// --- Skills & Quality Rules ---
async function loadSkillsAndRules() {
  try {
    const data = await readJson(await fetch("/api/skills"));
    const grid = document.querySelector("#skills-grid");
    const rulesList = document.querySelector("#quality-rules-list");
    grid.replaceChildren();
    (data.skills || []).forEach((skill) => {
      const card = document.createElement("div");
      card.className = "skill-card";
      appendText(card, "strong", "", `${skill.id}. ${skill.name}`);
      appendText(card, "p", "muted", `${skill.explanation} ${skill.application}`);
      grid.append(card);
    });
    rulesList.replaceChildren();
    (data.quality_rules || []).forEach((rule) => appendText(rulesList, "li", "", rule));
  } catch {
    // Ignore optional skills panel load failure
  }
}

// --- Modules 1 & 2: Problem & Objectives ---
function renderProblem(problem) {
  currentProblem = problem;
  document.querySelector("#prob-domain").textContent = problem.domain || "Interdisciplinary Academic Research";
  document.querySelector("#prob-statement").textContent = problem.research_problem || "";
  document.querySelector("#prob-scope").textContent = problem.scope || "";
  document.querySelector("#prob-primary-obj").textContent = problem.primary_objective || "";
  document.querySelector("#problem-mode-note").textContent = problem.generation_mode || "";

  const kwWrap = document.querySelector("#prob-keywords");
  kwWrap.replaceChildren();
  (problem.keywords || []).forEach((kw) => appendText(kwWrap, "span", "badge", kw));

  const fillList = (id, items) => {
    const el = document.querySelector(id);
    el.replaceChildren();
    (items || []).forEach((item) => appendText(el, "li", "", item));
  };
  fillList("#prob-boundaries", problem.boundaries);
  fillList("#prob-secondary-objs", problem.secondary_objectives);
  fillList("#prob-questions", problem.research_questions);

  document.querySelector("#problem-results").classList.remove("hidden");
  updatePipelineProgress("topic");
}

async function runProblemFraming(topic) {
  const cleanTopic = (topic || "").trim();
  if (!cleanTopic) return;
  currentQuery = cleanTopic;
  problemTopicInput.value = cleanTopic;
  runProblemBtn.disabled = true;
  runProblemBtn.textContent = "Framing…";
  try {
    const payload = await readJson(await fetch("/api/problem", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic: cleanTopic }),
    }));
    renderProblem(payload.problem);
    hideStatus();
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    runProblemBtn.disabled = false;
    runProblemBtn.textContent = "Frame Problem & Objectives ✦";
  }
}

runProblemBtn.addEventListener("click", () => runProblemFraming(problemTopicInput.value));
goDiscoverBtn.addEventListener("click", () => {
  const topic = problemTopicInput.value.trim() || currentQuery;
  if (topic) collectMultiSource(topic);
});

// --- Modules 4 & 5: Collection, Cleaning & Filtering ---
function applyPaperFilters() {
  const minYr = parseInt(filterYearMin.value, 10);
  const maxYr = parseInt(filterYearMax.value, 10);
  const authorQ = filterAuthor.value.trim().toLowerCase();
  const keyQ = filterKeyword.value.trim().toLowerCase();
  const reliableOnly = filterReliable.checked;

  filteredIndices = [];
  papers.forEach((paper, idx) => {
    if (!Number.isNaN(minYr) && (!paper.year || paper.year < minYr)) return;
    if (!Number.isNaN(maxYr) && (!paper.year || paper.year > maxYr)) return;
    if (authorQ && !(paper.authors || []).some((a) => a.toLowerCase().includes(authorQ))) return;
    if (keyQ) {
      const hay = `${paper.title || ""} ${paper.abstract || ""} ${paper.journal || ""}`.toLowerCase();
      if (!hay.includes(keyQ)) return;
    }
    if (reliableOnly && paper.is_reliable === false) return;
    filteredIndices.push(idx);
  });
  currentPage = 1;
  renderPapers();
}

function updateSelection() {
  const selected = selectedPaperIndices.size;
  analyzeButton.disabled = selected === 0;
  analyzeButton.textContent = selected
    ? `Analyze ${selected} selected paper${selected === 1 ? "" : "s"} ✦`
    : "Analyze selected papers ✦";
  paperList.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.disabled = !checkbox.checked && selected >= MAX_SELECTED;
  });
  updateWorkflowPill();
}

function updateResultsMeta() {
  const total = filteredIndices.length;
  const range = total
    ? ` · Showing ${(currentPage - 1) * PAGE_SIZE + 1}–${Math.min(currentPage * PAGE_SIZE, total)} of ${total}`
    : "";
  const source = resultSource ? ` via ${resultSource}` : "";
  document.querySelector("#results-meta").textContent = `${papers.length} cleaned papers${source}${range}`;
}

function updatePagination() {
  const pageCount = Math.ceil(filteredIndices.length / PAGE_SIZE);
  pagination.classList.toggle("hidden", pageCount <= 1);
  previousPageButton.disabled = currentPage <= 1;
  nextPageButton.disabled = currentPage >= pageCount;
  pageIndicator.textContent = `Page ${currentPage} of ${pageCount}`;
}

function renderPapers() {
  paperList.replaceChildren();
  if (!filteredIndices.length) {
    showStatus(papers.length ? "No papers match the active filters." : "No papers collected yet.");
    updateSelection();
    updatePagination();
    updateResultsMeta();
    return;
  }
  hideStatus();
  const firstPos = (currentPage - 1) * PAGE_SIZE;
  filteredIndices.slice(firstPos, firstPos + PAGE_SIZE).forEach((index) => {
    const paper = papers[index];
    const card = document.createElement("article");
    card.className = "paper-card";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = String(index);
    checkbox.checked = selectedPaperIndices.has(index);
    checkbox.setAttribute("aria-label", `Select ${paper.title}`);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked && selectedPaperIndices.size >= MAX_SELECTED) {
        checkbox.checked = false;
        return;
      }
      if (checkbox.checked) selectedPaperIndices.add(index);
      else selectedPaperIndices.delete(index);
      updateSelection();
    });

    const content = document.createElement("div");
    const title = document.createElement("a");
    title.className = "paper-title";
    title.textContent = paper.title;
    title.href = paper.doi || paper.url || "#";
    title.target = "_blank";
    title.rel = "noopener noreferrer";

    const meta = document.createElement("p");
    meta.className = "paper-meta";
    const authors = paper.authors || [];
    const authorList = authors.length > 4 ? `${authors.slice(0, 4).join(", ")} et al.` : authors.join(", ");
    meta.textContent = [authorList || "Author not reported", paper.year || "n.d.", paper.journal].filter(Boolean).join(" · ");
    content.append(title, meta);

    if (paper.abstract) {
      const abstract = document.createElement("p");
      abstract.className = "paper-abstract";
      abstract.textContent = paper.abstract.length > 340 ? `${paper.abstract.slice(0, 340)}…` : paper.abstract;
      content.append(abstract);
    }

    const badges = document.createElement("div");
    badges.className = "paper-badges";
    if (paper.source_api) appendText(badges, "span", "badge", paper.source_api);
    if (paper.cited_by_count) appendText(badges, "span", "badge", `${paper.cited_by_count.toLocaleString()} citations`);
    if (paper.doi) appendText(badges, "span", "badge", paper.doi_valid === false ? "DOI unverified" : "DOI verified");
    if (typeof paper.quality_score === "number") appendText(badges, "span", "badge", `Quality ${paper.quality_score}%`);
    if (Array.isArray(paper.missing_fields) && paper.missing_fields.length) {
      appendText(badges, "span", "badge", `Missing: ${paper.missing_fields.join(", ")}`);
    }
    if (badges.childElementCount) content.append(badges);

    card.append(checkbox, content);
    paperList.append(card);
  });
  updateSelection();
  updatePagination();
  updateResultsMeta();
}

function renderCleaningBanner(summary, sourceCounts) {
  if (!summary) {
    cleaningBanner.classList.add("hidden");
    return;
  }
  const sourcesText = sourceCounts
    ? Object.entries(sourceCounts).map(([k, v]) => `${k}: ${v}`).join(" · ")
    : "";
  cleaningBanner.textContent =
    `Data Cleaning Summary: ${summary.raw_count} raw records → ${summary.cleaned_count} unique papers ` +
    `(${summary.duplicates_removed} duplicates removed, ${summary.reliable_count} reliable metadata records). ` +
    (sourcesText ? `Sources: ${sourcesText}` : "");
  cleaningBanner.classList.remove("hidden");
}

async function collectMultiSource(query) {
  const cleanQuery = (query || "").trim();
  if (!cleanQuery) return;
  currentQuery = cleanQuery;
  problemTopicInput.value = cleanQuery;
  const checkedSources = [...document.querySelectorAll('input[name="source-api"]:checked')].map((el) => el.value);
  const sourcesParam = checkedSources.length ? checkedSources.join(",") : "openalex,crossref,semanticscholar";

  switchView("discovery");
  showStatus("Collecting publications across selected APIs and running deduplication…");
  document.querySelector("#results-title").textContent = `Research on “${currentQuery}”`;
  collectMultiBtn.disabled = true;
  researchButton.disabled = true;

  try {
    const payload = await readJson(
      await fetch(`/api/collect?q=${encodeURIComponent(currentQuery)}&sources=${encodeURIComponent(sourcesParam)}`),
    );
    papers = payload.papers || [];
    filteredIndices = papers.map((_, idx) => idx);
    selectedPaperIndices.clear();
    papers.slice(0, 10).forEach((_, idx) => selectedPaperIndices.add(idx));
    resultSource = Object.keys(payload.source_counts || {}).join(", ") || "Multi-API";
    currentAnalytics = payload.analytics || null;
    lastCleaningSummary = payload.cleaning_summary || null;
    renderCleaningBanner(lastCleaningSummary, payload.source_counts);
    renderPapers();
    if (currentAnalytics) renderAnalytics(currentAnalytics);
    updatePipelineProgress("clean");
    if (payload.notices && payload.notices.length) {
      showStatus(payload.notices.join(" "));
    }
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    collectMultiBtn.disabled = false;
    researchButton.disabled = false;
  }
}

async function searchLiterature(query) {
  const cleanQuery = (query || "").trim();
  if (!cleanQuery) return;
  currentQuery = cleanQuery;
  problemTopicInput.value = cleanQuery;
  switchView("discovery");
  showStatus("Searching scholarly literature…");
  document.querySelector("#results-title").textContent = `Research on “${currentQuery}”`;
  researchButton.disabled = true;
  sendButton.disabled = true;

  try {
    const payload = await readJson(await fetch(`/api/search?q=${encodeURIComponent(currentQuery)}`));
    papers = payload.papers || [];
    filteredIndices = papers.map((_, idx) => idx);
    selectedPaperIndices.clear();
    resultSource = payload.source || "OpenAlex";
    cleaningBanner.classList.add("hidden");
    renderPapers();
    updatePipelineProgress("collect");
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    researchButton.disabled = false;
    sendButton.disabled = false;
  }
}

collectMultiBtn.addEventListener("click", () => {
  const topic = problemTopicInput.value.trim() || topicInput.value.trim() || currentQuery;
  if (topic) collectMultiSource(topic);
});

[filterYearMin, filterYearMax, filterAuthor, filterKeyword, filterReliable].forEach((el) => {
  el.addEventListener("input", applyPaperFilters);
  el.addEventListener("change", applyPaperFilters);
});

selectTopBtn.addEventListener("click", () => {
  selectedPaperIndices.clear();
  filteredIndices.slice(0, 15).forEach((idx) => selectedPaperIndices.add(idx));
  renderPapers();
});

clearSelectBtn.addEventListener("click", () => {
  selectedPaperIndices.clear();
  renderPapers();
});

previousPageButton.addEventListener("click", () => {
  if (currentPage <= 1) return;
  currentPage -= 1;
  renderPapers();
});

nextPageButton.addEventListener("click", () => {
  if (currentPage >= Math.ceil(filteredIndices.length / PAGE_SIZE)) return;
  currentPage += 1;
  renderPapers();
});

// --- Step 5: PDF Upload & Extraction ---
pdfUploadBtn.addEventListener("click", async () => {
  const file = pdfUploadInput.files && pdfUploadInput.files[0];
  if (!file) {
    showStatus("Choose a PDF file to upload first.", true);
    return;
  }
  pdfUploadBtn.disabled = true;
  pdfUploadBtn.textContent = "Extracting PDF…";
  try {
    const formData = new FormData();
    formData.append("file", file);
    const payload = await readJson(await fetch("/api/upload-pdf", {
      method: "POST",
      body: formData,
    }));
    const docPaper = payload.paper;
    uploadedPdfs.unshift(docPaper);
    papers.unshift(docPaper);
    // Shift existing selected indices by +1 and select newly uploaded PDF at index 0
    selectedPaperIndices = new Set([0, ...[...selectedPaperIndices].map((i) => i + 1).filter((i) => i < MAX_SELECTED)]);
    filteredIndices = papers.map((_, i) => i);
    renderPapers();

    const card = document.createElement("article");
    card.className = "panel";
    appendText(card, "h3", "", `${docPaper.title} (${docPaper.page_count || "?"} pages)`);
    appendText(card, "p", "muted", `File: ${docPaper.filename} · DOI: ${docPaper.doi || "Not reported"}`);
    const sections = docPaper.sections || {};
    Object.entries(sections).forEach(([secName, secText]) => {
      const det = document.createElement("details");
      appendText(det, "summary", "", `Section: ${secName.toUpperCase()}`);
      appendText(det, "p", "muted", secText.slice(0, 1200));
      card.append(det);
    });
    uploadedPdfsList.prepend(card);
    pdfUploadInput.value = "";
    hideStatus();
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    pdfUploadBtn.disabled = false;
    pdfUploadBtn.textContent = "Upload & Extract PDF";
  }
});

// --- Chat & Workflow Launch ---
function renderConversation(messages) {
  conversationElement.replaceChildren();
  messages.forEach((message) => {
    if (message.role === "user") {
      const turn = document.createElement("div");
      turn.className = "user-turn";
      const bubble = document.createElement("div");
      bubble.className = "user-bubble";
      appendText(bubble, "p", "", message.content);
      appendText(turn, "span", "user-avatar", "Y");
      turn.prepend(bubble);
      conversationElement.append(turn);
      return;
    }

    const turn = document.createElement("div");
    turn.className = "assistant-turn";
    appendText(turn, "div", "assistant-avatar", "✦");
    const content = document.createElement("div");
    content.className = "assistant-content chat-message-content";
    appendText(content, "p", "chat-message-text", message.content);
    if (message.provider) {
      appendText(content, "p", "muted", `Answered by ${message.provider}`);
    }
    turn.append(content);
    conversationElement.append(turn);
  });
}

async function sendChatMessage(message) {
  switchView("dashboard");
  const requestMessages = [
    ...chatMessages.slice(-(MAX_CHAT_MESSAGES - 2)),
    { role: "user", content: message },
  ];
  welcome.classList.add("hidden");
  conversationElement.classList.remove("hidden");
  sendButton.disabled = true;
  researchButton.disabled = true;
  sendButton.textContent = "…";
  renderConversation([...requestMessages, { role: "assistant", content: "Thinking…" }]);
  try {
    const payload = await readJson(await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: requestMessages }),
    }));
    chatMessages = [...requestMessages, {
      role: "assistant",
      content: payload.reply,
      provider: payload.provider,
    }].slice(-MAX_CHAT_MESSAGES);
    saveHistoryEntry(message.slice(0, 70), "chat", { messages: chatMessages });
  } catch (error) {
    chatMessages = [...requestMessages, {
      role: "assistant",
      content: `I couldn't get a response: ${error.message}`,
    }].slice(-MAX_CHAT_MESSAGES);
  } finally {
    renderConversation(chatMessages);
    sendButton.disabled = false;
    researchButton.disabled = false;
    sendButton.innerHTML = 'Send <span aria-hidden="true">↑</span>';
    topicInput.focus();
  }
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = topicInput.value.trim();
  if (!message) return;
  topicInput.value = "";
  sendChatMessage(message);
});

researchButton.addEventListener("click", () => {
  const topic = topicInput.value.trim() || currentQuery;
  if (!topic) return;
  runProblemFraming(topic);
  collectMultiSource(topic);
});

document.querySelectorAll(".topic-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    topicInput.value = chip.textContent;
    if (chip.dataset.action === "chat") {
      searchForm.requestSubmit();
    } else {
      runProblemFraming(chip.textContent);
      collectMultiSource(chip.textContent);
    }
  });
});

// --- Modules 3, 6, 7, 10, 11: Multi-Model Analysis Rendering ---
function renderModelReview(provider, comparison) {
  const panel = document.querySelector(`#${provider}-comparison-panel`);
  if (!comparison || typeof comparison !== "object") {
    panel.classList.add("hidden");
    return;
  }
  document.querySelector(`#${provider}-agreement`).textContent = comparison.agreement || "Not reported";
  document.querySelector(`#${provider}-five-year-outlook`).textContent = comparison.five_year_outlook || "Not reported";
  document.querySelector(`#${provider}-outlook-basis`).textContent = comparison.outlook_basis || "Not reported";
  const providerName = provider === "openrouter" ? "OpenRouter" : "Groq";
  document.querySelector(`#${provider}-forecast-confidence`).textContent =
    `${providerName} confidence: ${comparison.confidence || "unspecified"}`;

  for (const [field, values] of [
    ["differences", comparison.differences],
    ["verification", comparison.verification_notes],
  ]) {
    const list = document.querySelector(`#${provider}-${field}`);
    list.replaceChildren();
    (Array.isArray(values) ? values : []).forEach((value) => appendText(list, "li", "", value));
  }
  panel.classList.remove("hidden");
}

function renderAnalytics(analytics) {
  if (!analytics || !analytics.descriptive_stats) return;
  currentAnalytics = analytics;
  const stats = analytics.descriptive_stats;
  document.querySelector("#kpi-total").textContent = stats.total_papers ?? 0;
  document.querySelector("#kpi-complete").textContent = `${stats.completeness_rate ?? 0}%`;
  document.querySelector("#kpi-citations").textContent = (stats.total_citations ?? 0).toLocaleString();
  document.querySelector("#kpi-mean-med").textContent = `${stats.mean_citations ?? 0} / ${stats.median_citations ?? 0}`;
  document.querySelector("#kpi-years").textContent =
    stats.year_min && stats.year_max ? `${stats.year_min}–${stats.year_max}` : "—";

  if (typeof window.Chart !== "function") return;
  const charts = analytics.charts || {};
  const palette = ["#1a73e8", "#34a853", "#fbbc04", "#ea4335", "#9334e6", "#00acc1", "#ff7043", "#5c6bc0"];

  const drawChart = (canvasId, type, chartData, label) => {
    const canvas = document.querySelector(`#${canvasId}`);
    if (!canvas || !chartData) return;
    if (chartInstances[canvasId]) {
      chartInstances[canvasId].destroy();
    }
    chartInstances[canvasId] = new window.Chart(canvas, {
      type,
      data: {
        labels: chartData.labels || [],
        datasets: [{
          label,
          data: chartData.values || [],
          backgroundColor: type === "line" ? "rgba(26, 115, 232, 0.15)" : palette,
          borderColor: type === "line" ? "#1a73e8" : "#ffffff",
          borderWidth: type === "line" ? 2 : 1,
          fill: type === "line",
          tension: 0.25,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: type === "pie" },
        },
      },
    });
  };

  drawChart("chart-trend", "line", charts.publication_trend_line, "Publications");
  drawChart("chart-methods", "bar", charts.methodology_bar, "Papers");
  drawChart("chart-domains", "pie", charts.domain_pie, "Domain Count");
  drawChart("chart-algorithms", "bar", charts.algorithm_bar, "Mentions");
}

async function refreshAnalytics() {
  if (!papers.length) return;
  try {
    const payload = await readJson(await fetch("/api/analytics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        papers,
        paper_analyses: currentAnalysis?.paper_analyses || [],
      }),
    }));
    renderAnalytics(payload.analytics);
  } catch (error) {
    showStatus(error.message, true);
  }
}

refreshAnalyticsBtn.addEventListener("click", refreshAnalytics);

function renderAnalysis(data) {
  document.querySelector("#overview").textContent = data.overview || "Not reported";
  const providerStatus = data.provider_status || {};
  const reviewProvider = providerStatus.review_provider || "Unknown";
  const crossChecks = Array.isArray(providerStatus.cross_check_providers)
    ? providerStatus.cross_check_providers
    : [];
  document.querySelector("#provider-status").textContent =
    `Primary review: ${reviewProvider}. Cross-checked by: ${crossChecks.length ? crossChecks.join(", ") : "None"}.`;

  // Literature Review Table
  const tbody = document.querySelector("#lit-review-tbody");
  tbody.replaceChildren();
  (data.literature_review_table || []).forEach((row) => {
    const tr = document.createElement("tr");
    appendText(tr, "td", "", String(row.reference_number || ""));
    appendText(tr, "td", "", `${row.title || ""} (${row.year || "n.d."})`);
    appendText(tr, "td", "", row.authors || "Not reported");
    appendText(tr, "td", "", row.objective || "Not reported");
    appendText(tr, "td", "", row.methodology || "Not reported");
    appendText(tr, "td", "", row.algorithms || "Not reported");
    appendText(tr, "td", "", row.datasets || "Not reported");
    appendText(tr, "td", "", row.results || "Not reported");
    appendText(tr, "td", "", row.limitations || "Not reported");
    const linkTd = document.createElement("td");
    if (row.doi_or_url && row.doi_or_url !== "Not reported") {
      const a = document.createElement("a");
      a.href = row.doi_or_url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = "Source";
      linkTd.append(a);
    } else {
      linkTd.textContent = "Not reported";
    }
    tr.append(linkTd);
    tbody.append(tr);
  });

  // Categories
  const categories = document.querySelector("#categories");
  categories.replaceChildren();
  (Array.isArray(data.categories) ? data.categories : []).forEach((item) => {
    const card = document.createElement("div");
    card.className = "category";
    appendText(card, "h3", "", item.name || "Research theme");
    appendText(card, "p", "", item.focus || "Not reported");
    if (item.synthesis) appendText(card, "p", "", item.synthesis);
    if (Array.isArray(item.paper_titles) && item.paper_titles.length) {
      appendText(card, "p", "related", `Related works: ${item.paper_titles.join("; ")}`);
    }
    categories.append(card);
  });

  // APA 7 References
  const apaList = document.querySelector("#apa7-references");
  apaList.replaceChildren();
  (data.apa7_references || []).forEach((ref) => appendText(apaList, "li", "", ref));

  // Comparative Analysis & Patterns
  const comp = data.comparative_analysis || {};
  document.querySelector("#comp-methods").textContent = comp.methodology_comparison || "Not reported";
  document.querySelector("#comp-datasets").textContent = comp.dataset_comparison || "Not reported";
  document.querySelector("#comparison").textContent = data.comparison || "";

  const simList = document.querySelector("#comp-similarities");
  simList.replaceChildren();
  (comp.similarities || []).forEach((s) => appendText(simList, "li", "", s));

  const diffList = document.querySelector("#comp-differences");
  diffList.replaceChildren();
  [...(comp.differences || []), ...(comp.cross_paper_limitations || [])].forEach((d) => appendText(diffList, "li", "", d));

  const pat = data.patterns || {};
  document.querySelector("#pat-methods").textContent = (pat.frequent_methods || []).join(", ") || "Not reported";
  document.querySelector("#pat-algorithms").textContent = (pat.popular_algorithms || []).join(", ") || "Not reported";
  document.querySelector("#pat-trends").textContent = pat.publication_trends || "Not reported";
  document.querySelector("#pat-underexplored").textContent = (pat.underexplored_areas || []).join(", ") || "Not reported";

  // Timeline
  const timeline = document.querySelector("#timeline");
  timeline.replaceChildren();
  (Array.isArray(data.timeline) ? data.timeline : []).forEach((item) => {
    const row = document.createElement("div");
    row.className = "timeline-item";
    appendText(row, "span", "timeline-year", item.year == null ? "Undated" : String(item.year));
    appendText(row, "span", "timeline-text", item.development || "Not reported");
    timeline.append(row);
  });

  // Interpretation & Candidate Gaps
  const interp = data.interpretation || {};
  document.querySelector("#interp-summary").textContent = interp.plain_language_summary || data.overview || "Not reported";
  document.querySelector("#interp-stats").textContent = interp.statistical_interpretation || "";
  if (interp.evidence_vs_interpretation_note) {
    document.querySelector("#evidence-vs-interpretation").textContent = interp.evidence_vs_interpretation_note;
  }

  const candWrap = document.querySelector("#candidate-gaps-list");
  candWrap.replaceChildren();
  (data.candidate_gaps || []).forEach((item, idx) => {
    const card = document.createElement("div");
    card.className = "category";
    appendText(card, "h3", "", `Candidate Gap ${idx + 1}: ${item.gap || ""}`);
    appendText(card, "p", "", `Evidence basis: ${item.evidence_basis || "Not reported"}`);
    appendText(card, "p", "muted", `Uncertainty note: ${item.uncertainty_note || "Requires verification."}`);
    if (item.supporting_references && item.supporting_references.length) {
      appendText(card, "p", "related", `Supporting references: ${item.supporting_references.join(", ")}`);
    }
    candWrap.append(card);
  });

  const gaps = document.querySelector("#gaps");
  gaps.replaceChildren();
  (Array.isArray(data.gaps) ? data.gaps : []).forEach((gap) => appendText(gaps, "li", "", gap));

  const recList = document.querySelector("#future-recommendations");
  recList.replaceChildren();
  (data.recommendations || []).forEach((rec) => appendText(recList, "li", "", rec));

  renderModelReview("groq", data.model_comparison);
  renderModelReview("openrouter", data.openrouter_comparison);

  if (data.analytics) renderAnalytics(data.analytics);
  updateWorkflowPill();
  updatePipelineProgress("report");
}

analyzeButton.addEventListener("click", async () => {
  const selected = [...selectedPaperIndices].sort((a, b) => a - b).map((index) => papers[index]);
  if (!selected.length) return;
  analyzeButton.disabled = true;
  analyzeButton.textContent = "Analyzing across AI models…";
  showStatus("Running structured Academic Analyst synthesis across configured AI models…");
  try {
    const payload = await readJson(await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: currentQuery, papers: selected }),
    }));
    currentAnalysis = payload.analysis;
    window.selectedPapers = selected;
    hideStatus();
    renderAnalysis(currentAnalysis);
    switchView("literature");
    saveHistoryEntry(currentQuery || "Academic Analysis", "research", {
      query: currentQuery,
      papers,
      selectedIndices: [...selectedPaperIndices],
      analysis: currentAnalysis,
    });
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    analyzeButton.disabled = false;
    updateSelection();
  }
});

// --- Module 12: Exports (PDF, DOCX, CSV) ---
async function triggerExport(endpoint, filenameFallback, button, label) {
  const selected = window.selectedPapers || [...selectedPaperIndices].sort((a, b) => a - b).map((i) => papers[i]);
  if (endpoint !== "/api/report/csv" && (!currentAnalysis || !selected.length)) {
    showStatus("Select papers and run analysis before exporting PDF or DOCX reports.", true);
    return;
  }
  if (!selected.length && !papers.length) {
    showStatus("Collect or select papers before exporting.", true);
    return;
  }
  button.disabled = true;
  button.textContent = "Exporting…";
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: currentQuery,
        papers: selected.length ? selected : papers,
        analysis: currentAnalysis || {},
        problem: currentProblem,
        analytics: currentAnalytics,
      }),
    });
    if (!response.ok) {
      const payload = await response.json();
      throw new Error(payload.error || "Export failed.");
    }
    const reportId = response.headers.get("X-Report-ID");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const ext = filenameFallback.split(".").pop();
    link.download = reportId ? `researchmate-report-${reportId}.${ext}` : filenameFallback;
    link.click();
    URL.revokeObjectURL(url);
    showStatus(`Exported ${link.download}.`);
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

pdfButton.addEventListener("click", () =>
  triggerExport("/api/report", "researchmate-report.pdf", pdfButton, "↓ Export PDF Report"));
docxButton.addEventListener("click", () =>
  triggerExport("/api/report/docx", "researchmate-report.docx", docxButton, "↓ Export DOCX Report"));
csvButton.addEventListener("click", () =>
  triggerExport("/api/report/csv", "researchmate-literature-review.csv", csvButton, "↓ Export CSV Dataset"));

// --- Optional Login & User History ---
const historyToggle = document.querySelector("#history-toggle");
const historySidebar = document.querySelector("#history-sidebar");
const newChatButton = document.querySelector("#new-chat-button");
const historyGuest = document.querySelector("#history-guest");
const historyListWrap = document.querySelector("#history-list-wrap");
const historyList = document.querySelector("#history-list");
const authOpenButton = document.querySelector("#auth-open-button");
const sidebarSigninButton = document.querySelector("#sidebar-signin-button");
const userMenu = document.querySelector("#user-menu");
const userBadge = document.querySelector("#user-badge");
const logoutButton = document.querySelector("#logout-button");
const authModal = document.querySelector("#auth-modal");
const authCloseButton = document.querySelector("#auth-close-button");
const authModalTitle = document.querySelector("#auth-modal-title");
const authForm = document.querySelector("#auth-form");
const authUsernameInput = document.querySelector("#auth-username");
const authPasswordInput = document.querySelector("#auth-password");
const authError = document.querySelector("#auth-error");
const authSubmitButton = document.querySelector("#auth-submit-button");
const authSwitchText = document.querySelector("#auth-switch-text");
const authSwitchButton = document.querySelector("#auth-switch-button");

let currentUser = null;
let authMode = "login";

function setAuthMode(mode) {
  authMode = mode;
  const isLogin = mode === "login";
  authModalTitle.textContent = isLogin ? "Sign in to ResearchMate AI" : "Create your account";
  authSubmitButton.textContent = isLogin ? "Sign in" : "Create account";
  authSwitchText.textContent = isLogin ? "Don't have an account?" : "Already have an account?";
  authSwitchButton.textContent = isLogin ? "Create one" : "Sign in";
  authPasswordInput.setAttribute("autocomplete", isLogin ? "current-password" : "new-password");
  authError.classList.add("hidden");
}

function openAuthModal(mode = "login") {
  setAuthMode(mode);
  authModal.classList.remove("hidden");
  authUsernameInput.focus();
}

function closeAuthModal() {
  authModal.classList.add("hidden");
  authForm.reset();
  authError.classList.add("hidden");
}

function renderAuthUI() {
  const signedIn = Boolean(currentUser);
  authOpenButton.classList.toggle("hidden", signedIn);
  userMenu.classList.toggle("hidden", !signedIn);
  historyGuest.classList.toggle("hidden", signedIn);
  historyListWrap.classList.toggle("hidden", !signedIn);
  if (signedIn) userBadge.textContent = currentUser.username;
}

async function loadHistory() {
  if (!currentUser) {
    historyList.replaceChildren();
    return;
  }
  try {
    const data = await readJson(await fetch("/api/history"));
    historyList.replaceChildren();
    if (!data.items.length) {
      appendText(historyList, "p", "muted", "No saved history yet.");
      return;
    }
    data.items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "history-item";
      const title = appendText(row, "span", "history-item-title", item.title);
      title.title = item.title;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "history-delete";
      del.setAttribute("aria-label", `Delete ${item.title}`);
      del.textContent = "×";
      del.addEventListener("click", async (event) => {
        event.stopPropagation();
        await fetch(`/api/history/${item.id}`, { method: "DELETE" });
        loadHistory();
      });
      row.addEventListener("click", () => restoreHistoryItem(item.id));
      row.append(del);
      historyList.append(row);
    });
  } catch {
    // Ignore transient errors
  }
}

async function restoreHistoryItem(itemId) {
  try {
    const item = await readJson(await fetch(`/api/history/${itemId}`));
    if (item.kind === "chat" && Array.isArray(item.payload?.messages)) {
      chatMessages = item.payload.messages;
      switchView("dashboard");
      welcome.classList.add("hidden");
      conversationElement.classList.remove("hidden");
      renderConversation(chatMessages);
    } else if (item.kind === "research" && item.payload) {
      currentQuery = item.payload.query || item.title;
      papers = item.payload.papers || [];
      filteredIndices = papers.map((_, i) => i);
      selectedPaperIndices = new Set(item.payload.selectedIndices || []);
      window.selectedPapers = [...selectedPaperIndices].map((i) => papers[i]).filter(Boolean);
      renderPapers();
      if (item.payload.analysis) {
        currentAnalysis = item.payload.analysis;
        renderAnalysis(currentAnalysis);
        switchView("literature");
      } else {
        switchView("discovery");
      }
    }
  } catch {
    // Ignore restore errors
  }
}

async function saveHistoryEntry(title, kind, payload) {
  if (!currentUser) return;
  try {
    await fetch("/api/history", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, kind, payload }),
    });
    loadHistory();
  } catch {
    // Ignore background save errors
  }
}

async function refreshAuthState() {
  try {
    const data = await readJson(await fetch("/api/auth/me"));
    currentUser = data.user;
  } catch {
    currentUser = null;
  }
  renderAuthUI();
  if (currentUser) loadHistory();
}

historyToggle.addEventListener("click", () => {
  const collapsed = historySidebar.classList.toggle("collapsed");
  historyToggle.setAttribute("aria-expanded", String(!collapsed));
});

newChatButton.addEventListener("click", () => {
  chatMessages = [];
  papers = [];
  filteredIndices = [];
  selectedPaperIndices.clear();
  currentAnalysis = null;
  currentProblem = null;
  currentAnalytics = null;
  currentQuery = "";
  conversationElement.replaceChildren();
  conversationElement.classList.add("hidden");
  welcome.classList.remove("hidden");
  cleaningBanner.classList.add("hidden");
  document.querySelector("#problem-results").classList.add("hidden");
  switchView("dashboard");
  updateSelection();
  updatePipelineProgress("topic");
  topicInput.focus();
});

authOpenButton.addEventListener("click", () => openAuthModal("login"));
sidebarSigninButton.addEventListener("click", () => openAuthModal("login"));
authCloseButton.addEventListener("click", closeAuthModal);
authModal.addEventListener("click", (event) => {
  if (event.target === authModal) closeAuthModal();
});
authSwitchButton.addEventListener("click", () => {
  setAuthMode(authMode === "login" ? "register" : "login");
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authError.classList.add("hidden");
  const endpoint = authMode === "login" ? "/api/auth/login" : "/api/auth/register";
  try {
    const data = await readJson(await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: authUsernameInput.value.trim(),
        password: authPasswordInput.value,
      }),
    }));
    currentUser = data.user;
    closeAuthModal();
    renderAuthUI();
    loadHistory();
  } catch (error) {
    authError.textContent = error.message;
    authError.classList.remove("hidden");
  }
});

logoutButton.addEventListener("click", async () => {
  await fetch("/api/auth/logout", { method: "POST" });
  currentUser = null;
  renderAuthUI();
  historyList.replaceChildren();
});

loadSkillsAndRules();
refreshAuthState();

// --- Per-Section PDF Download ---
document.querySelectorAll(".section-pdf-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const section = btn.dataset.section;
    const originalLabel = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Preparing PDF…";
    try {
      const response = await fetch("/api/report/section", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          section,
          query: currentQuery || "ResearchMate AI",
          data: {
            messages: chatMessages,
            problem: currentProblem,
            papers,
            cleaning_summary: lastCleaningSummary,
            pdfs: uploadedPdfs,
            analysis: currentAnalysis,
            analytics: currentAnalytics,
          },
        }),
      });
      if (!response.ok) {
        const payload = await response.json();
        throw new Error(payload.error || "Could not generate section PDF.");
      }
      const reportId = response.headers.get("X-Report-ID") || "section";
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `researchmate-${section}-${reportId}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      showStatus(`Downloaded ${link.download}.`);
    } catch (error) {
      showStatus(error.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = originalLabel;
    }
  });
});
