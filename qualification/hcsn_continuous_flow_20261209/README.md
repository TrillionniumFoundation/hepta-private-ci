# Hepta continuous-boundary flow research

This study audits the existing HCSN lines and builds explicit links between
the finite-maturity He–Xiong model, regenerative neuron dynamics, endogenous
neural boundaries, differentiable composition and supplied-target editing.

Audited main: `7b19b2269f57776d464d0f5364dd601a2765ba2b`.
Draft PR: <https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8336>.
The work is a research qualification. The production checkpoint is unchanged.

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
| Complete half-line regenerative cell | `math/hx_regenerative_cell/` | Matched/independent costs, event counts, finite-time activity and parameter semantics |
| Cost to boundary to flow | `math/hx_cost_boundary/FINDINGS.zh-CN.md` | Qualified local inverse, state channels and complete reset-history cost derivatives |
| Actual first-order BP network | `math/hx_boundary_network/FINDINGS.zh-CN.md` | Two boundary layers, 26 trainable coordinates, real Torch gain and affine chains |
| Smooth admissible parameters | `math/hx_admissible_map/` and `math/hx_admissible_map_v2/` | Original fused-coordinate results plus the different margin-preserving F64-compatible family |
| Continuous physical-time derivatives | `math/finite_renewal/` and `learnable_dynamics/` | Finite renewal and prescribed moving-corridor qualifications |
| Reflected readout | `math/reflected_channel_parameter_jvp_v2.py` | A separate reflected-wall model, including age/release and supplied-mass tangents |
| Supplied internal targets | `notes/hcsn_direct_edit_with_trainable_gains.md` | Direct constrained solve of controller weights and both gains |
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

Large raw arrays, immutable task inputs, full execution receipts and failed
attempts accompany the Chinese research report. Repository-backed files are
referenced there by exact path, size and SHA256 instead of duplicating a
complete checkout. Public result summaries omit runtime account details.
