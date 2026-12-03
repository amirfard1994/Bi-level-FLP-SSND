"""
Validation of Proposition 1 on small random instances:
EN-Exact (exact by construction) versus KKT-SL (big-M MILP).
Usage: python validate_kkt.py N_SEEDS TOPOLOGY K S T BUDGET_SHARE
"""
import sys
import time

import en_exact
import instance
import kkt_sl

n_seeds, topo, K, S, T, share = (int(sys.argv[1]), sys.argv[2], int(sys.argv[3]),
                                 int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6]))
print("seed | plans | EN opt | KKT-SL opt | z_EN | z_KKT | LL gap% at z_EN | tie at z* | served(base->att) | cpu EN | cpu KKT")
for seed in range(n_seeds):
    inst = instance.generate(topo, n_demands=K, n_services=S, T=T, seed=seed, budget_share=share)
    en = en_exact.run(inst)
    kk = kkt_sl.solve(inst, M_dual=1e4, time_limit=900)
    kv = round(kk["attacker"], 2) if kk["feasible"] else kk["status"]
    print(f"{seed} | {en['n_plans']} | {en['attacker_opt']:.2f} | {kv} | {en['z_opt']} | {kk.get('z')} | "
          f"{en['ll_integrality_gap_pct']:.2f} | {en['tie_at_zopt']} | {en['baseline_served']}->{en['served']} | "
          f"{en['cpu_s']:.1f} | {kk['cpu_s']:.1f}", flush=True)
