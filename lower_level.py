"""
Defender's (lower-level) SSND problem, Eqs. (6)-(16) of the revised paper.

The lower level is stored in a structured form

    max  c^T v
    s.t. A_r v  (<= or =)  rhs_r(z) = r0_r + sum_n R_rn z_n      for every row r
         v >= 0,  w and y binary (dropped in the relaxation)

so that the same object can be (i) solved for a fixed interdiction plan z and
(ii) turned into its KKT system for the single-level reformulation.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from model_builder import INF, Model


@dataclass
class Row:
    coefs: dict            # lower-level variable index -> coefficient
    sense: str             # "<=" or "="
    r0: float
    rz: dict = field(default_factory=dict)   # hub -> coefficient of z_n in rhs
    tag: str = ""


@dataclass
class LowerLevel:
    inst: dict
    names: list = field(default_factory=list)
    cost: list = field(default_factory=list)      # objective coefficient (max)
    integer: list = field(default_factory=list)
    vub: list = field(default_factory=list)       # valid upper bound (for big-M)
    rows: list = field(default_factory=list)
    w: list = field(default_factory=list)
    y: list = field(default_factory=list)
    x: dict = field(default_factory=dict)         # (arc id, k) -> var
    arcs: list = field(default_factory=list)      # dicts describing arcs

    def var(self, name, cost, integer, ub):
        self.names.append(name); self.cost.append(cost)
        self.integer.append(integer); self.vub.append(ub)
        return len(self.names) - 1


def build(inst) -> LowerLevel:
    T, H = inst["T"], len(inst["hubs"])
    K, S = inst["demands"], inst["services"]
    pen = inst.get("penalty_scale", 1.0)
    LL = LowerLevel(inst)

    # ---------------- arcs of the time-space network
    for s, srv in enumerate(S):
        for (n1, n2, dep, arr) in srv["legs"]:
            LL.arcs.append({"type": "MO", "s": s, "tail": (n1, dep), "head": (n2, arr),
                            "hub_to": n2, "arr": arr})
    for n in range(H):
        for t in range(1, T):
            LL.arcs.append({"type": "HO", "hub": n, "tail": (n, t), "head": (n, t + 1)})

    # ---------------- variables
    for k, dk in enumerate(K):
        LL.w.append(LL.var(f"w[{k}]", dk["theta"] * dk["q"], True, 1.0))
    for s, srv in enumerate(S):
        LL.y.append(LL.var(f"y[{s}]", -srv["f"], True, 1.0))
    for a, arc in enumerate(LL.arcs):
        for k, dk in enumerate(K):
            if arc["type"] == "MO":
                c = inst["c_trans"][k][arc["s"]]
                if arc["hub_to"] == dk["d"] and arc["arr"] > dk["beta"]:
                    c += pen * dk["rho"]                       # \bar c_{ka}
            else:
                c = inst["c_hold"][k][arc["hub"]]
            LL.x[a, k] = LL.var(f"x[{a},{k}]", -c, False, dk["q"])

    # ---------------- (7)  y_s <= 1 - z_n  for hubs visited by s
    for s, srv in enumerate(S):
        hubs = sorted({h for leg in srv["legs"] for h in leg[:2]})
        for n in hubs:
            LL.rows.append(Row({LL.y[s]: 1.0}, "<=", 1.0, {n: -1.0}, f"c7[{s},{n}]"))
    # ---------------- (8)  x_ak <= q_k (1 - z_n(a))  on holding arcs
    for a, arc in enumerate(LL.arcs):
        if arc["type"] == "HO":
            n = arc["hub"]
            for k, dk in enumerate(K):
                LL.rows.append(Row({LL.x[a, k]: 1.0}, "<=", dk["q"], {n: -dk["q"]},
                                   f"c8[{a},{k}]"))
    # ---------------- (9)-(11) flow balance (out - in = b q_k w_k)
    out_arcs, in_arcs = {}, {}
    for a, arc in enumerate(LL.arcs):
        out_arcs.setdefault(arc["tail"], []).append(a)
        in_arcs.setdefault(arc["head"], []).append(a)
    nodes = [(n, t) for n in range(H) for t in range(1, T + 1)]
    for k, dk in enumerate(K):
        orig, dest = (dk["o"], dk["alpha"]), (dk["d"], dk["beta_plus"])
        for i in nodes:
            co = {}
            for a in out_arcs.get(i, []):
                co[LL.x[a, k]] = co.get(LL.x[a, k], 0) + 1.0
            for a in in_arcs.get(i, []):
                co[LL.x[a, k]] = co.get(LL.x[a, k], 0) - 1.0
            if i == orig:
                co[LL.w[k]] = -dk["q"]
            elif i == dest:
                co[LL.w[k]] = dk["q"]
            if co:
                LL.rows.append(Row(co, "=", 0.0, {}, f"bal[{k},{i}]"))
    # ---------------- (12) service capacity
    for a, arc in enumerate(LL.arcs):
        if arc["type"] == "MO":
            s = arc["s"]
            co = {LL.x[a, k]: 1.0 for k in range(len(K))}
            co[LL.y[s]] = -S[s]["u"]
            LL.rows.append(Row(co, "<=", 0.0, {}, f"c12[{a}]"))
    # ---------------- (13) hub capacity on holding arcs
    for a, arc in enumerate(LL.arcs):
        if arc["type"] == "HO":
            n = arc["hub"]; un = inst["u_n"][n]
            LL.rows.append(Row({LL.x[a, k]: 1.0 for k in range(len(K))}, "<=", un,
                               {n: -un}, f"c13[{a}]"))
    # ---------------- w_k <= 1 (bound written as a row so that it has a dual)
    for k in range(len(K)):
        LL.rows.append(Row({LL.w[k]: 1.0}, "<=", 1.0, {}, f"wub[{k}]"))
    return LL


def rhs(row: Row, z):
    return row.r0 + sum(c * z[n] for n, c in row.rz.items())


def to_model(LL: LowerLevel, z, extra_rows=()):
    m = Model("LL")
    for j, nm in enumerate(LL.names):
        m.add_var(nm, 0.0, INF, bool(LL.integer[j]), LL.cost[j])
    for r in LL.rows:
        b = rhs(r, z)
        (m.eq if r.sense == "=" else m.le)(r.coefs, b, r.tag)
    for co, lb, ub in extra_rows:
        m.add_con(co, lb, ub)
    return m


def unmet(LL: LowerLevel, xval):
    return sum(d["q"] * (1.0 - round(xval[LL.w[k]]))
               for k, d in enumerate(LL.inst["demands"]))


def solve(LL: LowerLevel, z, solver="highs", relax=False, tie_break=None,
          tol=1e-6, time_limit=None):
    """Solve LL(z).

    tie_break: None, "optimistic" (max unmet demand among profit-optimal
    responses) or "pessimistic" (min unmet demand among them).
    Returns dict with profit, unmet demand, served demands, services, solution.
    """
    sol = to_model(LL, z).solve(solver, time_limit=time_limit, relax=relax)
    if not sol.ok:
        raise RuntimeError(f"lower level not solved: {sol.status}")
    out = {"profit": sol.obj, "x": sol.x}
    if tie_break and not relax:
        sign = 1.0 if tie_break == "optimistic" else -1.0
        prof = {j: c for j, c in enumerate(LL.cost) if c != 0}
        m = to_model(LL, z, [(prof, sol.obj - tol * max(1.0, abs(sol.obj)), INF)])
        # lexicographic second step: maximise (or minimise) unmet demand
        for j in range(m.n):
            m.obj[j] = 0.0
        for k, d in enumerate(LL.inst["demands"]):
            m.obj[LL.w[k]] = -sign * d["q"]
        s2 = m.solve(solver, time_limit=time_limit)
        if s2.ok:
            out["x"] = s2.x
            out["profit"] = sum(LL.cost[j] * s2.x[j] for j in range(len(LL.cost)))
    x = out["x"]
    if relax:
        out["unmet"] = sum(d["q"] * (1.0 - x[LL.w[k]]) for k, d in enumerate(LL.inst["demands"]))
    else:
        out["unmet"] = unmet(LL, x)
    out["served"] = sum(1 for k in range(len(LL.w)) if x[LL.w[k]] > 0.5)
    out["services"] = sum(1 for s in LL.y if x[s] > 0.5)
    return out
