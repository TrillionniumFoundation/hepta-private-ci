# Mathematical reference packages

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
