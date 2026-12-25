"use strict";

const $ = (id) => document.getElementById(id);
const labels = {supported: "Supported", not_supported: "Not supported", uncertain: "Uncertain", contradicted: "Contradicted"};
let mode = "ask";
let reference = "";
let busy = false;

function showError(message = "") {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function setBusy(value) {
  busy = value;
  for (const id of ["refresh", "ask-mode", "check-mode", "query"]) $(id).disabled = value;
  $("policy-select").disabled = value || !$("policy-select").options.length;
  $("submit").disabled = value || !reference;
  document.querySelectorAll("#suggestions button").forEach((button) => { button.disabled = value || !reference; });
  $("results").setAttribute("aria-busy", String(value));
  $("submit").textContent = value ? "Please wait…" : mode === "ask" ? "Ask question ↗" : "Check answer ↗";
}

async function request(url, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(url, {...options, signal: controller.signal});
    const body = await response.json();
    if (!response.ok) {
      const detail = body.detail;
      throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((item) => item.msg).join(" ") : "The request failed. Please try again.");
    }
    return body;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("The request timed out. Please try again.");
    if (error instanceof TypeError) throw new Error("Cannot reach the server. Check that FastAPI is running.");
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

function resetResults() {
  $("result-content").hidden = true;
  $("empty-state").hidden = false;
  $("result-status").textContent = "READY WHEN YOU ARE";
  showError();
}

function updateCount() {
  $("character-count").textContent = `${$("query").value.length.toLocaleString()} / ${$("query").maxLength.toLocaleString()}`;
}

function suggestions() {
  $("suggestions").replaceChildren();
  const examples = mode === "ask" ? [
    ["Refunds", "What does the policy say about refunds?"],
    ["Customer support", "When is customer support available?"],
    ["Not in the policy", "Do I earn loyalty points?"],
  ] : [
    ["Supported example", reference.split(/\r?\n/).find((line) => line.trim()) || ""],
    ["Unsupported example", "Every purchase earns 100 loyalty points."],
    ["Mixed example", `${reference.split(/\r?\n/).find((line) => line.trim()) || ""}\nCustomer support is available on most weekdays.\nEvery purchase earns 100 loyalty points.`],
  ];
  for (const [label, value] of examples) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.disabled = busy || !reference;
    button.addEventListener("click", () => { $("query").value = value.slice(0, $("query").maxLength); updateCount(); resetResults(); $("query").focus(); });
    $("suggestions").append(button);
  }
}

async function loadDocument() {
  reference = "";
  $("policy-preview").textContent = "Loading document…";
  resetResults();
  try {
    const document = await request(`/api/v1/policies/${encodeURIComponent($("policy-select").value)}`);
    reference = document.reference;
    $("policy-preview").textContent = reference;
    $("policy-meta").textContent = `${reference.length.toLocaleString()} characters · Loaded from policies/`;
  } catch (error) {
    $("policy-preview").textContent = "This document could not be loaded.";
    $("policy-meta").textContent = "Choose another document or fix the file and refresh.";
    showError(error.message);
  }
  suggestions();
}

async function refreshPolicies() {
  setBusy(true);
  resetResults();
  const previous = $("policy-select").value;
  reference = "";
  try {
    const policies = await request("/api/v1/policies");
    $("policy-select").replaceChildren();
    for (const policy of policies) $("policy-select").add(new Option(policy.name, policy.id));
    if (policies.some((policy) => policy.id === previous)) $("policy-select").value = previous;
    if (policies.length) await loadDocument();
    else {
      $("policy-preview").textContent = "No policy documents yet. Add a .txt or .md file to the policies folder, then refresh.";
      $("policy-meta").textContent = "0 documents found";
      suggestions();
    }
  } catch (error) {
    $("policy-select").replaceChildren();
    $("policy-preview").textContent = "The policy library is unavailable.";
    $("policy-meta").textContent = "Refresh to try again.";
    showError(error.message);
  } finally { setBusy(false); }
}

