// The desk: what support and the city manager see.
//   /desk                         empty, with the three demo cases as chips
//   /desk?case=2                  inputs of demo case 2 filled in, not run yet
//   /desk?rid=R27129&date=2026-06-20&run=1

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const CAUSE_OPTIONS = [
  ["rating", "Rating fell below 4.5"], ["price", "Prices raised relative to the category"], ["delivery", "Delivery time grew"],
  ["promo", "Promotion ended"], ["competitor", "New competitor nearby"], ["season", "Season or weather"], ["none", "No explanation found"],
];
const CAUSE_LABEL = Object.fromEntries(CAUSE_OPTIONS);
const OUTCOME_SHORT = { rating: "Rating", price: "Prices", delivery: "Delivery time", promo: "Promotion", competitor: "New places", season: "Whole city", none: "None of these" };
const pct = (v) => `${Math.round(v * 100)}%`;
let current = null;
let selectedCase = null;

// ------------------------------------------------------------------ card tab

function leftColumn(card) {
  const r = card.restaurant, d = card.drop, hst = card.history;
  const col = $("col-left");
  col.replaceChildren(
    h("div", { class: "col-title" }, h("span", { class: "label" }, "Restaurant"), h("span", { class: "step" }, r.id)),
    h("div", { class: "rest-name" }, r.name),
    h("div", { class: "rest-meta" }, `${r.city} · ${r.category || "no category"} · ${r.size_band} partner`));
  if (d) {
    col.append(h("div", { class: "chart", id: "chart" },
      ordersChart(card.series, d.since, { w: 260, h: 92, bars: true, bar: "#d6dbd1", line: "#0e3b2e", mark: "#d4472a", levels: true }),
      h("div", { class: "chart-cap" },
        h("span", {}, "Orders a day, 16 weeks"),
        h("span", {}, h("b", {}, `${d.week_before} → ${d.week_now}`), " a week"))));
  }
  if (hst) {
    const hidden = h("b", { class: "answer" }, hst.cause_name);
    const row = h("div", { class: "then-row hidden-answer", id: "answer-row" },
      h("span", {}, `City manager ${hst.city_manager} answered after ${hst.days_to_answer} days`, hst.minutes ? `, ${Math.round(hst.minutes)} min of work: ` : ": ", hidden));
    col.append(
      h("div", { class: "ticket", id: "ticket" },
        h("div", { class: "label" }, `Ticket ${hst.ticket_id} · what the owner wrote`),
        h("p", {}, hst.text)),
      h("div", { class: "then" },
        h("div", { class: "label" }, "What happened without the card"),
        h("div", { class: "then-row" }, h("span", {}, "First reply: ", h("b", {}, "the macro"), " that lists six factors")),
        h("div", { class: "then-row" }, h("span", {}, "Owner wrote again, ticket ", h("b", {}, "escalated"))),
        row));
  } else {
    col.append(h("div", { class: "then" }, h("div", { class: "label" }, "No ticket on this date"),
      h("div", { class: "then-row" }, h("span", {}, "The card is built from the data up to the day before."))));
  }
}

function reveal(card) {
  const hst = card.history;
  $("answer-row").classList.remove("hidden-answer");
  const box = $("agree");
  if (card.status === "one_reason") {
    const same = card.cause === hst.cause;
    box.className = `agree show ${same ? "yes" : "no"}`;
    box.replaceChildren(same
      ? h("span", {}, h("b", {}, "Same reason as the city manager. "), `The owner waited ${hst.days_to_answer} days for it.`)
      : h("span", {}, h("b", {}, "The card is wrong here. "), `The city manager found: ${hst.cause_name.toLowerCase()}.`));
  } else {
    const listed = (card.fired || []).includes(hst.cause);
    box.className = `agree show ${listed ? "yes" : "no"}`;
    box.replaceChildren(h("span", {}, h("b", {}, "The card named no single reason. "),
      listed ? `The city manager's reason (${hst.cause_name.toLowerCase()}) is on its list.` : `The city manager found: ${hst.cause_name.toLowerCase()}.`));
  }
}

