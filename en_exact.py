"""
EN-Exact: exhaustive enumeration of all budget-feasible interdiction plans,
each evaluated with an exact lower-level solve (Section 5.2.3 of the paper).

Besides the attacker's optimum, the script records for every instance
  * the no-attack baseline (plan z = 0), which is one of the enumerated plans,
  * resilience indicators relative to that baseline (profit and demand retention),
  * whether the defender's optimal response at the optimal plan is unique with
    respect to unmet demand (optimistic vs pessimistic tie-break), and
  * optionally, the integrality gap of the lower level at the optimal plan
    (the condition of Proposition 1(ii) for the KKT reformulation).
"""
from __future__ import annotations

import itertools
import time

import lower_level as llm


def feasible_plans(inst):
    H, f, B = len(inst["hubs"]), inst["f_n"], inst["budget"]
    for r in range(H + 1):
        found = False
        for combo in itertools.combinations(range(H), r):
            if sum(f[n] for n in combo) <= B + 1e-9:
                found = True
                yield tuple(1 if n in combo else 0 for n in range(H))
        if not found and r > 0:
            break          # no plan with r hubs is affordable -> none with more


def usage(LL, x, inst):
    """Average utilised capacity (%) over the arcs of activated services."""
    vals = []
    for a, arc in enumerate(LL.arcs):
        if arc["type"] == "MO" and x[LL.y[arc["s"]]] > 0.5:
            flow = sum(x[LL.x[a, k]] for k in range(len(inst["demands"])))
            vals.append(100.0 * flow / inst["services"][arc["s"]]["u"])
    return sum(vals) / len(vals) if vals else 0.0


def run(inst, solver="highs", tie_break="optimistic", check_ties=True,
        check_gap=True, time_limit=None, verbose=False):
    LL = llm.build(inst)
    t0 = time.time()
    best, base, n_eval = None, None, 0
    for z in feasible_plans(inst):
        r = llm.solve(LL, z, solver, tie_break=tie_break, time_limit=time_limit)
        n_eval += 1
        if verbose:
            print(z, round(r["unmet"], 2), round(r["profit"], 2))
        if sum(z) == 0:
            base = (z, r)
        if best is None or r["unmet"] > best[1]["unmet"] + 1e-6:
            best = (z, r)
    cpu = time.time() - t0
    z_opt, r_opt = best
    _, r0 = base
    out = {
        "instance": inst.get("name", ""),
        "n_plans": n_eval,
        "cpu_s": cpu,
        "z_opt": z_opt,
        "attacker_opt": r_opt["unmet"],
        "defender_profit": r_opt["profit"],
        "served": r_opt["served"],
        "services": r_opt["services"],
        "usage_pct": usage(LL, r_opt["x"], inst),
        "baseline_profit": r0["profit"],
        "baseline_served": r0["served"],
        "baseline_services": r0["services"],
        "baseline_usage_pct": usage(LL, r0["x"], inst),
    }
    out["profit_retention_pct"] = 100.0 * out["defender_profit"] / out["baseline_profit"] \
        if out["baseline_profit"] > 0 else float("nan")
    out["demand_retention_pct"] = 100.0 * out["served"] / out["baseline_served"] \
        if out["baseline_served"] > 0 else float("nan")
    if check_ties:
        pes = llm.solve(LL, z_opt, solver, tie_break="pessimistic", time_limit=time_limit)
        out["attacker_pessimistic_at_zopt"] = pes["unmet"]
        out["tie_at_zopt"] = abs(pes["unmet"] - r_opt["unmet"]) > 1e-6
    if check_gap:
        lp = llm.solve(LL, z_opt, solver, relax=True, time_limit=time_limit)
        out["ll_mip_profit_at_zopt"] = r_opt["profit"]
        out["ll_lp_profit_at_zopt"] = lp["profit"]
        out["ll_integrality_gap_pct"] = 100.0 * (lp["profit"] - r_opt["profit"]) / max(1e-9, abs(lp["profit"]))
    return out
