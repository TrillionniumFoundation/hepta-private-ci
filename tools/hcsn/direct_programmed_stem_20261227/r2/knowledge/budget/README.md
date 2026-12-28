# Direct finite policies with exact budget feasibility

This module compiles explicit, known two-state dynamics into conditional policy
weights. It closes the specific R2 v1 gap where the reported budget margin did
not constrain the selected action. It uses no examples, gradients, optimizer,
teacher outputs, or GPU weight updates. It is a small finite decision operator,
not a language model, unknown-world learner, or billion-parameter foundation.

## Interface and persisted weights

```python
from fractions import Fraction
from budget_policies import compile_budget_policies, restore_budget_policies

policies = compile_budget_policies(finite_control_generation)
decision = policies.evaluate((0.1, 0.9), Fraction(3, 50))
tree = policies.plan(decision["policy_index"])
snapshot = policies.snapshot()
restored = restore_budget_policies(snapshot, finite_control_generation)
```

Horizon is an integer in `[0, 3]`. Belief is a two-probability list, tuple,
array, or `fc.Belief`. Budget is a Python integer, finite real, `Fraction`, or
`{"numerator":"...","denominator":"..."}` with canonical decimal strings,
positive denominator, and at most 2,048 bits per rational component. A float
means its exact stored binary value; it does not mean the decimal numeral
printed by `repr`.

`evaluate` returns `action`, `value`, `root_scores`, `policy_index`,
`max_cost_exact`, `max_cost`, `remaining_budget_exact`, `feasible_policy_count`,
`feasible_policy`, `already_overspent`, `horizon_decisions`, and `model_identity`.
`root_scores` has keys `hold`, `emit`, `stop`; `None` means that root has no
feasible complete conditional tree. `max_cost` is a float display only.
Feasibility always uses `max_cost_exact`.

Negative remaining budget admits no policy. The result returns terminal `stop`
as recovery, all root scores `None`, zero feasible policies, and
`feasible_policy=False`. It does not claim to repair past overspending. Zero
budget may admit useful actions with exactly zero cost.

Immutable `levels[h]` contain `alpha`, `actions`, `children`, and `costs`.
Action integers are `0=hold`, `1=emit`, `2=stop`. Table rows are ordered stop,
hold, emit, then child indices, so exact floating ties prefer stop. For a
downstream quantized root decision, extract that root's own feasible row and
path cost; do not reuse another root's selected policy index. All arrays are
immutable bytes-backed NumPy arrays; costs are immutable Fractions.

`snapshot` persists every alpha, action, child, and cost table, source generation
identifier, content identities, and input tensor digests in bounded JSON.
`restore_budget_policies` validates exact canonical equality against freshly
compiled declared-law weights, then constructs new inference arrays from the
persisted values. This is integrity checking, not caller authentication.
**The exact recompilation check is not a cross-platform portability guarantee.**
NumPy kernels can differ by an ULP across machines; the separate portability
diagnostic investigates this limitation without changing this frozen module.

`save(directory)` writes actual `weights.npz`, rational `costs.json`, and a
manifest. The default H3 object stores 1,531 float scalars (1,492 alpha entries
and 39 declared tensor entries), 2,238 integer action/child slots, and 746
rational costs across levels 0–3. Policy expansion is counted explicitly and
is not additional learned knowledge.

## Finite-horizon guarantee

There are two hidden states, observations `quiet`/`active`, actions `hold`/`emit`,
and terminal `stop`. For root action a with observation-conditioned children,

\[
\alpha_{a,\pi_0,\pi_1}=r_a+d_a\sum_o P_a\operatorname{diag}(E_{\cdot o})\alpha_{\pi_o}.
\]

Current-state net utility is received first, followed by state transition,
observation, and discounted continuation. Stop has zero utility and cost.
Complete tree counts satisfy `n_0=1`, `n_h=1+2*n_(h-1)^2`: **1, 3, 19, 723**.

Worst-branch cumulative undiscounted cost satisfies

\[
C(a,\pi_0,\pi_1)=c_a+\max(C(\pi_0),C(\pi_1)),\quad C(\mathrm{stop})=0.
\]

Because costs are nonnegative, `C<=B` is equivalent to both children being
feasible under `B-c_a`. Induction proves equivalence of exhaustive tree
filtering to budgeted Bellman recursion. Every structural observation branch
is covered, including zero-probability branches. Stopping unreachable branches
preserves expected value, so this contract does not remove an achievable
optimal value. Feasibility is rational-exact; utility is computed in binary64.

Increasing budget enlarges the feasible set. Componentwise action-cost
increases, with dynamics/gross utility/discount fixed, shrink feasibility and
cannot improve any fixed policy's utility. The qualifier checks both
monotonicity properties and verifies byte-for-byte retained physical tensors.

The guarantee is for declared future action-cost profiles and at most three
decisions. A provider may record different realized power/resources and debit
their observed costs, but must mark such profile mismatches. This does not
guarantee arbitrary unknown future costs. Rolling three-step replanning is not
whole-episode optimality. With nonnegative exact ledger debits and actual costs
equal to declared profiles, each feasible next root preserves budget feasibility.
Useful zero-cost actions can continue indefinitely.

## Rounding boundary and price edits

Three exact stored binary64 costs `0.02` sum to more than stored binary64 `0.06`
by `1/2**58`, even though the rounded sums can display identically. The full
three-hold tree is excluded for a float budget `0.06` and admitted at its exact
rational path cost. Therefore a provider must sum each realized binary64 cost
as a Fraction; its float display must not govern feasibility. A later price
edit or rollback changes future policy weights while preserving historical
physical spending.

## Reproducible qualification

From the repository root:

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 \
  tools/hcsn/direct_programmed_stem_20261227/r2/knowledge/budget/qualify_budget.py \
  --out /absolute/path/to/a/new/output
```

An isolated source copy can use `--upstream /directory/containing/finite_control`
to load the existing unchanged `finite_control.py` and `phase_primitives.py`.
The qualifier rejects an existing output directory and Python `-O`.

Reference one enumerates nested Python trees and evaluates scalar
state/observation expectations. Reference two implements budgeted Bellman
recursion in belief space without alpha tables or policy enumeration. Five
literal laws include default, higher prices, zero prices, deterministic
observations/transitions, and all-zero ties. It tests every distinct tree-cost
threshold, adjacent exact rational and binary64 values, 21 beliefs, and every
horizon from zero through three.

The recovered-source local run passes 3,730 alpha vectors and exact path costs,
6,930 belief/budget combinations, 16,149 root-utility comparisons, 2,142
cost-edit monotonicity cases, and 22 malformed-input rejection cases.
Maximum normalized utility discrepancy is `2.523412683207394e-16` against a
fixed `2e-12` limit. It also checks snapshots, immutable arrays, zero-cost
admission, negative-budget recovery, deterministic ties, and exhaustion along
every selected observation branch. The first local run produced the same
counts before the scratch tree unexpectedly disappeared; its lost files are
not presented as recovered evidence. The new qualification artifacts are a
fresh completed rerun from the exact frozen source SHA.
