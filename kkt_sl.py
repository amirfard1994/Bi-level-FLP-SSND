"""
KKT-based single-level reformulation (KKT-SL), Section 3.4 and Appendix A.

For a fixed interdiction plan z the continuous relaxation LL^R(z) is a linear
program; its KKT conditions (Eqs. 17-25 of the revised paper) are written for
every lower-level variable and row. Integrality of w and y is re-imposed, and
z becomes a decision variable. Each complementarity pair 0 <= a  _|_  b >= 0
is linearised with one binary variable and big-M constraints
(Fortuny-Amat and McCarl, 1981):  a <= M_a * b_bin,  b <= M_b * (1 - b_bin).

The result is a mixed-integer LINEAR program that CPLEX or HiGHS can solve.
By Proposition 1, its optimal value is a lower bound on the bi-level optimum
and equals it when the lower level has a zero integrality gap at an optimal
interdiction plan.

NOTE: big-M values for the dual variables are not known a priori. The script
reports the largest dual value found; if it is close to M_dual, increase M_dual
and re-solve.
"""
from __future__ import annotations

import time

import lower_level as llm
from model_builder import INF, Model


def build(inst, M_dual=1e4, reimpose_integrality=True):
    LL = llm.build(inst)
    H = len(inst["hubs"])
    m = Model("KKT-SL")
    z = [m.add_binary(f"z[{n}]") for n in range(H)]
    v = [m.add_var(nm, 0.0, LL.vub[j], reimpose_integrality and bool(LL.integer[j]))
         for j, nm in enumerate(LL.names)]
    # attacker objective: max sum_k q_k (1 - w_k)  (constant dropped, added back later)
    for k, d in enumerate(inst["demands"]):
        m.obj[v[LL.w[k]]] = -d["q"]
    m.le({z[n]: inst["f_n"][n] for n in range(H)}, inst["budget"], "budget")

    # primal feasibility of the lower level with z as a variable
    for r in LL.rows:
        co = {v[j]: c for j, c in r.coefs.items()}
        for n, c in r.rz.items():
            co[z[n]] = co.get(z[n], 0) - c
        (m.eq if r.sense == "=" else m.le)(co, r.r0, "P_" + r.tag)

    # dual variables
    u = []
    for i, r in enumerate(LL.rows):
        if r.sense == "=":
            u.append(m.add_var(f"pi_{r.tag}", -M_dual, M_dual))
        else:
            u.append(m.add_var(f"dual_{r.tag}", 0.0, M_dual))

    # columns of A
    col = {j: [] for j in range(len(LL.names))}
    for i, r in enumerate(LL.rows):
        for j, c in r.coefs.items():
            col[j].append((i, c))

    # dual feasibility  D_j = sum_r A_rj u_r - c_j >= 0, complementary with v_j
    n_bin = 0
    for j in range(len(LL.names)):
        D = {u[i]: c for i, c in col[j]}
        m.ge(D, LL.cost[j], f"DF_{LL.names[j]}")
        b = m.add_binary(f"b_v_{LL.names[j]}"); n_bin += 1
        m.le({v[j]: 1.0, b: -LL.vub[j]}, 0.0)                       # v_j <= ub*b
        # D_j <= M (1-b)  ->  sum A u - c + M b <= M
        bigD = M_dual * (1 + sum(abs(c) for _, c in col[j])) + abs(LL.cost[j])
        D2 = dict(D); D2[b] = bigD
        m.le(D2, bigD + LL.cost[j])

    # complementary slackness for <= rows
    for i, r in enumerate(LL.rows):
        if r.sense != "<=":
            continue
        slack_ub = r.r0 + sum(max(0.0, c) for c in r.rz.values()) + \
            sum(max(0.0, -c) * LL.vub[j] for j, c in r.coefs.items())
        b = m.add_binary(f"b_r_{r.tag}"); n_bin += 1
        m.le({u[i]: 1.0, b: -M_dual}, 0.0)                          # u_r <= M b
        # slack = r0 + sum rz z - A v <= slack_ub (1-b)
        co = {v[j]: -c for j, c in r.coefs.items()}
        for n, c in r.rz.items():
            co[z[n]] = co.get(z[n], 0) + c
        co[b] = slack_ub
        m.le(co, slack_ub - r.r0)
    return m, LL, z, v, u, n_bin


def solve(inst, solver="highs", M_dual=1e4, reimpose_integrality=True,
          time_limit=None):
    t0 = time.time()
    m, LL, z, v, u, nb = build(inst, M_dual, reimpose_integrality)
    sol = m.solve(solver, time_limit=time_limit)
    cpu = time.time() - t0
    if not sol.ok:
        return {"status": sol.status, "feasible": False, "cpu_s": cpu}
    total_q = sum(d["q"] for d in inst["demands"])
    zval = tuple(int(round(sol.x[j])) for j in z)
    ineq = [u[i] for i, r in enumerate(LL.rows) if r.sense == "<="]
    max_dual = max(abs(sol.x[j]) for j in ineq) if ineq else 0.0
    return {"status": sol.status, "feasible": True, "cpu_s": cpu,
            "attacker": total_q + sol.obj, "z": zval,
            "max_ineq_dual": max_dual, "M_dual": M_dual,
            "dual_bound_active": max_dual > 0.99 * M_dual,
            "n_complementarity_binaries": nb}
