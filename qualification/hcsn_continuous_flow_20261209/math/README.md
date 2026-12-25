# Mathematical reference packages

## Regenerative boundary operators and composition

| Package | Implemented object | Execution scope |
|---|---|---|
| [Complete HX cell](hx_regenerative_cell/FINDINGS.zh-CN.md) | Same-generator continuation, repeated first passage and parameter derivatives | Fixed half-line process and declared cost semantics |
| [Cost-conditioned boundary](hx_cost_boundary/FINDINGS.zh-CN.md) | External stationary cost to optimal threshold and finite-time flow | Local strict active domain; 2,934 checks |
| [Torch boundary network](hx_boundary_network/FINDINGS.zh-CN.md) | Four feedback cells, three affine maps and eight raw gains | Actual 26-parameter CPU F64 first-order graph; 912 numerical checks |
| [Global cost phase](hx_global_cost_phase/FINDINGS.zh-CN.md) | Finite-threshold and no-intervention phases with independent log-cost input | Three physical shapes, 60 cases; values and derivatives have separate representation semantics |
| [Direct gain editing](hx_direct_gain_edit/FINDINGS.zh-CN.md) | Joint controller and normalized-gain convex QP | Supplied internal thresholds, followed by actual physical fixed-point solves |

The global feedback and long-run firing notes are under `../notes/`.
Their mathematical constructions have separate scopes from the executed
local Torch network. A scalar analytic readout is not, by itself, a trained
temporal population or multimodal encoder.

## Sufficient-domain parameter maps

The current results for the two new parameter-map packages are linked below.
Their frozen pre-execution READMEs and source manifests retain their original
bytes; the result READMEs report completed evidence and limitations.

| Package | Current result | Scope |
|---|---|---|
| [HX map v1](hx_admissible_map/README_RESULTS.md) | Composed map passed; 7.91% separate-parameter materialization discrepancy retained | C, zeta and z_alpha at fixed financial shape |
| [HX margin map v2](hx_admissible_map_v2/README_RESULTS.md) | 4,721 checks and all 46 actual float64 boundary-entry calls passed | A different sufficient family with numerical margins |

**V2 is not a lossless repair at identical coordinates.** Its maximum saved
same-coordinate boundary ratio v2/v1 is approximately **3.60e9**. The old
small-numerator cases are moved substantially by the new family. Neither
package establishes equivalent network behavior, trained-model quality,
multimodal scaling, or a training-speed advantage.

The frozen [external-cost boundary package](hx_cost_boundary/README.md) and
[HX regenerative cell](hx_regenerative_cell/README.md) have their own protocols
and numerical scope. Large raw execution results remain in the accompanying
evidence bundle; the parameter-map folders include source identities, compact
scientific summaries, independent reviews and explicit evidence hashes.
