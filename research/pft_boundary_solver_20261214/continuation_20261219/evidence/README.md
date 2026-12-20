# Executed evidence, 2026-12-19

These files retain the exact JSON bytes produced by the named executions.
They are floating-point measurements, not outward-rounded error enclosures.

| File | Execution | Scope |
| --- | --- | --- |
| `CE_RAY_REAL_CACHE_RESULT.json` | HeptaRuntime ROG job `1a291bcb34a-774e-b244` | Existing Pythia-14m frozen-feature training and exposed calibration cache; both preregistered directions; full-vocabulary CE; optional F32 weight-row artifact readback |
| `CLOUD_PROJECTION_CHECK.json` | HeptaRuntime Colab job `c16273d7-ad61-4e47-9672-c7093cf6b619` | Independently generated synthetic data, unit tests, affine base, outside-class targets, and 1/2/4/8 logical owner partitions |
| `GEOMETRY_VALIDATION.json` | Local independent geometry verifier | Dense KKT/SciPy projection oracles, an active-constraint stagnation example, and finite-accuracy continuation inequalities |

## Identity

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `CE_RAY_REAL_CACHE_RESULT.json` | 35524 | `d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57` |
| `CLOUD_PROJECTION_CHECK.json` | 7036 | `456ff4b57fc103e0a5609be69b456ccc2f06ddff5443c884c6f28d6b6e90de46` |
| `GEOMETRY_VALIDATION.json` | 11227 | `a347514f342b61e8ef345bc2652bdf31098d4de1b423098553a06ab82adf6449` |

## Interpretation of the real-cache execution

The fixed quadratic metric is

\[
Q=\lambda I+\beta P^\top P/M,\qquad
\lambda=0.00010055364112833125,\quad\beta=16.
\]

The new proposal is `-solve(Q, gradient_at_parent)`. Its construction took
1.810261 seconds including the implemented validation and construction work.
It does not reuse the older Newton direction to construct this proposal.
Both directions were fixed before execution and both are reported.

The initial training CE is 4.501970105934924. The new Q-metric ray reaches
training CE 4.49217279213665 and regularized objective 4.497059673385595
at alpha 0.995208740234375. Its ray gap is about 1.6634e-14, while its
complete writable-space gap upper diagnostic is about 2.7111e-7.
Those are different optimization problems and different stopping statements.

The older fixed Newton direction reaches regularized objective
4.49705940818918 with a writable-space gap about 2.2779e-18 before storage
rounding. Its previous direction-training cost is not included in this run.
The new experiment therefore does not establish a training speedup.

All reported ideal candidates and stored F32 candidates preserve parent
top-1 on all 128 exposed protection-cache rows. This cache has no labels:
the three changed adaptation top-1 outputs are not counted as improvements.
The follow-up `calibration_forward` protocol separately admits the original
exposed calibration labels and performs fresh canonical Transformer forwards.
No new model forward occurs in this cache result itself.

The complete cache runner took 51.180807 seconds. The supervising invocation
took 51.338066 seconds, with peak child RSS 1,225,035,776 bytes. It includes
input hashing, two proposals, all logical partitions, full-vocabulary panel
measurements, and candidate artifact readback. It excludes historical feature
acquisition, old Newton training, queue/transfer latency, and model forwards.

The actual parent checkpoint stores F16 values. The runner verifies the
checkpoint, promotes parent rows to F32, adds the candidate in F64, and rounds
the stored rows to F32. Both persisted NPZ artifacts were read back exactly.
Their effective updates were reevaluated on the cached features.

## Distribution and numerical scope

Owner partitions in the cache and Colab experiments are sequential logical
owners. A ray-evaluation message contains six float64 values and two counts
per owner. These experiments do not measure physical transport, parallel
training throughput, or decentralized failure recovery.

The complete parameter field is the 128-by-846 writable output-head block;
the backbone and other vocabulary columns remain fixed. The method computes
an explicit CE gradient. It avoids backpropagation through the frozen
backbone, but is not a gradient-free full-model inverse solver.

The geometry verifier and structured projection code cover additional
constraints. Their synthetic cases are separate from real-cache quality
measurements. A ray optimum alone does not imply a full-field optimum;
the continuation and projection modules address that distinction.

The exposed calibration data are not a fresh holdout. No candidate was
selected using these results and no old final dataset was opened by these
executions. The files make no production deployment or unseen-input claim.
