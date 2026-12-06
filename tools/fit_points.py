"""Fit the points table on the development set and choose the confidence threshold.

Uses the development set only (testset/dev_set.csv, tickets before 1 May 2026).
Pure Python, deterministic: running it again writes the same delivo/points.json.

    python3 tools/fit_points.py

What it does
1. Computes the evidence for every development escalation that has 28 days of
   history, as of the day the ticket was opened.
2. Fits a multinomial logistic regression (seven outcomes, L2 penalty) by
   gradient descent. The coefficients are the points.
3. Five-fold cross-validation, repeated three times, gives out-of-fold
   confidences. The threshold is the lowest one on a 0.01 grid for which the
   one-sided 90% lower bound of cross-validated agreement is at least 80%,
   the level set in the pitch.
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys
from datetime import date
from math import exp, log, sqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from delivo.data import CAUSES, Pack  # noqa: E402
from delivo.features import evidence  # noqa: E402
from delivo.rules import FEATURES, POINTS_PATH, feature_vector, run_checks  # noqa: E402

OUTCOMES = CAUSES + ["none"]
C_REG = 0.3          # inverse strength of the L2 penalty
ITERATIONS = 800
TARGET = 0.80        # agreement level from the pitch
GRID = [round(0.50 + 0.01 * i, 2) for i in range(46)]   # 0.50 .. 0.95


def standardise(X):
    d = len(X[0])
    mu = [sum(r[j] for r in X) / len(X) for j in range(d)]
    sd = [sqrt(sum((r[j] - mu[j]) ** 2 for r in X) / len(X)) or 1.0 for j in range(d)]
    return mu, sd


def fit(X, y, mu, sd):
    """Gradient descent with momentum on mean cross-entropy + L2."""
    n, d, K = len(X), len(X[0]), len(OUTCOMES)
    Z = [[(r[j] - mu[j]) / sd[j] for j in range(d)] for r in X]
    yi = [OUTCOMES.index(c) for c in y]
    alpha = 1.0 / (C_REG * n)
    W = [[0.0] * d for _ in range(K)]
    b = [0.0] * K
    vW = [[0.0] * d for _ in range(K)]
    vb = [0.0] * K
    lr, mom = 0.5, 0.9
    for _ in range(ITERATIONS):
        gW = [[alpha * W[k][j] for j in range(d)] for k in range(K)]
        gb = [0.0] * K
        for z, t in zip(Z, yi):
            logits = [b[k] + sum(w * v for w, v in zip(W[k], z)) for k in range(K)]
            m = max(logits)
            ex = [exp(v - m) for v in logits]
            s = sum(ex)
            for k in range(K):
                g = (ex[k] / s - (1.0 if k == t else 0.0)) / n
                gb[k] += g
                row = gW[k]
                for j in range(d):
                    row[j] += g * z[j]
        for k in range(K):
            vb[k] = mom * vb[k] - lr * gb[k]
            b[k] += vb[k]
            for j in range(d):
                vW[k][j] = mom * vW[k][j] - lr * gW[k][j]
                W[k][j] += vW[k][j]
    return W, b


def confidences(x, W, b, mu, sd):
    z = [(v - m) / s for v, m, s in zip(x, mu, sd)]
    logits = [b[k] + sum(w * v for w, v in zip(W[k], z)) for k in range(len(OUTCOMES))]
    m = max(logits)
    ex = [exp(v - m) for v in logits]
    s = sum(ex)
    return [v / s for v in ex]


def main():
    pack = Pack()
    rows = list(csv.DictReader(open(os.path.join(ROOT, "testset", "dev_set.csv"), encoding="utf-8")))
    cases = []
    for r in rows:
        ev = evidence(pack, r["restaurant_id"], date.fromisoformat(r["ticket_date"]))
        if "onset" in ev:
            cases.append((r["ticket_id"], feature_vector(ev), run_checks(ev), r["cause_key"]))
    n_all = len(rows)
    print(f"development set: {n_all} escalations, {len(cases)} with 28 days of history")

    X = [c[1] for c in cases]
    y = [c[3] for c in cases]

    # cross-validated confidences -> threshold
    named_at = {t: [0, 0] for t in GRID}   # threshold -> [named, agreed]
    repeats = 3
    for rep in range(repeats):
        order = list(range(len(cases)))
        random.Random(100 + rep).shuffle(order)
        for fold in range(5):
            test_idx = set(order[fold::5])
            tr = [i for i in order if i not in test_idx]
            mu, sd = standardise([X[i] for i in tr])
            W, b = fit([X[i] for i in tr], [y[i] for i in tr], mu, sd)
            for i in test_idx:
                p = confidences(X[i], W, b, mu, sd)
                k = max(range(len(p)), key=p.__getitem__)
                top = OUTCOMES[k]
                if top == "none" or not cases[i][2][top]:
                    continue
                for t in GRID:
                    if p[k] >= t:
                        named_at[t][0] += 1
                        named_at[t][1] += top == y[i]
        print(f"  cross-validation repeat {rep + 1}/{repeats} done")

    print("\nthreshold  named  agreement  lower bound (one-sided 90%)")
    chosen = None
    table = []
    for t in GRID:
        named, agreed = named_at[t][0] / repeats, named_at[t][1] / repeats
        p = agreed / named if named else 0.0
        lb = p - 1.2816 * sqrt(p * (1 - p) / named) if named else 0.0
        table.append({"threshold": t, "named_share": round(named / n_all, 3), "agreement": round(p, 3), "lower_bound": round(lb, 3)})
        mark = ""
        if chosen is None and lb >= TARGET:
            chosen, mark = t, "  <- chosen"
        if mark or round(t * 100) % 5 == 0:
            print(f"   {t:.2f}    {named / n_all:5.1%}    {p:5.1%}      {lb:5.1%}{mark}")
    if chosen is None:
        chosen = GRID[-1]
        print("no threshold reaches the target; using the strictest")

    mu, sd = standardise(X)
    W, b = fit(X, y, mu, sd)
    loss = 0.0
    for x, t in zip(X, y):
        loss -= log(max(confidences(x, W, b, mu, sd)[OUTCOMES.index(t)], 1e-12))
    print(f"\nfinal fit on {len(X)} cases, mean log-loss {loss / len(X):.4f}")

    points = {
        "about": "Points table for the order-drop card. Fitted by tools/fit_points.py on testset/dev_set.csv only; frozen before the test set was scored.",
        "fitted_on": {"set": "dev", "escalations": n_all, "with_history": len(X), "tickets_before": "2026-05-01"},
        "regularisation_C": C_REG,
        "threshold": chosen,
        "threshold_rule": "lowest threshold whose one-sided 90% lower bound of cross-validated agreement is >= 80%",
        "cross_validation": [r for r in table if r["threshold"] == chosen or round(r["threshold"] * 100) % 5 == 0],
        "features": FEATURES,
        "mean": [round(v, 6) for v in mu],
        "scale": [round(v, 6) for v in sd],
        "intercept": {o: round(b[k], 6) for k, o in enumerate(OUTCOMES)},
        "weights": {o: [round(v, 6) for v in W[k]] for k, o in enumerate(OUTCOMES)},
    }
    with open(POINTS_PATH, "w", encoding="utf-8") as fh:
        json.dump(points, fh, indent=1)
        fh.write("\n")
    print(f"threshold {chosen:.2f} -> {os.path.relpath(POINTS_PATH, ROOT)}")


if __name__ == "__main__":
    main()
