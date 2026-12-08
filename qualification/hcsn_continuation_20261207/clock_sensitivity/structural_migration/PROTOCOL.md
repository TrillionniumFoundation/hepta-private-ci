# Restricted population split and merge — development mechanism, v1

Frozen before any migration continuation. The input is the complete, actually
trained t=1 capsule archived by `4ca44006982c45b0c716da1e898c8c5f9e9aaa3a`:
archive SHA256 `9ba674a71afddc185bb6e75305aff025e6d58f57d31e6b562c0d1a8c655ec715`,
anchor `40c13a4513bd3d5d4b6fbd956b26cba72b682700278424aa7c0da2c21c1fb8d6`.
Only its first four already exposed TRAIN inputs and archived uninterrupted
t=1.4/2 states are used. No fits, targets, fresh population, UNKNOWN rerun,
parameter search, or new scientific N. HCSN remains research/HOLD.

## Fixed operation and scope

Use HCSN and ordinary_linear, both learned seeds 860201/860203, both clocks
.025/.0125: eight existing contexts. Split numerical population 0 into twins,
8 to 9. These numerical populations are not the seven project cell roles.
The twins have a common drive and fixed common local geometry; no free parameter
is added. At split, perturb their states by plus/minus
`p[12]*p[13]/8 * (e12-e13)` and transport both stored eligibility directions by
the exact derivative of that map. Apply independently to real and matched tracks.
All protected slow statistics and their separate readout stay in their original
two-dimensional public payload coordinates, byte for byte.

Run the new dimension-generic adapter at N=8 from the original capsule as a
compatibility and descriptive timing control. Its t=1.4/2 outputs must reproduce
the archived reference bitwise. Independently seal the N=9 state, start a new OS
process, advance from t=1 to 1.4, seal the entire resulting state, merge back to
N=8, and start another new process to t=2. All stages bind full source, geometry,
clock, prior, scale, head, recurrent basis, fast/reference/eligibility, and slow
state. Old coordinate anchors must reject the new artifact before any step.

## Numerical acceptance, fixed before continuation

For every FP64 component, compare elementwise with
`abs(a-b) <= 2e-12 + 2e-11*max(abs(a),abs(b))` after projecting the split
coordinates. This is an engineering acceptance tolerance, not a global rounding
certificate or proof of nonlinear contraction. The threshold is independent of
observed migration errors. For output and fixed-head eligibility credit, also
report the explicit scale amplification bound: if feature discrepancy is d,
the exact linear readout contribution is bounded by
`abs(d/scale) @ abs(weights) * abs(output_scale)`; report the additional FP
matmul discrepancy separately. Record all maxima and all individual checks.
Integer/bool fields, protected slow state, memory parameters and memory output
must be byte-identical. HCSN retains the original admission thresholds:
state >= -1e-13, probability mass error <=1e-11, eligibility mass <=1e-10;
there is no repair or clipping. Parameters must reconstruct from the unchanged
two eta coordinates and the transformed base/bases. The prior quadratic form
and fold/lift identities use the same absolute-plus-scale tolerance.

The selected states are already exposed. Read-only inspection found actual
head gain (sum absolute coefficients after input/output scales) 826.8–2407.0,
and old metric minimum eigenvalue about 1e-4. No tolerance was selected from
continuation errors. Nonzero twin separation at the initial split is required.

## Failure cases and accounting

An old coordinate anchor, missing matched state, untied input drive, untied
feedback basis, untied head, inconsistent clone normalizer, or naively halved
HCSN clone mass must reject before continuation. Merge checks representability,
not just file hashes. A changed common geometry remains a new qualification;
it cannot inherit the parent's geometry identity. Failures keep their original
status and costs; repairs require a new source/run and may not alter these gates.

Record complete state and parameter bytes, feedback storage 192 to 243,
head storage 104 to 116, unchanged two feedback/104 tied head degrees of freedom,
actual state steps/kernel calls/kernel time/wall time, migration and serialization
time, and all failure process costs. This establishes only a restricted structural
migration interface. Extra unobservable state is not learned capacity, task
benefit, pruning benefit, optimal stem choice, or RSI.