function midColumn(card) {
  const col = $("col-mid");
  if (!card.checks) {
    col.replaceChildren(h("div", { class: "col-title" }, h("span", { class: "label" }, "Card")),
      h("div", { class: "box" }, h("div", { class: "verdict" }, card.headline, h("small", {}, card.sentences[0].text))));
    return;
  }
  const checks = h("div", { class: "checks", id: "checks" },
    card.checks.map((c) => h("div", { class: "check" + (c.fired ? " fired" : "") + (c.cause === card.cause ? " main" : ""), id: `check-${c.cause}`, title: `Fires when: ${c.rule}` },
      h("span", { class: "mark" }),
      h("span", { class: "name" }, c.name),
      h("span", { class: "ba" }, c.before, h("i", {}, "→"), c.after, c.unit ? " " + c.unit : ""),
      h("span", { class: "detail" }, c.detail))));

  const conf = Object.entries(card.confidence).sort((a, b) => b[1] - a[1]).slice(0, 4);
  const topP = conf[0][1];
  let verdict;
  if (card.status === "one_reason") {
    verdict = h("div", { class: "verdict", id: "verdict" }, `One reason: ${card.headline.toLowerCase()}`,
      h("small", {}, `${pct(topP)} of the points, the bar is ${pct(card.threshold)}, and its check fired. The card names it.`));
  } else if (card.status === "several_changes") {
    verdict = h("div", { class: "verdict", id: "verdict" }, "No single reason",
      h("small", {}, `The strongest has ${pct(topP)} of the points, under the ${pct(card.threshold)} bar. The card lists the changes and does not pick.`));
  } else {
    verdict = h("div", { class: "verdict", id: "verdict" }, "Nothing stands out",
      h("small", {}, "No check fired strongly enough. The card says so and offers the city manager."));
  }
  const bars = h("div", { class: "bars" }, conf.map(([k, v], i) => h("div", { class: "bar-row" + (i === 0 ? " top" : "") },
    h("span", {}, OUTCOME_SHORT[k]),
    h("span", { class: "track" }, h("span", { class: "fill", "data-w": Math.max(1, v * 100) }), h("span", { class: "thr", style: `left:${card.threshold * 100}%` })),
    h("span", { class: "p" }, pct(v)))));

  const rec = card.reconciliation;
  const months = rec.months.map((m) => h("div", { class: "m" },
    h("span", {}, new Date(m.month + "-01T00:00:00").toLocaleString("en-GB", { month: "short", year: "numeric" })),
    h("span", { class: m.orders_match ? "ok" : "bad" }, `${m.orders_daily.toLocaleString("en-US")} ${m.orders_match ? "=" : "≠"} ${m.orders_statement.toLocaleString("en-US")}`)));
  const salesNote = rec.show_sales ? h("div", { class: "thr-note ok" }, "Sales match to the cent.")
    : h("div", { class: "thr-note bad" }, "Sales differ in a month: the card shows orders only.");

  col.replaceChildren(
    h("div", { class: "col-title" }, h("span", { class: "label" }, "Six checks, the same ones a city manager runs"), h("span", { class: "step" }, `${card.checks.filter((c) => c.fired).length} of 6 fired`)),
    checks,
    h("div", { class: "decision", id: "decision", style: "opacity:0" },
      h("div", { class: "box" }, h("div", { class: "label" }, "Decision"), verdict, bars,
        h("div", { class: "thr-note" }, `Line at ${pct(card.threshold)}: set on past cases before the test set was opened.`)),
      h("div", { class: "box", id: "statements" }, h("div", { class: "label" }, "Orders vs payout statements"), h("div", { class: "match-list" }, months), salesNote)),
    h("div", { class: "agree", id: "agree" },
      card.history ? h("button", { class: "reveal", id: "reveal", onclick: () => reveal(card) }, "Compare with what the city manager found") : null));

  // the checks arrive one by one, then the decision
  col.querySelectorAll(".check").forEach((row, i) => setTimeout(() => row.classList.add("show"), 140 + i * 170));
  setTimeout(() => {
    const dec = $("decision");
    dec.style.transition = "opacity 0.3s";
    dec.style.opacity = 1;
    dec.querySelectorAll(".fill").forEach((f) => (f.style.width = f.dataset.w + "%"));
    if (card.history) $("agree").classList.add("ask");
  }, 140 + 6 * 170 + 120);
}

function rightColumn(card) {
  const src = `/owner?rid=${card.restaurant.id}&date=${card.as_of}&embed=1`;
  $("col-right").replaceChildren(
    h("div", { class: "col-title" }, h("span", { class: "label" }, "What the owner gets"), h("span", { class: "step" }, card.template_version.split(" ")[0])),
    h("div", { class: "preview-wrap" }, h("div", { class: "preview" }, h("div", { class: "preview-inner" }, h("iframe", { src, id: "preview", title: "Owner card" })))),
    h("div", { class: "preview-note" }, h("a", { href: `/owner?rid=${card.restaurant.id}&date=${card.as_of}&push=1`, target: "_blank", style: "color:inherit" }, "Open full size")));
}

async function build() {
  const rid = $("rid").value, day = $("day").value.trim();
  $("resolved").replaceChildren();
  try {
    const card = await api(`/api/card?rid=${encodeURIComponent(rid)}&date=${encodeURIComponent(day)}`);
    current = card;
    $("resolved").replaceChildren(
      card.typed.trim() !== card.restaurant.id || card.typed !== card.typed.trim()
        ? h("span", {}, "read as", h("b", {}, card.restaurant.id))
        : h("span", {}, "found", h("b", {}, card.restaurant.name)));
    leftColumn(card); midColumn(card); rightColumn(card);
  } catch (err) {
    $("resolved").replaceChildren(h("span", { class: "bad" }, err.message));
  }
}

