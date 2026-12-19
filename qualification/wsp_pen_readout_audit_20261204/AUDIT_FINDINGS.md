# Hepta Neuron: current-source audit and actual checkpoint experiment

Observed source: `TrillionniumFoundation/hepta-private-ci` main at
`494689d10dde0883f9140b9ed6c42f1c97833fac` (2026-12-03). Audit performed 2026-12-04.

## Main finding

An actual committed 24-cell HCSN PenDigits checkpoint has a repairable readout
bottleneck. Keeping its normalization, analytic price table, input embedding,
dual-channel gains, First-Passage/Reset calculation and all recurrent physics
unchanged, supervised closed-form ridge editing improves accuracy on the original
official test split from 82.3328% to 85.3345%. Conventional cross-entropy head gradient
fitting reaches 92.8245% on exactly the same frozen features. This evidence
supports diagnosing and changing a small head before retraining the full network;
it does not support replacing all gradients with direct editing.

This checkpoint is the repository's HCSN PenDigits fixture. It is not a HeptaTrader
checkpoint. No result here measures financial return, live-agent performance,
full-network BP, large-model weight comprehension or production adoption.

## Actual source vs earlier research status

The November 27 summary is stale as a description of the whole current repository.
Current main contains 20 WSP/HCSN qualification directories dated December 1–2,
including analytic belief construction, homogeneous belief circuits, first-hit
memory, boundary transport, reset resolvents, finite-DAG policy guards and
terminal-score permutation. Their guarantees differ; some are explicitly drafts.

| Requested module | Actual current implementation and editable surface | What is established / remains open |
|---|---|---|
| State representation | `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs`: 24x2 input embedding, 24 biases, 24 voltage/filter states; 48 features (temporal mean + final output), 10x48 readout + 10 intercepts | Real fixture and full replay verified below; old SmallHCSN odd-tick finding cannot be assigned to this different model. Linear head fixes improve this checkpoint. |
| First-Passage / Reset | Same file analytically solves deterministic threshold hit, resets to zero and advances remaining time. Bounded drive <=1.85 ensures at most one hit in each dt=0.2 step. | No First-Passage/Reset weight defect was established here. The calculation is code/constants, not a separately learned tensor. `qualification/wsp_reset_resolvent_20261201` supplies a separate restricted component law, not full closed-loop network value. |
| Call / Put dual channels | Same file contains two 1,025-point price curves and two 24-wide softplus gain vectors. Their signed difference drives a sigmoid current. | Both numerical channels exist, but this classifier experiment establishes no financial option-position meaning or learned trading payoff head. |
| Belief | `qualification/wsp_analytic_belief_program_20261201/native_belief.rs` performs interval forecasting from supplied transition/emission tables and completed observations. Homogeneous-belief qualifications compile separate circuits. | These are genuine new analytical mechanisms. They are not an independently learned Belief head in the PenDigits checkpoint. Supplied-law correctness must not be called identified real-world belief correctness. |
| Continuation Q | `hcsn_shadow_readout.rs` receives a supplied `continuation_value` feature; legacy alias is `call`. `qualification/wsp_exact_policy_guard_20261202` computes baseline Q and Bellman optimum on a supplied finite DAG. | No learned Q tensor in this PenDigits checkpoint. Exact-DAG correctness is conditional on the supplied law; it does not prove physical-law fidelity or checkpoint adoption. |
| NDU value control | `codex-rs/hepta-control-plane/src/planner_weight.rs` already composes verified WSP evidence and cost observations into a two-candidate NDU comparison. | Missing pricing is explicitly `Unpriced`. The result explicitly leaves all-state net noninferiority and global weight-space optimum false. A new subsystem should connect these existing owners rather than invent a duplicate NDU planner. |

`continuous_time.rs` is a time/clock contract and integration planner, not the
numerical neuron kernel. `hcsn_shadow_readout.rs` is another separate seven-feature
model profile. It distinguishes `LegacyStepInitialActiveRisk` from
`PhysicalStepFullPopulationRisk`, and accepts only the former for the pinned
legacy producer. Its fourth column is initial-active first risk plus immediate
wall jump, not full-population risk. The legacy `call` column is a continuation
value. Treating these names as six trainable semantic heads would be incorrect.

