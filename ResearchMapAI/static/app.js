const searchForm = document.querySelector("#search-form");
const topicInput = document.querySelector("#topic");
const sendButton = document.querySelector("#send-button");
const researchButton = document.querySelector("#research-button");
const analyzeButton = document.querySelector("#analyze-button");
const pdfButton = document.querySelector("#pdf-button");
const welcome = document.querySelector("#welcome");
const conversationElement = document.querySelector("#conversation");
const workspace = document.querySelector("#workspace");
const analysisSection = document.querySelector("#analysis");
const paperList = document.querySelector("#paper-list");
const statusMessage = document.querySelector("#status");
const pagination = document.querySelector("#pagination");
const previousPageButton = document.querySelector("#previous-page");
const nextPageButton = document.querySelector("#next-page");
const pageIndicator = document.querySelector("#page-indicator");

const PAGE_SIZE = 20;
const MAX_SELECTED = 50;
const MAX_CHAT_MESSAGES = 12;
let papers = [];
let selectedPaperIndices = new Set();
let currentAnalysis = null;
let currentQuery = "";
let currentPage = 1;
let resultSource = "";
let chatMessages = [];

function showStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("error", isError);
  statusMessage.classList.remove("hidden");
}

function updateSelection() {
  const selected = selectedPaperIndices.size;
  analyzeButton.disabled = selected === 0;
  analyzeButton.textContent = selected ? `Map ${selected} selected paper${selected === 1 ? "" : "s"} ✦` : "Map selected research ✦";
  paperList.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.disabled = !checkbox.checked && selected >= MAX_SELECTED;
  });
}

function updateResultsMeta() {
  const range = papers.length
    ? ` · Showing ${(currentPage - 1) * PAGE_SIZE + 1}–${Math.min(currentPage * PAGE_SIZE, papers.length)} of ${papers.length}`
    : "";
  const source = resultSource ? ` via ${resultSource}` : "";
  document.querySelector("#results-meta").textContent = `${papers.length} papers found${source}${range}`;
}

function updatePagination() {
  const pageCount = Math.ceil(papers.length / PAGE_SIZE);
  pagination.classList.toggle("hidden", pageCount <= 1);
  previousPageButton.disabled = currentPage <= 1;
  nextPageButton.disabled = currentPage >= pageCount;
  pageIndicator.textContent = `Page ${currentPage} of ${pageCount}`;
}

function renderPapers() {
  paperList.replaceChildren();
  if (!papers.length) {
    showStatus("No papers matched that search. Try a broader topic or different keywords.");
    updateSelection();
    updatePagination();
    return;
  }
  statusMessage.classList.add("hidden");
  const firstIndex = (currentPage - 1) * PAGE_SIZE;
  papers.slice(firstIndex, firstIndex + PAGE_SIZE).forEach((paper, pageIndex) => {
    const index = firstIndex + pageIndex;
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
    title.href = paper.url || "#";
    title.target = "_blank";
    title.rel = "noopener noreferrer";
    const meta = document.createElement("p");
    meta.className = "paper-meta";
    const authorList = paper.authors.length > 4 ? `${paper.authors.slice(0, 4).join(", ")} et al.` : paper.authors.join(", ");
    meta.textContent = [authorList, paper.year, paper.journal].filter(Boolean).join(" · ") || "Publication details unavailable";
    content.append(title, meta);

    if (paper.abstract) {
      const abstract = document.createElement("p");
      abstract.className = "paper-abstract";
      abstract.textContent = paper.abstract.length > 360 ? `${paper.abstract.slice(0, 360)}…` : paper.abstract;
      content.append(abstract);
    }
    const badges = document.createElement("div");
    badges.className = "paper-badges";
    if (paper.type) {
      const type = document.createElement("span");
      type.className = "badge";
      type.textContent = paper.type.replaceAll("_", " ");
      badges.append(type);
    }
    if (paper.cited_by_count) {
      const cited = document.createElement("span");
      cited.className = "badge";
      cited.textContent = `${paper.cited_by_count.toLocaleString()} citations`;
      badges.append(cited);
    }
    if (badges.childElementCount) content.append(badges);
    card.append(checkbox, content);
    paperList.append(card);
  });
  updateSelection();
  updatePagination();
  updateResultsMeta();
}

