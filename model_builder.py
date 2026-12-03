"""
Minimal solver-agnostic MILP builder.

A model is stored as sparse rows so that the same object can be solved with
  * HiGHS through scipy.optimize.milp (default, no licence needed), or
  * IBM ILOG CPLEX through its Python API (``pip install cplex`` or the
    CPLEX Studio installation), if available.

All models are written as MAXIMISATION problems.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

INF = math.inf


@dataclass
class Model:
    name: str = "model"
    lb: list = field(default_factory=list)
    ub: list = field(default_factory=list)
    integer: list = field(default_factory=list)
    obj: list = field(default_factory=list)
    vnames: list = field(default_factory=list)
    rows: list = field(default_factory=list)      # list of dict {var: coef}
    rlb: list = field(default_factory=list)
    rub: list = field(default_factory=list)
    rnames: list = field(default_factory=list)

    # ------------------------------------------------------------------ vars
    def add_var(self, name, lb=0.0, ub=INF, integer=False, obj=0.0):
        self.lb.append(lb)
        self.ub.append(ub)
        self.integer.append(1 if integer else 0)
        self.obj.append(obj)
        self.vnames.append(name)
        return len(self.lb) - 1

    def add_binary(self, name, obj=0.0):
        return self.add_var(name, 0.0, 1.0, True, obj)

    # ------------------------------------------------------------ constraints
    def add_con(self, coefs: dict, lb=-INF, ub=INF, name=""):
        coefs = {j: c for j, c in coefs.items() if c != 0}
        self.rows.append(coefs)
        self.rlb.append(lb)
        self.rub.append(ub)
        self.rnames.append(name)
        return len(self.rows) - 1

    def le(self, coefs, rhs, name=""):
        return self.add_con(coefs, -INF, rhs, name)

    def ge(self, coefs, rhs, name=""):
        return self.add_con(coefs, rhs, INF, name)

    def eq(self, coefs, rhs, name=""):
        return self.add_con(coefs, rhs, rhs, name)

    @property
    def n(self):
        return len(self.lb)

    # ----------------------------------------------------------------- solve
    def solve(self, solver="highs", time_limit=None, mip_rel_gap=1e-9,
              relax=False, verbose=False):
        if solver == "highs":
            return self._solve_highs(time_limit, mip_rel_gap, relax, verbose)
        if solver == "cplex":
            return self._solve_cplex(time_limit, mip_rel_gap, relax, verbose)
        raise ValueError(f"unknown solver {solver}")

    def _matrix(self):
        data, ri, ci = [], [], []
        for r, row in enumerate(self.rows):
            for j, c in row.items():
                ri.append(r)
                ci.append(j)
                data.append(c)
        return csr_matrix((data, (ri, ci)), shape=(len(self.rows), self.n))

    def _solve_highs(self, time_limit, gap, relax, verbose):
        c = -np.asarray(self.obj, dtype=float)          # milp minimises
        integrality = np.zeros(self.n) if relax else np.asarray(self.integer)
        cons = []
        if self.rows:
            cons = [LinearConstraint(self._matrix(), np.asarray(self.rlb, float),
                                     np.asarray(self.rub, float))]
        opts = {"disp": verbose, "mip_rel_gap": gap}
        if time_limit:
            opts["time_limit"] = time_limit
        res = milp(c, constraints=cons, integrality=integrality,
                   bounds=Bounds(np.asarray(self.lb, float), np.asarray(self.ub, float)),
                   options=opts)
        if res.x is None:
            return Solution(status=res.message, ok=False)
        return Solution(status=res.message, ok=res.status == 0,
                        obj=-res.fun, x=np.asarray(res.x))

    def _solve_cplex(self, time_limit, gap, relax, verbose):   # pragma: no cover
        import cplex  # noqa: imported lazily

        cpx = cplex.Cplex()
        if not verbose:
            cpx.set_log_stream(None); cpx.set_results_stream(None)
            cpx.set_warning_stream(None)
        cpx.objective.set_sense(cpx.objective.sense.maximize)
        types = "" if relax else "".join("I" if i else "C" for i in self.integer)
        ub = [cplex.infinity if u == INF else u for u in self.ub]
        lb = [-cplex.infinity if l == -INF else l for l in self.lb]
        if types:
            cpx.variables.add(obj=self.obj, lb=lb, ub=ub, types=types)
        else:
            cpx.variables.add(obj=self.obj, lb=lb, ub=ub)
        lin, senses, rhs, rngs = [], [], [], []
        for row, l, u in zip(self.rows, self.rlb, self.rub):
            lin.append(cplex.SparsePair(ind=list(row.keys()), val=list(row.values())))
            if l == u:
                senses.append("E"); rhs.append(u); rngs.append(0.0)
            elif l == -INF:
                senses.append("L"); rhs.append(u); rngs.append(0.0)
            elif u == INF:
                senses.append("G"); rhs.append(l); rngs.append(0.0)
            else:
                senses.append("R"); rhs.append(l); rngs.append(u - l)
        cpx.linear_constraints.add(lin_expr=lin, senses=senses, rhs=rhs, range_values=rngs)
        if time_limit:
            cpx.parameters.timelimit.set(time_limit)
        cpx.parameters.mip.tolerances.mipgap.set(gap)
        if relax or not types:
            cpx.set_problem_type(cpx.problem_type.LP)
        cpx.solve()
        st = cpx.solution.get_status_string()
        try:
            x = np.asarray(cpx.solution.get_values())
            return Solution(status=st, ok=True, obj=cpx.solution.get_objective_value(), x=x)
        except cplex.exceptions.CplexError:
            return Solution(status=st, ok=False)


@dataclass
class Solution:
    status: str
    ok: bool
    obj: float = float("nan")
    x: np.ndarray | None = None
