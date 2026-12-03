"""
Instances of the bi-level FLP-SSND.

* The three benchmark topologies of Taherkhani et al. (2022) used in the paper.
* A random generator that follows Appendix C of the online supplement.
* JSON input/output, so that the authors' own instance files can be converted
  once and then used by every experiment script.

Time periods are 1..T. Every scheduled service is a list of legs
(n_from, n_to, departure, arrival); the generator creates single-leg services,
but multi-leg services are supported by the model.
"""
from __future__ import annotations

import json
import random

TOPOLOGIES = {
    # 7 hubs, 11 arcs
    "hyper": ("ABCDEFG",
              ["AB", "BD", "AF", "FD", "AG", "AC", "GC", "CF", "FE", "DE", "CE"]),
    # 8 hubs, 16 arcs
    "bipartite": ("ABCDEFGH",
                  ["AB", "BC", "CD", "EF", "FG", "GH", "AE", "AF", "AH", "BE",
                   "BF", "BG", "CF", "CH", "DG", "DH"]),
    # 9 hubs, 19 arcs
    "grid": ("ABCDEFGHI",
             ["AB", "BC", "DE", "EF", "GH", "HI", "AD", "BE", "CF", "DG", "EH",
              "FI", "AF", "BD", "CD", "DI", "EG", "EI", "FH"]),
}


def generate(topology="hyper", n_demands=20, n_services=100, T=7, seed=0,
             budget_share=0.30):
    """Random instance following Appendix C of the online supplement."""
    rng = random.Random(seed)
    labels, arcs = TOPOLOGIES[topology]
    H = len(labels)
    idx = {h: i for i, h in enumerate(labels)}
    phys = [(idx[a], idx[b]) for a, b in arcs] + [(idx[b], idx[a]) for a, b in arcs]

    f_n = [rng.uniform(1000, 2000) for _ in range(H)]
    budget = budget_share * sum(f_n)

    services = []
    for s in range(n_services):
        n1, n2 = rng.choice(phys)
        tau = rng.randint(1, min(4, T - 1))
        dep = rng.randint(1, T - tau)
        services.append({"legs": [[n1, n2, dep, dep + tau]],
                         "u": rng.uniform(40, 200),
                         "f": 300.0 / tau})

    caps = {n: [] for n in range(H)}
    for s in services:
        for (a, b, _, _) in s["legs"]:
            caps[a].append(s["u"]); caps[b].append(s["u"])
    mean_cap = sum(s["u"] for s in services) / len(services)
    u_n = [2.0 * (sum(caps[n]) / len(caps[n]) if caps[n] else mean_cap)
           for n in range(H)]

    demands = []
    a_max = max(1, int(0.25 * T))
    for k in range(n_demands):
        o, d = rng.sample(range(H), 2)
        alpha = rng.randint(1, a_max)
        beta_plus = T
        beta = max(min(2 * alpha, T), beta_plus - rng.randint(2, 5))
        demands.append({"o": o, "d": d,
                        "q": rng.uniform(0.1, 0.5) * rng.choice(services)["u"],
                        "theta": rng.uniform(20, 50),
                        "alpha": alpha, "beta": beta,
                        "beta_minus": min(2 * alpha, T), "beta_plus": beta_plus,
                        "rho": rng.uniform(1, 3)})

    c_trans = [[rng.uniform(2, 5) for _ in services] for _ in demands]
    c_hold = [[rng.uniform(2, 5) for _ in range(H)] for _ in demands]
    return {"name": f"{topology}_K{n_demands}_S{n_services}_T{T}_seed{seed}",
            "hubs": list(labels), "T": T, "f_n": f_n, "u_n": u_n,
            "budget": budget, "services": services, "demands": demands,
            "c_trans": c_trans, "c_hold": c_hold, "penalty_scale": 1.0}


def save(inst, path):
    with open(path, "w") as fh:
        json.dump(inst, fh, indent=1)


def load(path):
    with open(path) as fh:
        return json.load(fh)
