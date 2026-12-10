"use strict";

const state = { documents: [], threads: [], activeThreadId: null, toastTimer: null };
const $ = (selector) => document.querySelector(selector);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { message = (await response.json()).detail || message; } catch { /* keep status */ }
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => element.classList.remove("show"), 2600);
}

function showError(error) {
  toast(error.message || "Something went wrong. Please try again.");
}

function renderTree(filter = "") {
  const tree = $("#library-tree");
  tree.replaceChildren();
  const term = filter.trim().toLocaleLowerCase();
  let visibleDocs = 0;
  for (const documentInfo of state.documents) {
    const sections = documentInfo.sections.filter((section) => {
      const searchable = `${documentInfo.title} ${documentInfo.filename} ${section.heading} ${section.provision_id || ""}`.toLocaleLowerCase();
      return !term || searchable.includes(term);
    });
    if (term && !sections.length && !`${documentInfo.title} ${documentInfo.filename}`.toLocaleLowerCase().includes(term)) continue;
    visibleDocs += 1;
    const doc = node("div", "doc-node");
    const title = node("button", "doc-title", documentInfo.title);
    title.type = "button";
    title.addEventListener("click", () => {
      $("#query").value = documentInfo.title;
      runSearch(documentInfo.title);
    });
    doc.append(title, node("p", "doc-meta", `${documentInfo.document_type.toUpperCase()} · ${documentInfo.pdf_page_count} PDF pages`));
    for (const section of sections) {
      const item = node("div", "section-node");
      const sectionButton = node("button", "section-button");
      sectionButton.type = "button";
      sectionButton.setAttribute("aria-expanded", "false");
      const arrow = node("span", "chevron", "›");
      const sectionLabel = node("span", "section-label", section.heading);
      const count = node("span", "section-count", String(section.chunks.length));
      sectionButton.append(arrow, sectionLabel, count);
      const chunkList = node("div", "chunk-list", "");
      chunkList.classList.add("hidden");
      sectionButton.addEventListener("click", () => {
        const expanded = sectionButton.getAttribute("aria-expanded") === "true";
        sectionButton.setAttribute("aria-expanded", String(!expanded));
        chunkList.classList.toggle("hidden", expanded);
      });
      for (const chunk of section.chunks) {
        const chunkButton = node("button", "chunk-button");
        chunkButton.type = "button";
        const preview = chunk.preview.replace(/\s+/g, " ").trim();
        chunkButton.append(node("span", "section-label", preview || "Open passage"), node("span", "chunk-pages", `p. ${chunk.pages.join(", ")}`));
        chunkButton.addEventListener("click", () => openChunk(chunk.chunk_id));
        chunkList.append(chunkButton);
      }
      item.append(sectionButton, chunkList);
      doc.append(item);
    }
    tree.append(doc);
  }
  if (!visibleDocs) tree.append(node("p", "muted", "No matching sections."));
}

function renderResult(hit, index = null) {
  const card = node("article", "result-card");
  const top = node("div", "result-top");
  const headingGroup = node("div", "");
  const sectionName = hit.provision_id
    ? `${hit.document_type === "act" ? "Section" : "Rule"} ${hit.provision_id}`
    : "Source passage";
  headingGroup.append(node("div", "source-kicker", `${hit.title || hit.filename} · ${sectionName}`));
  headingGroup.append(node("h3", "", hit.provision_heading || sectionName));
  headingGroup.append(node("div", "citation", hit.citation || "Citation is not available"));
  top.append(headingGroup);
  if (index !== null) top.append(node("span", "count-badge", `#${index + 1}`));
  const text = node("p", "result-text", hit.text);
  const footer = node("div", "result-footer");
  footer.append(node("span", "score-label", hit.citation_verified === false ? "Citation needs review" : "Source passage · citation verified"));
  const pinButton = node("button", "pin-button", state.activeThreadId ? "＋ Pin to thread" : "＋ Select a thread to pin");
  pinButton.type = "button";
  pinButton.disabled = !state.activeThreadId;
  pinButton.addEventListener("click", async () => {
    if (!state.activeThreadId) return toast("Create or select a research thread first.");
    try {
      await api(`/api/threads/${state.activeThreadId}/pins`, {
        method: "POST",
        body: JSON.stringify({ chunk_id: hit.chunk_id, note: "" }),
      });
      await loadThread(state.activeThreadId);
      toast("Passage pinned to your thread.");
    } catch (error) { showError(error); }
  });
  footer.append(pinButton);
  card.append(top, text, footer);
  return card;
}

async function runSearch(query) {
  const results = $("#results");
  results.replaceChildren(node("p", "muted", "Searching the indexed sources…"));
  $("#result-title").textContent = `Results for “${query}”`;
  try {
    const data = await api("/search", { method: "POST", body: JSON.stringify({ query, top_k: 8 }) });
    results.replaceChildren();
    $("#result-count").textContent = `${data.count} passages`;
    if (!data.results.length) {
      results.append(node("div", "empty-state", "No passages matched this search."));
      return;
    }
    data.results.forEach((hit, index) => results.append(renderResult(hit, index)));
  } catch (error) {
    results.replaceChildren(node("p", "muted", error.message));
    $("#result-count").textContent = "";
  }
}

