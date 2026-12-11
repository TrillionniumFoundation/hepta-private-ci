# HCSN repository audit notes, 2026-12-06

Prepared by the independent repository audit workstream for the active research task.
This is a source/report review. Numbers from previously published artifacts below
are identified as such; they are not new executions by this workstream.

## 1. Source identity and actual progress

- Main: `494689d10dde0883f9140b9ed6c42f1c97833fac`, 2026-12-03 UTC.
- Latest directly relevant HCSN branch discovered:
  `research/hcsn-continuous-network-20261205-08cd`,
  `951e6f06b6b5a0595a3714df7767426f8e71c546`.
  GitHub compare reports ahead=40, behind=0 against main.
- Its root tree: `24a2a93f6966b17ac4d369d24a302a3fb81a3c61`.
- Latest HCSN experiments are in
  `qualification/hcsn_continuation_20261205/dynamic_network/`.
  They depend on the prior original-price/reset work under
  `qualification/hcsn_reset_identification_20261204/`.
- Main's `research/` directory by itself contains only the `rrsnn_v4/hepta`
  native-owner/bridge package and is not a complete research index.
- Root `AGENTS.md` was read. It requires scoped Rust checks through `just test`,
  no modifications of sandbox configuration, and no unsolicited product docs in
  `docs/`; research qualifications fit the existing `qualification/` convention.

The current main tree has 11,575 file paths / 122,456,598 bytes according to
the already archived full byte audit. The root workstream independently
enumerated the same path/size totals this session. That inventory is distinct
from semantic review of every line. This workstream examined the relevant
operator, task, FP32, adjoint, model-family and evaluation paths in detail.

### Existing scientific results that must not be lost

1. The old complete probability-state primary task is already implemented:
   eight cells, each 26 active masses plus two refractory queue masses;
   224 stored state scalars / 216 independent simplex coordinates; 265 fitted
   scalars in a full hidden+readout training arm. The input, bias, recurrent
   and readout adjoint is implemented rather than merely planned.
2. Its original FP64 main table had HCSN MSE 0.23173663 and state-matched tanh
   0.17783754. HCSN Adam updates took 32.64096 seconds versus 5.00074 for tanh.
   These timings describe that fixed CPU implementation, not cloud lifecycle
   cost. The initial ridge baseline was weak and later openly corrected.
3. A later fixed-feature FP64 readout selection reduced HCSN error to
   1.3089977e-5, while re-fitting the trained hidden representation gave
   4.1909074e-5. This explicitly defeats a claim that the original task gains
   required hidden BP. Very large condition numbers and readout coefficients
   made a simple FP64-to-FP32 deployment claim invalid.
4. The most recent matched FP32 protocol fits every architecture using actual
   FP32 hidden states, train-only standardization and the same eight ridge
   penalties. It seals all 12 candidates before six new populations.

| Architecture | Mean ID MSE | Mean amplitude-OOD MSE |
|---|---:|---:|
| HCSN | 0.0000375184131 | 0.00074890531 |
| Financial force, generic rewards | 0.000186207054 | 0.00346394264 |
| Generic force, generic rewards | 0.00111919436 | 0.0096936079 |
| Structured tanh | 0.00105091049 | 0.0416578914 |

These values are direct readings of
`standardized_fp32_readout/REPORT.zh.md` at the pinned HCSN commit. HCSN is
lower on all six paired populations in this particular protocol. The result
is a real positive finite example and should not be buried under the older
negative main table. Its meaning is fixed representation + fitted affine
head on one synthetic delayed query task. There was no hidden training in
this last experiment. Its fit phase for all 12 candidates was 1.216192241 s,
evaluation 12.910431843 s, both after imports. Those times cannot be compared
as an end-to-end universal training advantage over unrelated models.

## 2. Detailed implementation review

The reviewed sources include `model.py`, `experiment.py`,
`deployment_precision/backend.py`, `standardized_fp32_readout/run.py`,
`standardized_fp32_readout/verify_artifacts.py`, and the earlier
`dynamic_flux_qualification/study.py`.

### What is already correct in the inspected implementation

- The dynamic state is the complete active mass and refractory queue. There is
  no repeated replacement of the survivor distribution by its mean and no
  use of a first-event CDF as the count of all recurrent events.
- The active update is the tridiagonal killed-generator resolvent
  `v=(I-dt K)^(-1)p`, followed by explicit reset injection and queue shift.
  Its exit mass is `dt*down[0]*v[0]`. Both generator and absorption derivative
  enter the reverse pass.
- The tridiagonal transpose solve and the recurrent output feedback pullback
  have the correct orientations in `reverse_step` and `forward`.
- Rate derivatives include the negative input-to-Peclet sign, the upper
  reflecting boundary removes its outgoing rate and derivative, and the
  feedback is evaluated from the previous state as declared.
