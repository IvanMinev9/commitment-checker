// Commitment Checker screen. Everything shown here comes from POST /api/check;
// "verified", "missing" and "flags" are decided by the server's code, not here.

const $ = (id) => document.getElementById(id);
const textarea = $("transcript");
const runButton = $("run");
const status = $("status");
let lastResult = null;

// --- setup -----------------------------------------------------------------------

async function init() {
  try {
    const info = await (await fetch("/api/info")).json();
    $("engine").textContent = `Model: ${info.model} via ${info.backend === "cli" ? "Claude Code" : "Anthropic API"}`;
    for (const name of info.samples) {
      const b = el("button", { type: "button", class: "chip" }, `Sample ${name}`);
      b.addEventListener("click", () => loadSample(name));
      $("sample-buttons").append(b);
    }
  } catch {
    $("engine").textContent = "Could not reach the server.";
  }
}

async function loadSample(name) {
  const response = await fetch(`/api/samples/${name}`);
  textarea.value = await response.text();
  say(`Sample ${name} loaded. Run the check when ready.`);
  textarea.focus();
}

// --- run the check ------------------------------------------------------------------

async function runCheck() {
  if (!textarea.value.trim()) {
    say("Paste a transcript first, or load a sample.", true);
    textarea.focus();
    return;
  }
  runButton.disabled = true;
  runButton.textContent = "Checking…";
  $("results").setAttribute("aria-busy", "true");
  say("Reading the transcript. This takes about 10–20 seconds.");

  try {
    const response = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript: textarea.value }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(errorText(body));
    lastResult = body;
    render(body);
    say(`Done in ${body.seconds} seconds.`);
    $("summary").focus();
  } catch (e) {
    say(`Check failed: ${e.message}`, true);
  } finally {
    runButton.disabled = false;
    runButton.textContent = "Run check";
    $("results").removeAttribute("aria-busy");
  }
}

function errorText(body) {
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(" ");
  return "Unknown error.";
}

// --- render -----------------------------------------------------------------------------

function render(result) {
  const list = result.commitments;
  const total = list.length;
  $("results").hidden = false;
  $("summary").textContent = total
    ? `${result.complete_count} of ${total} commitment${total === 1 ? "" : "s"} complete`
    : "No commitments found";
  $("meeting").textContent = [result.meeting, result.date].filter(Boolean).join(" · ");

  const noOwner = list.filter((c) => c.missing.includes("owner")).length;
  const noReview = list.filter((c) => c.missing.includes("review date")).length;
  const unverified = list.filter((c) => !c.verified).length;
  $("breakdown").textContent = total
    ? `${noOwner} missing an owner · ${noReview} missing a review date · ${unverified} unverified`
    : "";
  $("copy").hidden = total === 0;
  $("copy-status").textContent = "";

  $("cards").replaceChildren(...list.map(card));
  $("turns").replaceChildren(...result.turns.map((t, i) =>
    el("li", { id: `turn-${i}`, class: "turn", tabindex: "-1" },
      el("span", { class: "turn-time" }, t.time),
      el("span", { class: "turn-speaker" }, t.speaker),
      el("span", { class: "turn-text" }, t.text))));
}