async function openChunk(chunkId) {
  const results = $("#results");
  results.replaceChildren(node("p", "muted", "Opening source passage…"));
  try {
    const passage = await api(`/api/library/chunks/${chunkId}`);
    passage.document_type = state.documents.find((item) => item.document_id === passage.document_id)?.document_type;
    $("#result-title").textContent = passage.provision_id
      ? `${passage.document_type === "act" ? "Section" : "Rule"} ${passage.provision_id}`
      : "Source passage";
    $("#result-count").textContent = passage.pdf_pages.map((page) => `PDF p. ${page}`).join(", ");
    results.replaceChildren(renderResult({ ...passage, citation_verified: true }));
  } catch (error) { results.replaceChildren(node("p", "muted", error.message)); }
}

function renderThreads() {
  const select = $("#thread-select");
  select.replaceChildren(new Option("No thread selected", ""));
  for (const thread of state.threads) select.add(new Option(thread.title, String(thread.id)));
  if (state.activeThreadId && state.threads.some((thread) => thread.id === state.activeThreadId)) {
    select.value = String(state.activeThreadId);
  } else {
    state.activeThreadId = null;
    select.value = "";
  }
  const hasThread = Boolean(state.activeThreadId);
  $("#thread-editor").classList.toggle("hidden", !hasThread);
  $("#no-thread").classList.toggle("hidden", hasThread);
  document.querySelectorAll(".pin-button").forEach((button) => {
    button.disabled = !hasThread;
    button.textContent = hasThread ? "＋ Pin to thread" : "＋ Select a thread to pin";
  });
}

async function loadThreads() {
  const data = await api("/api/threads");
  state.threads = data.threads;
  if (!state.activeThreadId && state.threads.length) {
    const remembered = Number(localStorage.getItem("cehpoint-active-thread"));
    state.activeThreadId = state.threads.some((thread) => thread.id === remembered) ? remembered : state.threads[0].id;
  }
  renderThreads();
  if (state.activeThreadId) await loadThread(state.activeThreadId);
}

async function loadThread(threadId) {
  if (!threadId) return;
  const thread = await api(`/api/threads/${threadId}`);
  state.activeThreadId = thread.id;
  localStorage.setItem("cehpoint-active-thread", String(thread.id));
  $("#thread-select").value = String(thread.id);
  $("#thread-title").value = thread.title;
  $("#thread-question").value = thread.question;
  $("#thread-notes").value = thread.notes;
  $("#print-thread").href = `/threads/${thread.id}/print`;
  $("#pin-count").textContent = String(thread.pins.length);
  const list = $("#pinned-passages");
  list.replaceChildren();
  if (!thread.pins.length) list.append(node("p", "muted small", "Pin source passages to keep them with this research."));
  for (const pin of thread.pins) {
    const card = node("article", "pinned-card");
    const label = pin.provision_id ? `Section ${pin.provision_id}` : "Source passage";
    card.append(node("h4", "", label), node("p", "", `${pin.filename} · ${pin.citation}`));
    const remove = node("button", "remove-pin", "Remove pin");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      try {
        await api(`/api/threads/${thread.id}/pins/${pin.chunk_id}`, { method: "DELETE" });
        await loadThread(thread.id);
        toast("Passage removed from thread.");
      } catch (error) { showError(error); }
    });
    card.append(remove);
    list.append(card);
  }
  renderThreads();
}

async function createThread() {
  const currentQuestion = $("#query").value.trim();
  const suggestion = currentQuestion ? currentQuestion.slice(0, 80) : "New research thread";
  const title = window.prompt("Name this research thread", suggestion);
  if (!title || !title.trim()) return;
  try {
    const thread = await api("/api/threads", {
      method: "POST",
      body: JSON.stringify({ title: title.trim(), question: currentQuestion, notes: "" }),
    });
    state.activeThreadId = thread.id;
    await loadThreads();
    toast("Research thread created.");
  } catch (error) { showError(error); }
}

async function saveThread() {
  if (!state.activeThreadId) return;
  try {
    await api(`/api/threads/${state.activeThreadId}`, {
      method: "PATCH",
      body: JSON.stringify({
        title: $("#thread-title").value,
        question: $("#thread-question").value,
        notes: $("#thread-notes").value,
      }),
    });
    await loadThreads();
    toast("Thread saved.");
  } catch (error) { showError(error); }
}

async function initialize() {
  $("#search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = $("#query").value.trim();
    if (query.length >= 3) runSearch(query);
  });
  $("#tree-filter").addEventListener("input", (event) => renderTree(event.target.value));
  $("#thread-select").addEventListener("change", async (event) => {
    state.activeThreadId = event.target.value ? Number(event.target.value) : null;
    if (state.activeThreadId) await loadThread(state.activeThreadId);
    else { localStorage.removeItem("cehpoint-active-thread"); renderThreads(); }
  });
  $("#new-thread").addEventListener("click", createThread);
  $("#create-first-thread").addEventListener("click", createThread);
  $("#save-thread").addEventListener("click", saveThread);
  $("#logout").addEventListener("click", async () => {
    try {
      await api("/api/logout", { method: "POST" });
      localStorage.removeItem("cehpoint-active-thread");
      window.location.assign("/login");
    } catch (error) { showError(error); }
  });
  try {
    const [library] = await Promise.all([api("/api/library/tree"), loadThreads()]);
    state.documents = library.documents;
    $("#source-count").textContent = String(state.documents.length);
    renderTree();
  } catch (error) {
    $("#library-tree").replaceChildren(node("p", "muted", error.message));
  }
}

document.addEventListener("DOMContentLoaded", initialize);