- The FP32 backend casts fixed geometry once, then performs inputs, rates,
  Thomas solves, states, outputs, normalization and readout in FP32. It does
  not merely cast an FP64 final vector. Explicit dtype checks cover these
  paths.
- The new ridge grid uses `sqrt(n*lambda)` in the augmented design and no
  intercept penalty, consistent with mean squared error + lambda times the
  weight norm. Selection occurs after coefficient conversion to FP32.
- The candidate fit path does not read test arrays, and all twelve candidates
  are sealed before generating the six declared fresh populations.

No blocking arithmetic or gradient defect was found by this source inspection.
This is not an independently executed verification of the saved hidden states.

### Important model distinction

Main's `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` is a **different model**:
24 deterministic phase cells, price-table lookup, bounded sigmoid drive,
analytic LIF hit/reset and a filtered-spike/phase readout. `HCSNPD01` stores
10,664 bytes. It has no stochastic active-density/refractory distribution.

Main's timing and candidate/adoption interfaces do not thereby establish
production integration of this new full-law eight-cell network. The existing
candidate training receipt also has its own BP-specific contract. Any new
readout-only or reset-likelihood learner needs an accurate model-family and
training-method identity, not a renamed existing artifact.

## 3. Remaining research blockers, made concrete

### A. The force/readout experiment is not yet a complete factorial

The code has financial force + financial rewards, financial force + generic
rewards, and generic force + generic rewards. It lacks generic force +
financial rewards. Consequently it cannot isolate the force-by-readout
interaction or support the full two-by-two question proposed by its own
`TRAINABLE_DYNAMIC_CONTRACT.md`. Adding the missing arm in a successor study
is a small, worthwhile extension; preserve the old arms unchanged.

### B. The generic force has an initialization/time-scale confound

`generic_force` sets `force=x`, keeping the same input/bias/recurrent draw as
the original financial force. The original is
`x + .1*equity + .6*loss^2/(loss^2+.03^2)`.
Those forces have different equilibria and memory/exit time scales. Holding
the neural initialization fixed is a useful controlled intervention, but is
not a tuning-matched claim about all generic dynamics. The previous generic
force's tiny FP64 feature variance and severe FP32 relative perturbation may
reflect this operating regime.

Measure active/refractory occupancy, output variance, effective rank, drive
saturation and task-horizon memory sensitivity. An optional separate
train-only gain/bias calibration can give each force the same tuning budget;
it should be specified before looking at that successor's test data.

### C. The latest positive result has a narrow timing distribution

`data` writes a at steps 0:4, b at a random start from 14 through 20 for four
steps, query at 30:40, and evaluates at step 40. The reported OOD only
multiplies a, b and target amplitudes by 1.5. It does not change the semantic
query, overall delay, sampling interval, event density or task family.

Next independent tests should vary arrival time and delay, include a genuinely
later message, and preserve labels when only the physical observation grid
is refined. Fresh random episodes of this already inspected generator are
new samples, not a new task-level test or a blind study design.

### D. The finite recurrence is not invariant under time subdivision

Backward Euler satisfies `(I-hK/2)^(-2) != (I-hK)^(-1)` in general. There is
also a queue endpoint effect: with L queue slots at step dt, the earliest
repeat event is `(L+1)*dt`, not `L*dt`.

The earlier two-cell qualification already compares dt=.01,.005,.0025 with
fixed physical refractory duration. Thus it would be inaccurate to say the
repository has no mesh-refinement evidence. The still-missing question is
the **eight-cell selected task readout** under the same physical input,
refined dt, corresponding L, and consistent observation/release semantics.
State trajectories may converge while a highly conditioned head amplifies
the remaining small differences.

### E. Numerically stable state does not ensure a stable task output

Latest selected HCSN heads have normalized design condition numbers about
2.63e5–8.67e5 and maximum coefficients 205–336. The maximum probability
mass drift near 1e-6 is not a bound on prediction error. Readout noise,
input perturbation, solver roundoff, temporal refinement and alternative
valid accumulation orders should be evaluated against the same frozen head.

The current independent artifact verifier recomputes standardized heads from
archived features and checks four final state examples. It explicitly does
not re-run the encoder. A small independent complete forward using a dense
linear solve and the same rates is useful evidence and is not duplicated by
the existing artifact-only checks.

### F. Readout learning is not hidden representation learning

The closed-form block is useful and real. It does not infer new encoder
features for arbitrary multimodal tasks. Updating force parameters, moving
boundaries, reset distributions, and recurrent weights changes the design
features and can invalidate the previous exact readout solution. A useful
comparison needs a matched objective, validation budget, observed quality,
feature-extraction cost and complete update/verification/rollback time.

