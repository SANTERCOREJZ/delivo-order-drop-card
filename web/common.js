// Small helpers shared by the three pages. No framework, no build step.

function h(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "html") node.innerHTML = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

function svg(tag, attrs, ...kids) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  for (const kid of kids.flat()) if (kid) node.append(kid);
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function shortDate(iso) {
  const [, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}`;
}

function rolling7(values) {
  return values.map((_, i) => {
    const w = values.slice(Math.max(0, i - 6), i + 1);
    return w.reduce((a, b) => a + b, 0) / w.length;
  });
}

// Orders chart: thin daily bars, the 7-day average on top, a marker where the drop began.
function ordersChart(series, sinceIso, opt) {
  const o = Object.assign({ w: 340, h: 60, bars: false, line: "#c9f26b", bar: "rgba(255,255,255,0.16)", mark: "rgba(255,255,255,0.7)", levels: false, ink: "#0f1d17" }, opt);
  const vals = series.map((p) => p.orders);
  const avg = rolling7(vals);
  const max = Math.max(...vals, 1) * 1.08;
  const n = vals.length;
  const x = (i) => (i / (n - 1)) * o.w;
  const y = (v) => o.h - (v / max) * (o.h - 4) - 1;
  const root = svg("svg", { viewBox: `0 0 ${o.w} ${o.h}`, preserveAspectRatio: "none" });
  if (o.bars) {
    const bw = Math.max(1, o.w / n - 1.2);
    vals.forEach((v, i) => root.append(svg("rect", { x: x(i) - bw / 2, y: y(v), width: bw, height: o.h - y(v), fill: o.bar })));
  }
  const k = sinceIso ? series.findIndex((p) => p.date >= sinceIso) : -1;
  if (k > 0) {
    if (o.levels) {
      const before = vals.slice(Math.max(0, k - 28), k), after = vals.slice(k);
      const mb = before.reduce((a, b) => a + b, 0) / before.length, ma = after.reduce((a, b) => a + b, 0) / after.length;
      root.append(svg("line", { x1: x(Math.max(0, k - 28)), x2: x(k), y1: y(mb), y2: y(mb), stroke: o.ink, "stroke-width": 1.2, "stroke-dasharray": "3 3", "vector-effect": "non-scaling-stroke" }));
      root.append(svg("line", { x1: x(k), x2: x(n - 1), y1: y(ma), y2: y(ma), stroke: o.ink, "stroke-width": 1.2, "stroke-dasharray": "3 3", "vector-effect": "non-scaling-stroke" }));
    }
    root.append(svg("line", { x1: x(k), x2: x(k), y1: 0, y2: o.h, stroke: o.mark, "stroke-width": 1.2, "stroke-dasharray": "2 3", "vector-effect": "non-scaling-stroke" }));
  }
  const d = avg.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
  root.append(svg("path", { d, fill: "none", stroke: o.line, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round", "vector-effect": "non-scaling-stroke" }));
  return root;
}

function checkValue(c) {
  return `${c.before} → ${c.after}${c.unit ? " " + c.unit : ""}`;
}
