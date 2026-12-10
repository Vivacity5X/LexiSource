"use strict";

const $ = (selector) => document.querySelector(selector);
const percent = (value) => `${(Number(value || 0) * 100).toFixed(1)}%`;

function cell(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function metricCard(label, value, detail, tone = "") {
  const article = document.createElement("article");
  article.className = `metric-card ${tone}`.trim();
  const name = cell("p", label);
  name.className = "metric-label";
  const number = cell("strong", value);
  number.className = "metric-value";
  const description = cell("span", detail);
  description.className = "metric-detail";
  article.append(name, number, description);
  return article;
}

function formatProvision(row) {
  if (!row.expected_provision) return "No expected section (unsupported)";
  return `${row.expected_provision} · ${row.expected_source} · PDF p. ${row.expected_pages.join(", ")}`;
}

function renderQuestions(report) {
  const body = $("#question-rows");
  body.replaceChildren();
  const threshold = report.metrics.calibration_only_semantic_threshold.threshold;
  for (const row of report.questions) {
    const tr = document.createElement("tr");
    const questionCell = document.createElement("td");
    questionCell.append(cell("strong", row.id), cell("span", row.question || ""));
    questionCell.className = "question-cell";
    const targetCell = cell("td", formatProvision(row));
    const topHit = row.hits?.[0];
    const topCell = cell("td", topHit
      ? `${topHit.document_id} · ${topHit.provision_id ? `Section/Rule ${topHit.provision_id}` : "Unlabelled passage"} · PDF p. ${topHit.pdf_pages.join(", ")}`
      : "No result");
    const refused = row.top_semantic_score < threshold;
    const decisionCell = cell("td", refused ? "Refused" : "Answer allowed by threshold");
    decisionCell.className = refused ? "decision-refused" : "decision-accepted";
    tr.append(questionCell, targetCell, topCell, decisionCell);
    body.append(tr);
  }
}

async function loadEvaluation() {
  const status = $("#evaluation-status");
  status.textContent = "Loading evaluation data…";
  status.className = "evaluation-status";
  $("#metric-grid").classList.add("hidden");
  $("#evaluation-details").classList.add("hidden");
  try {
    const response = await fetch("/api/evaluation/report", { headers: { Accept: "application/json" } });
    if (!response.ok) {
      const problem = await response.json();
      throw new Error(problem.detail || `Evaluation request failed (${response.status})`);
    }
    const report = await response.json();
    const metrics = report.metrics;
    const counts = metrics.refusal_counts;
    const cards = [
      metricCard("Exact citation accuracy · top 1", percent(metrics.citation_accuracy_at_1), "Expected source + section + PDF page"),
      metricCard("Exact citation accuracy · top 3", percent(metrics.citation_accuracy_at_3), "Expected citation appears in the first three results"),
      metricCard("Unsupported questions refused", percent(metrics.unsupported_refusal_rate), `${counts.unsupported_refused} of ${counts.unsupported_total} unsupported queries`, "metric-positive"),
      metricCard("Answerable questions refused", percent(metrics.supported_false_refusal_rate), `${counts.supported_refused} of ${counts.supported_total} supported queries`, "metric-caution"),
      metricCard("Overall refusal rate", percent(metrics.overall_refusal_rate), `${counts.all_refused} of ${counts.supported_total + counts.unsupported_total} questions`),
      metricCard("Provision accuracy · top 3", percent(metrics.provision_accuracy_at_3), "Expected section or rule appears in the first three results"),
    ];
    $("#metric-grid").replaceChildren(...cards);
    $("#dataset-count").textContent = `${metrics.answerable_questions + metrics.unsupported_questions} questions`;
    $("#evaluation-caveat").textContent = `${metrics.threshold_caveat} The refusal threshold is a similarity score, not a probability.`;
    renderQuestions(report);
    status.textContent = `Evaluation loaded · ${metrics.answerable_questions} answerable and ${metrics.unsupported_questions} unsupported questions`;
    status.className = "evaluation-status evaluation-success";
    $("#metric-grid").classList.remove("hidden");
    $("#evaluation-details").classList.remove("hidden");
  } catch (error) {
    status.textContent = error.message;
    status.className = "evaluation-status evaluation-error";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  $("#refresh-evaluation").addEventListener("click", loadEvaluation);
  $("#logout").addEventListener("click", async () => {
    await fetch("/api/logout", { method: "POST" });
    window.location.assign("/login");
  });
  loadEvaluation();
});
