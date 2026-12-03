"""
Command-line entry point for the experiments accompanying the revision.

Examples
--------
# 1) KKT-SL versus EN-Exact on small generated instances (Appendix A.7)
python run_experiments.py validate-kkt --seeds 8 --topology hyper --K 12 --S 60 --T 5 --budget-share 0.15

# 2) EN-Exact on your own instance files (JSON, format in README.md):
#    optimal attack, no-attack baseline, profit/demand retention,
#    tie check (optimistic vs pessimistic) and lower-level integrality gap
python run_experiments.py en-exact instances/P1.json instances/P2.json --solver cplex --out en_results.csv

# 3) Generate random instances with the procedure of Appendix C
python run_experiments.py generate --topology grid --K 30 --S 180 --T 7 --seed 1 --out instances/G1.json
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys

import en_exact
import instance


def cmd_generate(a):
    inst = instance.generate(a.topology, a.K, a.S, a.T, a.seed, a.budget_share)
    instance.save(inst, a.out)
    print(f"written {a.out}: {inst['name']}")


def cmd_en(a):
    rows = []
    for path in a.files:
        inst = instance.load(path)
        r = en_exact.run(inst, solver=a.solver, check_ties=not a.no_ties,
                         check_gap=not a.no_gap, time_limit=a.time_limit)
        r["file"] = path
        rows.append(r)
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
    if a.out and rows:
        keys = list(rows[0].keys())
        with open(a.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        print(f"written {a.out}")


def cmd_validate(a):
    subprocess.run([sys.executable, "validate_kkt.py", str(a.seeds), a.topology, str(a.K),
                    str(a.S), str(a.T), str(a.budget_share)], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--topology", default="hyper", choices=list(instance.TOPOLOGIES))
    g.add_argument("--K", type=int, default=20)
    g.add_argument("--S", type=int, default=100)
    g.add_argument("--T", type=int, default=7)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--budget-share", type=float, default=0.30)
    g.add_argument("--out", required=True)
    g.set_defaults(f=cmd_generate)

    e = sub.add_parser("en-exact")
    e.add_argument("files", nargs="+")
    e.add_argument("--solver", default="highs", choices=["highs", "cplex"])
    e.add_argument("--time-limit", type=float, default=None)
    e.add_argument("--no-ties", action="store_true")
    e.add_argument("--no-gap", action="store_true")
    e.add_argument("--out", default="en_results.csv")
    e.set_defaults(f=cmd_en)

    v = sub.add_parser("validate-kkt")
    v.add_argument("--seeds", type=int, default=8)
    v.add_argument("--topology", default="hyper", choices=list(instance.TOPOLOGIES))
    v.add_argument("--K", type=int, default=12)
    v.add_argument("--S", type=int, default=60)
    v.add_argument("--T", type=int, default=5)
    v.add_argument("--budget-share", type=float, default=0.15)
    v.set_defaults(f=cmd_validate)

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