// ------------------------------------------------------------ city manager tab

function caseDetail(c) {
  const card = c.card;
  const said = card.status === "one_reason" ? card.headline : card.headline;
  const main = h("div", { class: "cm-main", id: "cm-main" },
    h("div", { class: "cm-head" },
      h("div", {}, h("div", { class: "rest-name" }, c.restaurant_name), h("div", { class: "rest-meta" }, `${c.city} · ${c.restaurant_id} · case ${c.id} · opened ${c.opened_at} UTC`)),
      c.status === "open" ? h("span", { class: "pill p-open" }, "Waiting for you")
        : c.agrees === 1 ? h("span", { class: "pill p-yes" }, "Card agreed") : c.agrees === 0 ? h("span", { class: "pill p-no" }, "Card was wrong") : h("span", { class: "pill" }, "Answered")),
    h("div", { class: "cm-said" },
      h("div", { class: "box" }, h("div", { class: "label" }, "The card said"), h("div", { class: "big" }, said), h("p", {}, card.sentences[0].text)),
      h("div", { class: "box" }, h("div", { class: "label" }, "Why it is here"), h("div", { class: "big" }, c.reason.startsWith("owner says") ? "“This isn’t it”" : "Owner asked for you"),
        h("p", {}, `The ${card.drop ? card.drop.change_text + " drop since " + card.drop.since_text : "drop"} and all six checks are attached, so nothing has to be looked up again.`))));
  if (card.checks) {
    main.append(h("div", { class: "cm-checks checks" }, card.checks.map((k) => h("div", { class: "check" + (k.fired ? " fired" : "") + (k.cause === card.cause ? " main" : "") },
      h("span", { class: "mark" }), h("span", { class: "name" }, k.name),
      h("span", { class: "ba" }, k.before, h("i", {}, "→"), k.after, k.unit ? " " + k.unit : ""), h("span", { class: "detail" }, k.detail)))));
  }
  if (c.status === "open") {
    const sel = h("select", { id: "cm-cause" }, h("option", { value: "" }, "What did you find?"), CAUSE_OPTIONS.map(([v, t]) => h("option", { value: v }, t)));
    const note = h("input", { id: "cm-note", placeholder: "Note for the owner and the log", autocomplete: "off" });
    main.append(h("div", { class: "cm-form" },
      h("label", { class: "field" }, h("span", { class: "label" }, "Your finding"), sel),
      h("label", { class: "field" }, h("span", { class: "label" }, "Note"), note),
      h("button", { class: "go", id: "cm-send", onclick: async () => {
        if (!sel.value) { sel.focus(); return; }
        await api("/api/resolve", { case_id: c.id, cause: sel.value, note: note.value });
        await loadCases();
      } }, "Send answer")));
  } else {
    main.append(h("div", { class: "agree show " + (c.agrees === 0 ? "no" : "yes"), style: "margin-top:14px" },
      h("b", {}, `City manager: ${CAUSE_LABEL[c.manager_cause]}. `), c.manager_note || "",
      c.agrees === 0 ? " Logged as a disagreement: it counts against the 80% bar in the weekly audit." : ""));
  }
  return main;
}

let casesDrawn = "";
async function loadCases() {
  const cases = await api("/api/cases");
  const open = cases.filter((c) => c.status === "open").length;
  $("cm-count").hidden = open === 0;
  $("cm-count").textContent = open;
  if (!$("pane-cm").classList.contains("on")) return cases;
  if (!selectedCase || !cases.some((c) => c.id === selectedCase)) selectedCase = cases.length ? cases[0].id : null;
  // The queue is polled every 1.5 s. Redraw only when something changed,
  // or a half-written answer would be wiped under the city manager's hands.
  const drawn = JSON.stringify([selectedCase, cases.map((c) => [c.id, c.status, c.agrees])]);
  if (drawn === casesDrawn) return cases;
  casesDrawn = drawn;
  if (!cases.length) {
    $("pane-cm").replaceChildren(h("div", { class: "empty" }, "No cards have been handed over yet. A card arrives here when an owner taps “This isn’t it” or asks for the city manager."));
    return cases;
  }
  const list = h("div", {}, h("div", { class: "col-title" }, h("span", { class: "label" }, "Handed over by the card"), h("span", { class: "step" }, `${open} open`)),
    cases.map((c) => h("div", { class: "case" + (c.id === selectedCase ? " on" : ""), id: `case-${c.id}`, onclick: () => { selectedCase = c.id; loadCases(); } },
      h("div", { class: "top" }, h("span", { class: "nm" }, c.restaurant_name), h("span", { class: "no" }, `#${c.id}`)),
      h("div", { class: "why" }, c.reason.charAt(0).toUpperCase() + c.reason.slice(1)),
      h("div", { style: "margin-top:7px" }, c.status === "open" ? h("span", { class: "pill p-open" }, "Open")
        : c.agrees === 0 ? h("span", { class: "pill p-no" }, "Card was wrong") : c.agrees === 1 ? h("span", { class: "pill p-yes" }, "Card agreed") : h("span", { class: "pill" }, "Answered")))));
  $("pane-cm").replaceChildren(h("div", { class: "cm" }, list, caseDetail(cases.find((c) => c.id === selectedCase))));
  return cases;
}