function card(c, index) {
  const state = !c.verified ? "unverified" : c.complete ? "complete" : "incomplete";
  const label = {
    complete: "Complete",
    incomplete: `Incomplete: missing ${c.missing.join(" and ")}`,
    unverified: "Unverified: check this one against the transcript",
  }[state];

  const titleId = `card-${index}-title`;
  const parts = el("dl", { class: "parts" },
    el("dt", {}, "Owner"),
    c.owner ? el("dd", {}, c.owner) : el("dd", { class: "missing" }, "Missing: nobody took it"),
    el("dt", {}, "Review"),
    c.review ? el("dd", {}, c.review) : el("dd", { class: "missing" }, "Missing: no day or meeting to review it"));

  const notes = [
    ...c.problems.map((p) => el("li", { class: "problem" }, `Unverified: ${p}`)),
    ...c.flags.map((f) => el("li", { class: "flag" }, `Note: ${f}`)),
  ];

  const quote = el("figure", { class: "quote" },
    el("blockquote", {}, c.quote),
    el("figcaption", {}, c.said_at ? `${c.said_by}, ${c.said_at}` : "Not found in the transcript"));

  const children = [
    el("p", { class: `state state-${state}` }, label),
    el("h3", { id: titleId }, c.result),
    parts,
  ];
  if (notes.length) children.push(el("ul", { class: "notes" }, ...notes));
  children.push(quote);
  if (c.said_at) {
    const show = el("button", { type: "button", class: "link" }, "Show in transcript");
    show.addEventListener("click", () => highlight(c));
    children.push(show);
  }

  const article = el("article", { class: `card card-${state}`, "aria-labelledby": titleId }, ...children);
  // clicking anywhere on the card (not on a button) also highlights the quote
  article.addEventListener("click", (e) => {
    if (c.said_at && !e.target.closest("button")) highlight(c);
  });
  return el("li", {}, article);
}

// --- highlight the quote in the transcript (nice-to-have) ------------------------------

const FOLD = { "‘": "'", "’": "'", "‚": "'", "‛": "'", "“": '"', "”": '"', "„": '"', "–": "-", "—": "-", "−": "-" };
const fold = (s) => s.replace(/[‘’‚‛“”„–—−]/g, (ch) => FOLD[ch]);  // 1:1, so indexes still line up

function highlight(c) {
  document.querySelectorAll(".turn.is-active").forEach((t) => {
    t.classList.remove("is-active");
    const text = t.querySelector(".turn-text");
    text.textContent = text.textContent;  // drops the old <mark>
  });
  const index = lastResult.turns.findIndex((t) => t.time === c.said_at && t.speaker === c.said_by
    && fold(t.text).includes(fold(c.quote).trim()));
  const turn = $(`turn-${index}`) || $(`turn-${lastResult.turns.findIndex((t) => t.time === c.said_at)}`);
  if (!turn) return;

  const text = turn.querySelector(".turn-text");
  const at = fold(text.textContent).indexOf(fold(c.quote).trim());
  if (at >= 0) {
    const raw = text.textContent;
    const end = at + c.quote.trim().length;
    text.replaceChildren(raw.slice(0, at), el("mark", {}, raw.slice(at, end)), raw.slice(end));
  }
  turn.classList.add("is-active");
  turn.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  // focus stays on the card, so a keyboard user keeps their place; the change is announced
  say(`Highlighted in the transcript: ${c.said_by}, ${c.said_at}.`);
}

// --- copy as a follow-up email (nice-to-have) ---------------------------------------------

function followUpEmail(result) {
  const lines = [
    `Subject: Follow-up: ${result.meeting || "our meeting"}${result.date ? ` (${result.date})` : ""}`,
    "",
    "Hello all,",
    "",
    `Here are the commitments from the meeting. ${result.complete_count} of ${result.commitments.length} have a result, an owner and a review date.`,
    "",
  ];
  result.commitments.forEach((c, i) => {
    lines.push(`${i + 1}. ${c.result}`);
    lines.push(`   Owner: ${c.owner || "MISSING: who owns this?"}`);
    lines.push(`   Review: ${c.review || "MISSING: when do we review it?"}`);
    if (!c.verified) lines.push("   (To confirm: I could not match this to the exact words said.)");
    lines.push("");
  });
  lines.push("Please reply with any missing owner or review date.");
  return lines.join("\n");
}

async function copyEmail() {
  const text = followUpEmail(lastResult);
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const scratch = el("textarea", { class: "visually-hidden" }, text);
    document.body.append(scratch);
    scratch.select();
    document.execCommand("copy");
    scratch.remove();
  }
  $("copy-status").textContent = "Copied. Paste it into your email.";
}

// --- helpers -------------------------------------------------------------------------------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...children);
  return node;
}

function say(message, isError = false) {
  status.textContent = message;
  status.classList.toggle("is-error", isError);
}

runButton.addEventListener("click", runCheck);
$("copy").addEventListener("click", copyEmail);
textarea.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    runCheck();
  }
});
init();
