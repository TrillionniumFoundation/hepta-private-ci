# Hepta continuous-boundary flow research

This study audits the existing HCSN lines and builds explicit links between
the finite-maturity He–Xiong model, regenerative neuron dynamics, endogenous
neural boundaries, differentiable composition and supplied-target editing.

Source model: Zhiguo He and Wei Xiong, *Rollover Risk and Credit Risk*,
Journal of Finance 67(2), 391–430 (2012),
[published author copy](https://www.princeton.edu/~wxiong/papers/rollover.pdf),
[DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x).
The neural regeneration and communication constructions have their own
stated boundary conditions and assumptions.

Audited main: `7b19b2269f57776d464d0f5364dd601a2765ba2b`.
Draft PR: <https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8336>.
The work is a research qualification. The production checkpoint is unchanged.

## December 10 research update

[Sequence, dual-contact, weight-editing and deployment results](SEQUENCE.md) includes the fixed-objective shared boundary, its dynamic counterexample, the native PenPhase comparison, the same-network training experiment and the latest reproducibility index. Historical tables below refer to their own snapshots.

## Read first

- [Reproduction instructions](REPRODUCE.md) give the exact layouts, frozen
  inputs, source manifests and separate read-only evidence audits.
- [Blocker register](evidence/BLOCKER_REGISTER.json) states each mathematical
  or experimental scope and the remaining acceptance requirement. The
  original broad goals are not all marked closed.
- [Model composition review](notes/hcsn_model_composition_review.md) explains
  why the different prior processes cannot share value functions merely
  because they use the same Call/Put terminology.

## Mathematical and implementation map

| Component | Entry | Main meaning |
|---|---|---|
| Original finite-maturity pricing and fixed-V conditioning | `math/hx_price_gradient_v4.py` | Stable boundary geometry and full financial-parameter reference derivatives |
| Global matched-reset verification | `notes/hx_matched_reset_global_optimality.md` | Same-generator complete HX cash flow with all-policy verification in a sufficient domain |
| Positive-cost phase | `notes/hx_global_external_cost_phase.md` | Unique finite threshold below Kmax and optimal nonintervention above Kmax |
| Global scalar phase reference | `math/hx_global_cost_phase/FINDINGS.zh-CN.md` | Independent log-cost interface, three phase exponents, separate value/derivative representability |
| Phase-regular feedback | `notes/hcsn_global_phase_feedback.md` | A sufficient globally C1 stationary block, with transformed risk when required |
| Long-run firing | `notes/hcsn_long_run_activity.md` | Drift-dependent renewal classification; finite-time and stationary-rate phase limits differ |
| Complete half-line regenerative cell | `math/hx_regenerative_cell/` | Matched/independent costs, event counts, finite-time activity and parameter semantics |
| Cost to boundary to flow | `math/hx_cost_boundary/FINDINGS.zh-CN.md` | Qualified local inverse, state channels and complete reset-history cost derivatives |
| Actual first-order BP network | `math/hx_boundary_network/FINDINGS.zh-CN.md` | Two boundary layers, 26 trainable coordinates, real Torch gain and affine chains |
| Smooth admissible parameters | `math/hx_admissible_map/` and `math/hx_admissible_map_v2/` | Original fused-coordinate results plus the different margin-preserving F64-compatible family |
| Continuous physical-time derivatives | `math/finite_renewal/` and `learnable_dynamics/` | Finite renewal and prescribed moving-corridor qualifications |
| Reflected readout | `math/reflected_channel_parameter_jvp_v2.py` | A separate reflected-wall model, including age/release and supplied-mass tangents |
| Supplied internal targets | `notes/hcsn_direct_edit_with_trainable_gains.md` | Direct constrained solve of controller weights and both gains |
| Executed supplied-target edits | `math/hx_direct_gain_edit/FINDINGS.zh-CN.md` | Finite convex QP and actual edited fixed points, including numerical error accounting |
| Composition of approximate edits | `notes/hcsn_boundary_edit_composition.md` | Layerwise error propagation and a convex sufficient domain for stationary circuits |
| Fixed analytic dictionary | `notes/HCSN_ANALYTIC_DICTIONARY_APPROXIMATION.md` | Classical dense fixed features with a completely BP-free trainable linear combination |

## Fair frozen-feature solver comparison

`ce_head_solver/` contains the operationally corrected 18-fit comparison of
explicit-gradient Newton-CG, real-autograd Newton-CG and converged LBFGS on
the same CE objective. `ce_head_paired_timing_v2/` contains the registered
48-fit AB/BA repeat protocol. `tools/` contains saved-array audits and a
create-only evidence-source restorer.

The 24 timing pairs have autograd/analytic CPU-time geometric mean
1.12004628. All 18 original fits converge and all same-lambda solver pairs
have identical native argmax vectors. This concerns a small frozen-feature
head on a shared CPU; it does not measure full HCSN representation training.

## Results that must remain visible

- Original near-boundary relative-precision failures and genuine negative
  continuation values are retained.
- Reflected-readout v1's 27 failed relative checks and the two CE tensor-layout
  failures remain part of the evidence.
- Admissible-map v1 passes its fused-coordinate checks but can differ by
  7.91% after ordinary F64 parameter materialization. V2 changes the family
  to enforce numerical margins; on the same raw input roster the maximum
  boundary ratio is about 3.60e9. It is not an equivalent checkpoint migration.
- Analytic global domains, finite numerical qualifications, stationary
  blocks, temporal population models and task-level training have distinct
  scopes throughout this directory.
- The log-cost scalar reference retains natural underflows and nonzero
  representable derivatives. Its smallest positive-branch cost can have a
  reconstructed relative residual of about 5.29 despite passing the declared
  absolute gate. It is not a uniform relative-accuracy inverse.
- A finite threshold does not guarantee persistent firing. Positive drift
  gives finitely many events almost surely; negative drift gives a positive
  long-run rate whose cost derivative is singular at the no-intervention phase.

Large raw arrays, immutable task inputs, full execution receipts and failed
attempts accompany the Chinese research report. Repository-backed files are
referenced there by exact path, size and SHA256 instead of duplicating a
complete checkout. Public result summaries omit runtime account details.

## Label-only readouts and mechanism ablations · 2026-12-10

The follow-up derives a convex label loss from the actual normalized cost fixed
point and implements both an explicit envelope gradient and direct QP readouts.
See [theory](math/label_theory/THEORY.md), [target reachability](math/reachability/README.zh-CN.md),
[enlarged basis](math/enriched_gain/FINDINGS.zh-CN.md), [independent task audit](math/label_audit/FINDINGS.zh-CN.md),
[unequal observations](math/geometry_review/THEORY.md), [incremental updates](math/sequential_qp/README.zh-CN.md)
and [compiled readout timing](math/native_rank/FINDINGS.zh-CN.md).

On 32 PenDigits fits, equilibrium feedback has no consistent accuracy gain over
matched static controls. The exact ordering reduction can save terminal
top-1 work; it does not replace the continuous state in subsequent layers.
The incremental sufficient-statistics speed comparison is against repeated
prefix refits, not encoder BP. Use the accompanying raw evidence overlay for
the saved-array replays. Prior failures and protocols remain traceable.

