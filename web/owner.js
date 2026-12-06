// The card as the restaurant owner sees it.
//   /owner?rid=R27129&date=2026-06-20          the card
//   /owner?rid=...&date=...&push=1             starts with the push message; tap it to open the card
//   &embed=1                                   inside the desk preview (asks the API quietly)

const params = new URLSearchParams(location.search);
const phone = document.getElementById("phone");
const embed = params.get("embed") === "1";

function topBar(card) {  // not `top`: window.top is taken
  return h("div", { class: "phone-top" },
    h("div", { class: "brand" }, "delivo", h("i", {}, "."), " partner"),
    h("div", { class: "who" }, card.restaurant.name, h("br"), card.restaurant.city));
}

function hero(card) {
  const d = card.drop;
  const first = card.series[0].date, last = card.series[card.series.length - 1].date;
  return h("div", { class: "hero" },
    h("div", { class: "label" }, `Your orders since ${d.since_text}`),
    h("div", { class: "hero-row" },
      h("div", { class: "hero-figure", id: "figure" }, d.change_text),
      h("div", { class: "hero-sub" }, "a usual week ", h("b", {}, d.week_before), h("br"), "now ", h("b", {}, d.week_now), " a week")),
    h("div", { class: "spark" }, ordersChart(card.series, d.since)),
    h("div", { class: "spark-cap" }, h("span", {}, shortDate(first)), h("span", {}, `drop began ${d.since_text}`), h("span", {}, shortDate(last))));
}

function reason(card) {
  if (card.status === "one_reason") {
    return h("div", { class: "sheet fade-in", id: "reason" },
      h("span", { class: "tag" }, "Main reason"),
      h("h1", { class: "reason-title" }, card.headline),
      h("p", { class: "reason-text" }, card.sentences[0].text),
      h("div", { class: "helps" }, h("div", { class: "label" }, "Where to look"), h("p", {}, card.action.text)),
      card.also.length ? h("div", { class: "also" },
        h("div", { class: "label" }, "Also changed"),
        card.also.map((a) => h("div", { class: "also-item" }, h("span", {}, a.text)))) : null);
  }
  if (card.status === "several_changes") {
    return h("div", { class: "sheet fade-in", id: "reason" },
      h("span", { class: "tag plain" }, "No single reason"),
      h("h1", { class: "reason-title" }, card.headline),
      h("p", { class: "reason-text" }, card.sentences[0].text),
      card.changes.map((c, i) => h("div", { class: "change" }, h("div", { class: "n" }, i + 1), h("div", {}, h("b", {}, c.name), h("p", {}, c.text)))));
  }
  return h("div", { class: "sheet fade-in", id: "reason" },
    h("span", { class: "tag plain" }, card.status === "nothing_stands_out" ? "Checked" : "On hold"),
    h("h1", { class: "reason-title" }, card.headline),
    h("p", { class: "reason-text" }, card.sentences[0].text));
}

function checked(card) {
  if (!card.checks) return null;
  return h("details", { class: "sheet checked", id: "checked" },
    h("summary", {}, `What we checked · ${card.checks.filter((c) => c.fired).length} of 6 changed`),
    card.checks.map((c) => h("div", { class: "chk" + (c.fired ? " fired" : "") },
      h("span", { class: "dot" }), h("span", {}, c.name), h("span", { class: "v" }, checkValue(c)))));
}

function statement(card) {
  if (!card.statement_note) return null;
  const tick = svg("svg", { width: 18, height: 18, viewBox: "0 0 18 18" },
    svg("circle", { cx: 9, cy: 9, r: 8, fill: "none", stroke: "#33433b", "stroke-width": 1.4 }),
    svg("path", { d: "M5.2 9.3l2.5 2.4 5-5.2", fill: "none", stroke: "#33433b", "stroke-width": 1.6, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return h("div", { class: "statement" }, tick, h("span", {}, card.statement_note));
}

function ask(card) {
  const box = h("div", { class: "ask", id: "ask" });
  const send = async (verdict) => {
    box.querySelectorAll("button").forEach((b) => (b.disabled = true));
    const res = await api("/api/feedback", { rid: card.restaurant.id, date: card.as_of, verdict });
    if (verdict === "makes_sense") {
      box.replaceWith(h("div", { class: "thanks fade-in", id: "thanks" }, "Thanks. We will check on your orders again in a week."));
    } else {
      box.replaceWith(h("div", { class: "sent fade-in", id: "sent" },
        h("div", { class: "label" }, "With your city manager"),
        h("p", {}, res.message),
        h("div", { class: "case" }, `Case ${res.case_id} · card ${card.card_id}`)));
      document.getElementById("sent").scrollIntoView({ behavior: "smooth", block: "end" });
    }
  };
  if (card.status === "one_reason" || card.status === "several_changes") {
    box.append(
      h("div", { class: "ask-q" }, "Does this explain it?"),
      h("div", { class: "ask-row" },
        h("button", { class: "btn solid", id: "yes", onclick: () => send("makes_sense") }, "Makes sense"),
        h("button", { class: "btn", id: "no", onclick: () => send("not_it") }, "This isn’t it")));
  } else {
    box.append(h("button", { class: "btn solid full", id: "cm", onclick: () => send("ask_manager") }, "Ask my city manager"));
  }
  return box;
}

function show(card) {
  phone.replaceChildren(topBar(card));
  if (card.drop) phone.append(hero(card));
  phone.append(reason(card));
  const more = [checked(card), statement(card), ask(card)].filter(Boolean);
  more.forEach((n) => phone.append(n));
}

function pushScreen(card) {
  const d = card.drop;
  const note = h("div", { class: "push", id: "push", onclick: () => { note.classList.remove("in"); setTimeout(() => show(card), 260); } },
    h("div", { class: "ico" }, "d"),
    h("div", {},
      h("div", { class: "t" }, h("span", {}, "DELIVO PARTNER"), h("span", {}, "now")),
      h("div", { class: "m" }, d
        ? `Your orders are down ${d.change_text.replace("−", "")} since ${d.since_text}. See what changed.`
        : "There is an update about your orders.")));
  phone.replaceChildren(topBar(card), note,
    h("div", { class: "lock" },
      h("div", { class: "sheet" }, h("div", { class: "label" }, "Today"), h("div", { class: "skeleton", style: "width:70%" }), h("div", { class: "skeleton", style: "width:45%" })),
      h("div", { class: "sheet" }, h("div", { class: "label" }, "Orders in progress"), h("div", { class: "skeleton", style: "width:82%" }), h("div", { class: "skeleton", style: "width:58%" }), h("div", { class: "skeleton", style: "width:66%" })),
      h("div", { class: "sheet" }, h("div", { class: "label" }, "Menu"), h("div", { class: "skeleton", style: "width:52%" }), h("div", { class: "skeleton", style: "width:74%" }))));
  setTimeout(() => note.classList.add("in"), Number(params.get("delay") || 700));
}

(async () => {
  try {
    const card = await api(`/api/card?rid=${encodeURIComponent(params.get("rid") || "")}&date=${encodeURIComponent(params.get("date") || "")}${embed ? "&quiet=1" : ""}`);
    if (params.get("push") === "1") pushScreen(card);
    else show(card);
  } catch (err) {
    phone.replaceChildren(h("div", { class: "sheet" }, h("p", { class: "reason-text" }, err.message), h("p", { class: "reason-text" }, "Open a card from the start page.")));
  }
})();