async function readJson(response) {
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "The request could not be completed.");
  return payload;
}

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
      const fallbackDetails = (message.fallbacks || [])
        .map((failure) => `${failure.provider}: ${failure.error}`)
        .join("; ");
      const notConfigured = (message.notConfigured || []).join(", ");
      const meta = [`Answered by ${message.provider}`];
      if (fallbackDetails) meta.push(`fallback used: ${fallbackDetails}`);
      if (notConfigured) meta.push(`not configured: ${notConfigured}`);
      appendText(content, "p", "chat-message-meta", meta.join("; "));
    }
    turn.append(content);
    conversationElement.append(turn);
  });
  conversationElement.scrollIntoView({ behavior: "smooth", block: "end" });
}

async function sendChatMessage(message) {
  const requestMessages = [
    ...chatMessages.slice(-(MAX_CHAT_MESSAGES - 2)),
    { role: "user", content: message },
  ];
  welcome.classList.add("hidden");
  conversationElement.classList.remove("hidden");
  workspace.classList.add("hidden");
  analysisSection.classList.add("hidden");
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
      fallbacks: payload.fallbacks,
      notConfigured: payload.not_configured,
    }].slice(-MAX_CHAT_MESSAGES);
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

async function searchLiterature(query) {
  currentQuery = query.trim();
  if (!currentQuery) return;
  papers = [];
  selectedPaperIndices.clear();
  currentPage = 1;
  resultSource = "";
  currentAnalysis = null;
  window.selectedPapers = [];
  updateSelection();
  updateResultsMeta();
  researchButton.disabled = true;
  sendButton.disabled = true;
  researchButton.textContent = "…";
  welcome.classList.add("hidden");
  conversationElement.classList.add("hidden");
  workspace.classList.remove("hidden");
  analysisSection.classList.add("hidden");
  paperList.replaceChildren();
  pagination.classList.add("hidden");
  showStatus("Searching scholarly literature…");
  document.querySelector("#results-title").textContent = `Research on “${currentQuery}”`;
  try {
    const payload = await readJson(await fetch(`/api/search?q=${encodeURIComponent(currentQuery)}`));
    papers = payload.papers;
    resultSource = payload.source || "";
    updateResultsMeta();
    renderPapers();
    workspace.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    researchButton.disabled = false;
    sendButton.disabled = false;
    researchButton.innerHTML = 'Map research <span aria-hidden="true">⌕</span>';
  }
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = topicInput.value.trim();
  if (!message) return;
  topicInput.value = "";
  sendChatMessage(message);
});

researchButton.addEventListener("click", () => searchLiterature(topicInput.value));

previousPageButton.addEventListener("click", () => {
  if (currentPage <= 1) return;
  currentPage -= 1;
  renderPapers();
  paperList.scrollIntoView({ behavior: "smooth", block: "start" });
});

nextPageButton.addEventListener("click", () => {
  if (currentPage >= Math.ceil(papers.length / PAGE_SIZE)) return;
  currentPage += 1;
  renderPapers();
  paperList.scrollIntoView({ behavior: "smooth", block: "start" });
});

document.querySelectorAll(".topic-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    topicInput.value = chip.textContent;
    if (chip.dataset.action === "chat") searchForm.requestSubmit();
    else searchLiterature(topicInput.value);
  });
});