// --------------------------------------------------------------------- log tab

const EVENT = { card_built: "Card built", owner_feedback: "Owner feedback", handed_to_city_manager: "Handed to city manager", city_manager_answer: "City manager answer" };
function detailText(e) {
  const d = e.detail;
  if (e.event === "card_built") return d.status === "one_reason" ? `One reason: ${OUTCOME_SHORT[d.cause].toLowerCase()}` : d.status.replace(/_/g, " ");
  if (e.event === "owner_feedback") return { makes_sense: "“Makes sense”", not_it: "“This isn’t it”", ask_manager: "Asked for the city manager" }[d.verdict];
  if (e.event === "handed_to_city_manager") return `Case ${d.case} opened, card attached, owner told`;
  if (e.event === "city_manager_answer") {
    const verdict = d.agrees === 0 ? `DISAGREES with the card (${OUTCOME_SHORT[d.card_cause].toLowerCase()})` : d.agrees === 1 ? "agrees with the card" : "card had named no reason";
    return `${CAUSE_LABEL[d.manager_cause]} · ${verdict}${d.note ? " · " + d.note : ""}`;
  }
  return JSON.stringify(d);
}
let lastLogId = 0;
async function loadLog() {
  if (!$("pane-log").classList.contains("on")) return;
  const [rows, a] = await Promise.all([api("/api/log"), api("/api/audit")]);
  const box = (label, n) => h("div", { class: "box" }, h("div", { class: "label" }, label), h("div", { class: "n" }, n));
  $("pane-log").replaceChildren(
    h("div", { class: "audit" },
      box("Owners: makes sense", a.owner_makes_sense), box("Owners: this isn’t it", a.owner_not_it),
      box("Named cards re-checked by a city manager", a.manager_checked), box("of them, card agreed", `${a.manager_agreed} of ${a.manager_checked}`)),
    h("table", { class: "log", id: "log-table" },
      h("thead", {}, h("tr", {}, h("th", {}, "Time, UTC"), h("th", {}, "Event"), h("th", {}, "Card"), h("th", {}, "What was recorded"))),
      h("tbody", {}, rows.map((e) => h("tr", { class: e.id > lastLogId && lastLogId ? "new" : "" },
        h("td", { class: "t" }, e.at.slice(11)), h("td", { class: "ev" }, EVENT[e.event] || e.event), h("td", { class: "id" }, e.card_id || ""), h("td", {}, detailText(e)))))));
  lastLogId = rows.length ? rows[0].id : 0;
}

// ----------------------------------------------------------------------- shell

function showTab(name) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("on", t.dataset.tab === name));
  $("work").classList.toggle("off", name !== "card");
  $("inputbar").style.display = name === "card" ? "" : "none";
  $("pane-cm").classList.toggle("on", name === "cm");
  $("pane-log").classList.toggle("on", name === "log");
  if (name === "cm") loadCases();
  if (name === "log") loadLog();
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));
$("go").addEventListener("click", build);
["rid", "day"].forEach((id) => $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") build(); }));

(async () => {
  const demo = await api("/api/demo");
  demo.cases.forEach((c) => {
    $("chips").append(h("button", { class: "chip", id: `chip-${c.n}`, title: c.what_to_expect, onclick: () => {
      $("rid").value = c.typed_as || c.restaurant_id; $("day").value = c.date;
      document.querySelectorAll(".chip").forEach((x) => x.classList.remove("on"));
      $(`chip-${c.n}`).classList.add("on");
    } }, h("span", { class: "k" }, c.n), c.kind));
  });
  const pick = demo.cases.find((c) => String(c.n) === params.get("case"));
  if (pick) $(`chip-${pick.n}`).click();
  if (params.get("rid")) { $("rid").value = params.get("rid"); $("day").value = params.get("date") || ""; }
  if (params.get("run") === "1") build();
  if (params.get("tab")) showTab(params.get("tab"));
  loadCases();
  setInterval(() => { loadCases().catch(() => {}); }, 1500);
})();