The newest `wsp_terminal_permutation_math_draft_20261202/INTERFACE.md` explicitly
says source draft only: no compilation, model forward or private cohort run by
its author. Written controls are not execution evidence. The exact finite-DAG
guard README likewise separates synthetic mathematical controls from checkpoint
mutation and model-use authorization.

## Checkpoint and replay provenance

Original model:
`codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin`, exactly 10,664 bytes.

SHA256: `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.

The official UCI PenDigits archive was downloaded from
<https://archive.ics.uci.edu/static/public/81/pen+based+recognition+of+handwritten+digits.zip>.
Its SHA256 exactly matches the pinned fixture document:
`1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`.
The original split has 7,494 training examples and 3,498 test examples.

An independent C/libm scalar implementation was compiled with explicit `fmaf`
and `-ffp-contract=off` to reproduce the Rust F32 operation order. It reproduced
all eight frozen fixture rows with zero logit error and exact event counts.
The full 3,498-example PENLOG01 output was byte-for-byte equal to the previously
frozen full-output hash:
`cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb`.
This is stronger than comparing aggregate accuracy and avoids silently replacing
the original physical model with an approximate Python feature generator.
This establishes scalar output parity with the frozen Rust reference on this
dataset. The edited candidates were run through the complete C scalar forward;
this audit did not independently compile and execute the current Rust model for
each candidate, or establish GPU/ATen implementation parity.

The baseline augmented 48-feature matrix has condition number 1,405,530.
Original readout weights range from -19,673 to 11,660 and intercepts from -16,106
to 22,486. These numerical facts motivated a conditioning diagnostic, but
conditioning alone is not a causal explanation of all model errors.

## Locked experiment and original official test results

`EXPERIMENT_PLAN.md` was written before candidate test evaluation. All fitting,
standardization, lambda selection and stopping used the original training set
only. Three stratified internal splits (seeds 17,29,43) selected settings; final
models were refit on all training rows and serialized to original F32 geometry.
Every candidate was evaluated through the complete scalar model. The entire
encoder prefix and every produced test feature remained byte-identical.

The official test split had already been used for the repository's baseline
evaluations, and its baseline score and frozen output identity were observed
before this plan. It is held out from this new fitting and hyperparameter
selection, but it is not a newly collected blind cohort or evidence independent
of the checkpoint's earlier model-selection history. That historical selection
history has not been reconstructed. The internal validation rows also belong to
the original encoder's training set, so those splits isolate readout fitting,
not encoder generalization. Subsequent protected-head exploration used only a
new split inside training and was never evaluated on the official test set.
The immutable original plan and candidate seal are retained without retroactive
changes; a fresh unseen cohort remains necessary for an adoption claim.

| Method | Official test correct / 3498 | Accuracy | Corrected old errors | Broken old successes |
|---|---:|---:|---:|---:|
| Original checkpoint | 2880 | 82.3328% | — | — |
| Closed-form ridge, seeds 17/29 (lambda=1e-6) | 2985 | 85.3345% | 224 | 119 |
| Closed-form ridge, seed 43 (lambda=1e-5) | 2986 | 85.3631% | 224 | 118 |
| Same-objective MSE L-BFGS, seeds 17/29 | 2986 | 85.3631% | 224 | 118 |
| Same-objective MSE L-BFGS, seed 43 | 2980 | 85.1915% | 221 | 121 |
| Cross-entropy L-BFGS head, all selected lambda=1e-4 | 3247 | 92.8245% | 419 | 52 |
| Equal-norm random raw-head changes, fixed controls | 364 | 10.4059% | varies | varies |
| Original weights, F64 head accumulation only | 2879 | 82.3042% | — | — |

For the representative ridge candidate, the paired accuracy gain is 3.0017
percentage points (2,000 paired-bootstrap 95% interval [1.9726,4.0602] pp).
The exact paired McNemar p-value is 1.5263e-8. For the CE-head candidate the gain
is 10.4917 pp (interval [9.3189,11.6073] pp); the paired p-value is 2.4758e-72.
These per-example intervals do not account for unknown writer-level clustering
or dataset-selection history. They are evidence on this test set, not a universal
model-improvement probability.

All fitted candidates changed 490 F32 head words. The total model has 2,664 words;
the untouched prefix includes nontrainable normalization/price-table values, so
490/2664 must not be presented as a fraction of trainable parameters. Duplicate
selected hyperparameters give duplicate final checkpoints: these are three
selection-split checks, not three independent model-training replications.

Ridge's raw one-hot MSE improves 3.7005 to 0.03486, but its raw-logit cross-entropy
worsens 0.59375 to 1.76815. CE fitting improves cross-entropy to 0.23863 while its
one-hot MSE becomes 45.0088. Both changes are expected because the objectives and
logit scales differ. Accuracy alone therefore cannot serve as a complete adoption
gate; probability calibration and the eventual NDU objective matter.

Representative checkpoint hashes:

- Ridge: `3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411`.
- Matched MSE L-BFGS: `90024d0d487c8364470770bc9ea36f05d87e2ee0a47de5b82556a84e89d02652`.
- CE L-BFGS: `62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335`.

Ridge final solves took approximately 0.018–0.058 seconds in the observed shared
CPU environment; full test forwards took about 0.05 seconds. The MSE L-BFGS fits
used 1,000 iterations and 1,064–1,066 objective calls; CE fits used 300 iterations
and 323 calls. Both iterative methods reached the predeclared iteration cap,
so these are budgeted baselines, not a claim about their asymptotic optimum.
Observed times fluctuated with shared-machine contention and are not a reliable
hardware speed-ratio benchmark. Hyperparameter search, source replay and test
verification costs are separately retained in JSON; a kernel solve time is not
the total edit lifecycle cost.

## What follows mathematically

For frozen features Phi, squared-error fitting with ridge is a convex quadratic:
`W*=(Phi^T Phi/n + lambda I)^(-1) Phi^T Y/n`, with centering handling intercept.
The implementation solves the linear system rather than explicitly inverting it.
This gives a global optimum for this specified head objective. It neither finds
a global optimum of the entire nonlinear network nor reads semantic circuits
from raw weights without data.

If two histories collapse to the same frozen representation but require different
actions, every edited readout still maps them to the same output. No readout-only
weight edit can resolve that alias. First-hit history or future-information value
may require additional state, a modified observation law or new features. This
matches the separate first-hit-memory qualification's explicit new joint schema;
it must not be marketed as a repaired unchanged checkpoint.

For a supplied finite acyclic decision law, exact baseline advantages
`A_pi(s)=Q_pi(s,pi'(s))-V_pi(s)>=0` imply all-state value improvement by backward
induction: `Delta(s)=A_pi(s)+sum_j w(s,pi'(s),j) Delta(j)`. Current main already
implements this in the exact policy guard. The proof requires the same law,
nonnegative weights and correctly charged edge costs. A better local readout or
terminal prediction alone does not establish those hypotheses.

## Concrete next integration boundary

### Exact preservation feasibility and F32 deployment check

A follow-up fixed in `FOLLOWUP_PLAN.md` used only original training data. The
first 49 augmented F32-feature rows form a 49x49 rational matrix. Exact modular
elimination at prime 2,147,483,647 gives determinant 425,030,110, with no row swaps.
Because all denominators are powers of two, this nonzero finite-field determinant
proves full rank over the rationals. Requiring every original affine output on
all 7,494 training rows to remain exactly unchanged therefore forces every head
delta to zero. This is a statement about real-arithmetic affine scores; it does
not claim that class-decision preservation is impossible or that all F32 rounding
collisions have been ruled out.

On a new internal training split, projected edits protected 10, 20 or 40 original
fit rows in real arithmetic. Their protected residuals were below 7e-14, but
serialization and the complete F32 forward still changed protected logits by up
to 0.0146484, 0.0087891 and 0.0097656 respectively. Internal validation accuracy
fell from 86.9913% to 63.9760%, 70.5137% and 84.3229%. Protecting 49 independent
rows left nullity zero and reproduced the unchanged checkpoint. None of these
new exploratory candidates was evaluated on the official test set. The result
shows why an algebraic projection check cannot replace serialized forward and
task-retention gates.

The same-objective audit also computes distance to the exact convex optimum
using the nonnegative quadratic difference form, avoiding subtraction of nearly
equal objective values. At lambda=1e-6 the optimal training loss is
0.1442578745001018. The serialized ridge objective gap is 1.8312e-8; the serialized
1,000-step MSE L-BFGS gap is 1.4224e-4. Their serialized gradient infinity norms
are 1.0687e-4 and 3.3470e-4. The latter includes F32 quantization; the pre-serialization
optimizer receipt has gradient infinity norm 2.3170e-4. The corresponding head
Hessian condition number is 309,966. Thus the solver comparison is close in
classification, but the capped gradient solve was not exactly converged.

### Complete fixed-run cost and exact rollback

The unchanged original experiment was replayed once for timing; all candidate
SHA256 identities matched the first run. Its complete wall time was 17.1696 s,
including all three fixed training splits, all 36 ridge and nine CE validation
fits, nine final nonrandom fits, three random controls, candidate serialization,
all full test forwards, metrics and 2,000-sample paired bootstraps. Separately,
the initial full physical feature/replay-packet pass took 0.3457 s. Source download
and analysis time are not measured in these figures.

Representative seed-17 measured scopes are:

| Method | Training-only hyperparameter fits | Final fit | Complete model test forward |
|---|---:|---:|---:|
| Closed-form ridge | 0.1006 s | 0.0106 s | 0.0531 s |
| Same-objective MSE L-BFGS | shared 0.1006 s ridge selection | 1.9291 s | 0.0470 s |
| CE L-BFGS | 1.9613 s | 1.3389 s | 0.0493 s |

Across the complete run, metric calculation took 0.0973 s, paired-bootstrap
calculations 0.7324 s, and unallocated loading/selection/serialization/control
overhead 0.0728 s. These shared scopes should not be dropped from lifecycle
accounting or silently charged three times to one method. Timings are measurements
on a shared CPU host, not a guaranteed production speedup. The initial plan hash
is `5ce7209d08f75736fbff79d5244df7fc7fc87fb292345fa03e1520d994c2aa7b`;
its creation before candidate test evaluation is also visible in the tool history.
The original first-run seal is retained separately from the timing replay.

`verify_edit_domains.py` verifies the three representative candidate files and
their exact little-endian word patches. Each changes exactly words [2174,2664),
leaves the first 8,704 container bytes unchanged, reproduces the complete expected
candidate SHA256, and reverses to every original byte. Corrupt source bytes and
out-of-domain patches are rejected. This is an offline immutable artifact check,
not a claim that production automatically rolls back a deployed model.

Cache validated physical features once, diagnose whether the error can be fixed
within their span, and offer both closed-form editing and small-head gradient
fitting under one total-cost budget. A candidate must bind source checkpoint,
feature provenance, target objective, mask, all chosen hyperparameters and held-out
evaluation. Forward through the real model after serializing the patch. Supply
both quality and observed lifecycle cost to the existing `planner_weight`
comparison. Keep exact rollback and selection ownership in the existing runtime
artifact owner; this experiment did not activate a live candidate.

The remaining scientific blockers are independent trading/agent datasets,
stateful/First-Passage-specific causal interventions, calibrated probabilities,
full-network BP comparisons under equal total budgets, and preservation of old
tasks rather than average accuracy alone. They are not closed by this benchmark.

## Reproduce

Requirements: C compiler, Python 3, NumPy, SciPy, scikit-learn. From the qualification
directory inside a repository checkout, the input helper copies the model and
eight-row fixture from `codex-rs/hepta-neuron/fixtures/`; otherwise it attempts the
fixed GitHub revision URLs, which require repository access. It downloads the
original public UCI ZIP. It verifies all three SHA256 values and refuses existing
differing files. The original fixture is also retained as a base64 API response.

```sh
python3 download_inputs.py
gcc -shared -fPIC -O2 -ffp-contract=off pen_scalar.c -o pen_scalar.so -lm
OPENBLAS_NUM_THREADS=1 python3 pen_probe.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 pen_edit_experiment.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 protected_head_audit.py
python3 verify_edit_domains.py
```

`probe_result.json` contains replay identity, `candidate_seal.json` contains the
plan digest and fitting/validation receipts, `experiment_results.json` contains
full test metrics and paired controls. `candidates/` contains separate immutable
candidate files; none replaced the original model or any remote production file.