function appendText(parent, tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

function renderModelReview(provider, comparison) {
  const panel = document.querySelector(`#${provider}-comparison-panel`);
  if (!comparison || typeof comparison !== "object") {
    panel.classList.add("hidden");
    return;
  }

  document.querySelector(`#${provider}-agreement`).textContent =
    comparison.agreement || "No shared findings were returned.";
  document.querySelector(`#${provider}-five-year-outlook`).textContent =
    comparison.five_year_outlook || "No outlook was returned.";
  document.querySelector(`#${provider}-outlook-basis`).textContent =
    comparison.outlook_basis || "No evidence basis was returned.";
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

function renderAnalysis(data) {
  document.querySelector("#overview").textContent = data.overview || "No overview was returned.";
  const providerStatus = data.provider_status || {};
  const reviewProvider = providerStatus.review_provider || "Unknown";
  const crossChecks = Array.isArray(providerStatus.cross_check_providers)
    ? providerStatus.cross_check_providers
    : [];
  const statusParts = [
    `Detailed review by ${reviewProvider}.`,
    crossChecks.length
      ? `Cross-checked by ${crossChecks.join(" and ")}.`
      : "No independent cross-check completed.",
  ];
  (Array.isArray(providerStatus.failures) ? providerStatus.failures : []).forEach((failure) => {
    statusParts.push(`${failure.provider} unavailable: ${failure.error}`);
  });
  if (Array.isArray(providerStatus.not_configured) && providerStatus.not_configured.length) {
    statusParts.push(`Not configured: ${providerStatus.not_configured.join(", ")}.`);
  }
  document.querySelector("#provider-status").textContent = statusParts.join(" ");

  const categories = document.querySelector("#categories");
  categories.replaceChildren();
  (Array.isArray(data.categories) ? data.categories : []).forEach((item) => {
    const card = document.createElement("div");
    card.className = "category";
    appendText(card, "h3", "", item.name || "Research theme");
    appendText(card, "p", "", item.focus || "No focus description provided.");
    if (item.synthesis) {
      const details = document.createElement("details");
      appendText(details, "summary", "", "Read detailed synthesis");
      appendText(details, "p", "synthesis", item.synthesis);
      card.append(details);
    }
    if (Array.isArray(item.paper_titles) && item.paper_titles.length) {
      appendText(card, "p", "related", `Related papers: ${item.paper_titles.join("; ")}`);
    }
    categories.append(card);
  });

  const timeline = document.querySelector("#timeline");
  timeline.replaceChildren();
  (Array.isArray(data.timeline) ? data.timeline : []).forEach((item) => {
    const row = document.createElement("div");
    row.className = "timeline-item";
    appendText(row, "span", "timeline-year", item.year == null ? "Undated" : String(item.year));
    appendText(row, "span", "timeline-text", item.development || "No development described.");
    if (Array.isArray(item.paper_titles) && item.paper_titles.length) {
      appendText(row, "span", "timeline-sources", `Related works: ${item.paper_titles.join("; ")}`);
    }
    timeline.append(row);
  });
  if (!timeline.childElementCount) appendText(timeline, "p", "muted", "No dated developments were identified.");

  const gaps = document.querySelector("#gaps");
  gaps.replaceChildren();
  (Array.isArray(data.gaps) ? data.gaps : []).forEach((gap) => appendText(gaps, "li", "", gap));
  if (!gaps.childElementCount) appendText(gaps, "li", "", "The analysis did not identify specific gaps. Review the papers for further questions.");
  document.querySelector("#comparison").textContent = data.comparison || "No comparison was returned.";

  renderModelReview("groq", data.model_comparison);
  renderModelReview("openrouter", data.openrouter_comparison);

  analysisSection.classList.remove("hidden");
  analysisSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

analyzeButton.addEventListener("click", async () => {
  const selected = [...selectedPaperIndices].sort((a, b) => a - b).map((index) => papers[index]);
  if (!selected.length) return;
  analyzeButton.disabled = true;
  analyzeButton.textContent = "Running three-model review…";
  analysisSection.classList.add("hidden");
  showStatus("Trying Gemini first, with Groq and OpenRouter as fallbacks. Other available models will cross-check the review. This may take a few minutes…");
  try {
    const payload = await readJson(await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: currentQuery, papers: selected }),
    }));
    currentAnalysis = payload.analysis;
    statusMessage.classList.add("hidden");
    renderAnalysis(currentAnalysis);
    window.selectedPapers = selected;
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    analyzeButton.disabled = false;
    updateSelection();
  }
});

pdfButton.addEventListener("click", async () => {
  const selected = window.selectedPapers || [];
  if (!currentAnalysis || !selected.length) return;
  pdfButton.disabled = true;
  pdfButton.textContent = "Preparing PDF…";
  try {
    const response = await fetch("/api/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: currentQuery, papers: selected, analysis: currentAnalysis }),
    });
    if (!response.ok) {
      const payload = await response.json();
      throw new Error(payload.error || "The PDF could not be generated.");
    }
    const reportId = response.headers.get("X-Report-ID");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `researchmap-literature-map-${reportId || "report"}.pdf`;
    link.click();
    URL.revokeObjectURL(url);
    if (reportId) showStatus(`Downloaded literature map report ${reportId}.`);
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    pdfButton.disabled = false;
    pdfButton.textContent = "↓ Download full report";
  }
});