The latest adjacent WSP evidence also retains failure cases outside its
training constraints. The finite-domain safe Q edit is not a general
distributional retention theorem. See the HCSN branch's
`reports/audit/LATEST_BLIND_AND_QWEN_REVIEW.zh.md` for fixed result identities.

## 4. Suggested successor protocol

Keep the existing package immutable. A new, source-pinned package can answer
the following finite questions with a modest CPU run before any larger GPU
campaign:

1. Full 2x2 force/reward control plus the existing structured tanh, same
   24-dimensional output and 25-scalar standardized head, same eight lambda
   grid, new declared model/data seeds, complete candidate sealing before
   evaluation. Distinguish fixed-initialization control from calibrated
   operating-point control.
2. Reproduce the current generator as an ID reference, then evaluate longer
   silence and a later second message with an independently specified label.
   Preserve each message's physical duration and query semantics. Archive
   actual a,b,query,timing so labels can be checked without the generator.
3. For a fixed selected head and a small common set of physical paths, compare
   dt, dt/2, dt/4 with the same physical refractory h and zero-order-held
   driving input. Report every condition even if the task score deteriorates.
4. Separate hidden-state/feature drift from normalized-head amplification;
   retain per-feature scales, singular spectra, state invariants, outputs and
   both prediction differences and actual task error.
5. Independently reconstruct several complete trajectories with dense solves;
   compare against the tridiagonal implementation using declared numerical
   tolerances and prediction error, rather than requiring bitwise agreement
   between mathematically equivalent floating-point implementations.

This closes well-defined scientific questions. It should not be called a
complete large-model, multimodal, production, or twenty-hour research result.

## 5. New operating-regime diagnostic and main-tree cross-check

A small independent exploratory probe has now been executed. It uses the
existing 26-bin model, the original reset distribution, dt=.025 and 40 steps
(one physical second), and replaces neural feedback with a constant drive.
It uses no task labels, fitting, candidate selection or test data. The first
interactive probe was subsequently repeated once to archive its source and
result in the successor's `baseline_operating_point/` directory.

| Fixed drive u | Physical input I | Financial-force expected events | Generic-force expected events |
|---|---:|---:|---:|
| -30 | 0.5723076923 | 0.08939626490 | 5.07401302e-9 |
| 0 | 0.48 | 0.1867648344 | 1.60409822e-7 |
| 30 | 0.3876923077 | 0.2981157491 | 4.89671721e-6 |

All observed mass errors were below 1.8e-15 and no negative mass was observed.
The mean event count includes repeated resets under the specified discrete
law, rather than only first-hit probability. The archived measured interval
after imports was 0.5226582200 seconds and is not a network training benchmark.

The original financial force has grid minimum 0.5056164143 at x=.4. Its
constant-drive operating interval spans the previously identified threshold
region. Generic H(x)=x instead has a stable deterministic interior equilibrium
x=I for every I in this interval and almost no first-second event mass. Thus
the control does not match the operating regime even though stored state,
random weights, features and trainable scalar counts are matched. This is a
specific identified confound, not merely a hypothetical objection.

A reasonable next control uses the generic saddle-node normal form, with
minimum, location and curvature fixed from the financial geometry without
task labels. That asks whether the effect is explained by a comparable local
threshold geometry. It is an informed control rather than a wholly independent
architecture or a trained SNN benchmark.

The fully materialized main tree was also searched for HCSN, first-passage,
rollover and free-boundary code references: 61 matching files under `codex-rs`,
`scripts` and `qualification`, including 16 neuron, 13 agentd, 7 automation,
6 contracts and 3 learning-artifact files. Relevant additional source reads
confirm the original-family boundary:

- `hepta-learning-artifacts/src/hcsn_candidate.rs` requires
  `TaskLossBackpropagation` and 2–16 logical cells for its specific training
  receipt. Readout-only fitting is not that receipt type.
- `hepta-agentd/src/hcsn_pen_model.rs` verifies an HCSNPD01 family/lineage and
  returns prediction authority `DENY_ALL`; this does not mean inference fails.
- `hepta-automation/src/hcsn_job.rs` supplies immutable supervisor identities
  and receipts, while adoption belongs to a different owner.
- `hepta-neuron/src/hcsn_shadow_readout.rs` explicitly distinguishes legacy
  initial-active risk from full-population risk in its seven-feature frozen
  readout interface. Neither family automatically implements the current
  full-law probability-state research network.

## 6. Source links

- [Pinned latest HCSN tree](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/951e6f06b6b5a0595a3714df7767426f8e71c546)
- [Latest FP32 report](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/REPORT.zh.md)
- [Full dynamic contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/TRAINABLE_DYNAMIC_CONTRACT.md)
- [Original main network report](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/PRIMARY_REPORT.zh.md)
- [Main native Pen phase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)
