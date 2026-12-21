# Global CVaR conditional-budget finite qualification protocol

Status: SOURCE ONLY. No import, case generation, model evaluation, numerical qualification, training, or native execution is authorized by this document. The four candidate files are THEORY_ZH.md, finite_model.py, check_budget.py, and this protocol. All old critic sources/results remain unchanged.

## Scope and fixed arithmetic

The scientific candidate uses only Python standard-library Fraction arithmetic on explicitly declared finite laws. Confidence alpha is 1/4, 1/2, or 3/4 where specified; tail mass is 1-alpha. No targets, weights, historical model arrays, 305-world evaluator, NumPy, Torch, generator, network, or external process is an input.

There are two distinct model families. The replanning model uses terminal loss as the negative reward. The allocation/LP model has terminal quality and badness as different attributes and maximizes quality minus the full paid cost. The protocol never equates these two objectives.

Synthetic total cost c is one of {0,1/8,1/2}, split as root planning c/4, branch planning/dispatch c/4, and STOP/submission c/2 on every terminal history. These are declared example units, not measured compute costs. All real qualification process time and output costs must be recorded separately by the eventual runner.

## Predeclared finite plan

| Group | Cases | Named checks per case | Named checks |
|---|---:|---:|---:|
| threshold versus independent fractional upper-tail CVaR, 8 laws × 3 alpha | 24 | 3 | 72 |
| naive conditional replanning, 3 costs | 3 | 9 | 27 |
| rare-branch conditional budget, 3 costs × 3 probabilities | 9 | 6 | 54 |
| fixed-eta LP / dual / child-budget Bellman / terminal replay, 3 costs × 14 budgets | 42 | 7 | 294 |
| full-CVaR law-mixture counterexample, 3 costs | 3 | 3 | 9 |
| monotone nonlinear harmonic profile, 3 weights | 3 | 3 | 9 |
| nonmonotone-parent counterexample | 1 | 2 | 2 |
| hidden terminal loss versus hinge of posterior mean, 3 costs | 3 | 3 | 9 |
| omitted planning fee, 3 strictly positive fees | 3 | 3 | 9 |
| Total | 91 | — | 485 |

The 14 LP budgets are k/8 for k=0,...,12 and 7/4. The rare-branch probabilities are 1/8,1/4,3/8. Harmonic lottery weights are 1/4,1/2,3/4. Omitted positive fees are 1/8,1/4,1/2.

The eight CVaR laws are: constant 0; constant 1; equally likely -1 and 1; masses (3/4,1/4) at (0,2); masses (3/8,1/2,1/8) at (0,1,2); uniform (0,1,2); masses (1/4,1/2,1/4) at (-2,0,3); and duplicated atoms (1/4 at1,1/4 at1,1/2 at2). Duplicate atoms and partial tail atoms are intentional.

## Independence and limitations

threshold_cvar minimizes the positive-part expression over finite support values. upper_tail_cvar instead sorts atom losses and fills exactly the required tail mass, including a fraction of a tied atom. Neither calls the other.

policy_lp enumerates the four complete deterministic-policy points and their pair/constraint intersections. policy_dual independently evaluates all nonnegative breakpoints of the Lagrangian upper envelope. budget_bellman optimizes the two child risk allocations using local child frontiers. closed_value implements the separately hand-derived G10 formula. terminal replay constructs the physical law from each resulting policy and checks full costs and expectations. None of these is a general solver or a learned model.

The same tiny transition definition is necessarily shared by the finite comparison, but the optimization routes differ. These checks do not prove the general theorems, model correctness outside the declared laws, statistical coverage, or real-model optimality.

## Source and runtime gates for a later authorized run

Before execution, root must review the four sources, create SOURCE_FREEZE.json, publish it with the sources, and verify exact remote bytes. This candidate must not run while that file is absent. The freeze schema is hepta.global-cvar-budget.freeze.v1, with exactly files, plan, python, and schema keys. files maps the four exact names to bytes/sha256; plan equals the literal PLAN in check_budget.py. python binds implementation, full version string, and the resolved executable bytes/sha256.

The execution command is a single later-authorized invocation of the fixed interpreter with -I -S -B and the fixed check_budget.py, --output a fresh directory outside the source directory, and --publication the verified publication commit. The driver accepts only the canonical SOURCE_FREEZE.json adjacent to itself. Directory members must be exactly the four regular nonlink sources plus that regular freeze; it verifies all bytes before importing finite_model, and again after the run. The 40-hex publication argument records identity, not proof that Git was read.

A later separate standard-library collector must record the exact argv/environment/source identities, real child Popen.wait exit, full stdout/stderr and unexpected exceptions, and the external tool's actual exit. Proposed scientific wait is 60 seconds, with a bounded 5-second cleanup wait for this single no-subprocess scientific child; root must review the collector before authorizing it. These bounds are not an absolute limit on all filesystem I/O.

## Outputs and failure handling

Success produces records.jsonl with all 91 cases, checks.jsonl with all 485 named checks, SOURCE_IDENTITIES.json, RESULT.json and MANIFEST.json. Fractions serialize as exact numerator/denominator strings. Per-case facts include full declared laws or terminal atoms, budgets, costs, optimizer weights/dual slopes, and every counterexample comparison.

The first failed assertion or unexpected exception is retained with the already written records, FAILED.json and external stderr/exit. No candidate edit, tolerance change, rerun, omission of a failing branch, or replacement of the objective is part of the authorization. Source/runtime identity failure before output creation is retained by the external collector. The current stage only writes/AST-checks candidate text; it produces no scientific pass result.
