# Code for the revision of JRESS-D-26-05395

This code accompanies the revision of *"A Bi-Level Optimization Framework for Resilient Scheduled Service Network Redesign under Targeted Attacks"*. It reproduces the KKT validation in Appendix A.7 of the supplement. It can also run two optional checks on your own P1–P30 instances: the no-attack baseline for every instance, and an optimistic/pessimistic tie check.

Requirements: Python ≥ 3.9, `numpy`, `scipy` (≥ 1.9; HiGHS comes with `scipy.optimize.milp`). To use CPLEX instead of HiGHS, install the CPLEX Python API (`cplex`) and pass `--solver cplex`.

**Testing status:**
- Everything was run with HiGHS.
- The CPLEX branch (`Model._solve_cplex` in `model_builder.py`) is written against the standard CPLEX Python API but has **not** been run. Please test it on one small instance before using it for the paper.

## Files

| File | Content |
|---|---|
| `model_builder.py` | Small sparse MILP builder; solves with HiGHS (SciPy) or CPLEX. All models are maximisation problems. |
| `instance.py` | The three benchmark topologies (hyper-corridor, bipartite, grid), the random generator of Appendix C, and JSON input/output. |
| `lower_level.py` | Defender's SSND, Eqs. (6)–(16): build, solve for a fixed plan `z`, LP relaxation, optional lexicographic tie-break (optimistic/pessimistic). |
| `en_exact.py` | EN-Exact: enumerates all budget-feasible plans. Reports the optimal attack, the no-attack baseline (`z = 0`), profit/demand retention, a tie check and the integrality gap of the lower level at `z*`. |
| `kkt_sl.py` | KKT-based single-level reformulation (KKT-SL): KKT system (17)–(25) of the LP relaxation, integrality re-imposed, complementarity linearised with big-M. |
| `validate_kkt.py` | KKT-SL vs EN-Exact on generated instances (Table A1 of the supplement). |
| `run_experiments.py` | Command-line entry point for the above. |

## Commands

```bash
# Table A1 of the supplement, set (a) and set (b)
python run_experiments.py validate-kkt --seeds 8 --topology hyper --K 12 --S 60 --T 5 --budget-share 0.15
python run_experiments.py validate-kkt --seeds 4 --topology hyper --K 4  --S 12 --T 5 --budget-share 0.30

# EN-Exact on your instances (after converting them to JSON, see below)
python run_experiments.py en-exact P1.json P2.json ... --solver cplex --out en_results.csv
```

The `en-exact` output (`en_results.csv`) has these columns:
- `attacker_opt`, `defender_profit`, `served`, `services`, `usage_pct`: the optimal attack.
- `baseline_*`: the no-attack plan `z = 0`.
- `profit_retention_pct`, `demand_retention_pct`: the resilience indicators of Table 9.
- `tie_at_zopt`: `True` if the optimistic and pessimistic tie-breaks give different unmet demand at the optimal plan.
- `ll_integrality_gap_pct`: the integrality gap of the lower level at the optimal plan, i.e. the condition of Proposition 1(ii).

Use `--no-ties` / `--no-gap` to skip the extra solves.

**Runtime warning:** EN-Exact on the grid instances took several days in your original runs. The tie and gap checks add only two lower-level solves per instance. The baseline needs no extra solve, because `z = 0` is one of the enumerated plans.

## Instance format (JSON)

Time periods are `1..T`. Hubs are indexed `0..H-1`. A service is a list of legs `[from, to, departure, arrival]`, so multi-leg services are supported.

```json
{
  "name": "P1", "hubs": ["A","B",...], "T": 7,
  "f_n": [ ...interdiction cost per hub... ], "u_n": [ ...hub capacity... ], "budget": 2581,
  "services": [ {"legs": [[0, 1, 1, 3]], "u": 120.0, "f": 150.0}, ... ],
  "demands":  [ {"o": 0, "d": 3, "q": 25.0, "theta": 30.0, "alpha": 1,
                 "beta": 5, "beta_minus": 2, "beta_plus": 7, "rho": 2.0}, ... ],
  "c_trans": [[ ... unit transport cost of demand k on service s ... ]],
  "c_hold":  [[ ... unit holding cost of demand k at hub n ... ]],
  "penalty_scale": 1.0
}
```

The lateness penalty is added to the unit transport cost of a traveling arc whose head is `d_k` with arrival `> beta`. This is the adjusted cost `c̄` of the paper; multiply it with `penalty_scale` to reproduce Table 11.

To use your own P1–P30 data, write a short converter from your current files to this format. The field names follow the notation of the paper.