function changeMode(next) {
  mode = next;
  const ask = mode === "ask";
  for (const name of ["ask", "check"]) {
    $(`${name}-mode`).classList.toggle("active", name === mode);
    $(`${name}-mode`).setAttribute("aria-pressed", String(name === mode));
  }
  $("composer-heading").textContent = ask ? "What would you like to know?" : "Is this answer backed by the policy?";
  $("mode-description").textContent = ask ? "The local assistant finds relevant policy sentences and shows its source." : "Paste any AI answer. Review each sentence against your selected document.";
  $("input-label").textContent = ask ? "Your question" : "Answer to check";
  $("query").value = "";
  $("query").maxLength = ask ? 2000 : 10000;
  $("query").placeholder = ask ? "For example, can I get a refund?" : "Paste an answer here, or try one of the examples below…";
  $("input-hint").textContent = ask ? "Each question is checked independently." : "Each sentence receives a verdict and evidence when available.";
  $("method-label").textContent = ask ? "Local, extractive assistant" : "Deterministic claim checker";
  updateCount(); suggestions(); resetResults(); setBusy(false);
}

function renderReport(report) {
  $("summary").replaceChildren();
  $("claims").replaceChildren();
  for (const [key, label] of Object.entries(labels)) {
    const item = document.createElement("div"); item.className = "summary-item";
    const count = document.createElement("strong"); count.textContent = report.summary[key] || 0;
    item.append(count, document.createTextNode(label)); $("summary").append(item);
  }
  for (const claim of report.claims) {
    const article = document.createElement("article"); article.className = "claim";
    const heading = document.createElement("div"); heading.className = "claim-heading";
    const title = document.createElement("h3"); title.textContent = claim.claim;
    const badge = document.createElement("span"); badge.className = `badge ${claim.verdict}`; badge.textContent = labels[claim.verdict];
    heading.append(title, badge); article.append(heading);
    if (claim.evidence) {
      const evidence = document.createElement("blockquote"); evidence.textContent = claim.evidence; article.append(evidence);
    }
    const reason = document.createElement("p"); reason.textContent = claim.reason; article.append(reason);
    $("claims").append(article);
  }
}

$("query-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy || !reference) return;
  const text = $("query").value.trim();
  if (!text) { showError("Please enter a question or an answer first."); return; }
  resetResults(); setBusy(true);
  $("result-status").textContent = mode === "ask" ? "READING THE POLICY…" : "CHECKING CLAIMS…";
  try {
    const ask = mode === "ask";
    const payload = {policy_id: $("policy-select").value, [ask ? "question" : "answer"]: text};
    const result = await request(ask ? "/api/v1/ask" : "/api/v1/check-policy", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
    $("empty-state").hidden = true;
    $("result-content").hidden = false;
    $("answer-section").hidden = !ask;
    $("source-label").textContent = `SOURCE / ${$("policy-select").value}`;
    $("answer-text").textContent = ask ? result.answer : "";
    renderReport(ask ? result.check : result);
    $("result-status").textContent = ask && !result.matched ? "NO POLICY MATCH" : "REVIEW COMPLETE";
    $("review-note").textContent = ask && !result.matched ? "No policy claims were returned or scored. Try another question or select a different policy." : "Supported means a direct text match, not proof that the answer fully addresses the question. Paraphrases, conditions, and missing facts can need human review.";
  } catch (error) { showError(error.message); $("result-status").textContent = "PLEASE TRY AGAIN"; }
  finally { setBusy(false); }
});

$("refresh").addEventListener("click", refreshPolicies);
$("policy-select").addEventListener("change", async () => { setBusy(true); await loadDocument(); setBusy(false); });
$("ask-mode").addEventListener("click", () => changeMode("ask"));
$("check-mode").addEventListener("click", () => changeMode("check"));
$("query").addEventListener("input", () => { updateCount(); resetResults(); });
refreshPolicies();
