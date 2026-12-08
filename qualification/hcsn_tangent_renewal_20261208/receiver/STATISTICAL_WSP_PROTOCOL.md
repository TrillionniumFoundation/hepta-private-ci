# One exploratory statistical weight program for the actual AudioMNIST receiver

Frozen design: 2026-12-08, before running this program on the restored data.
This is separate from the frozen four-arm 3/15-second JVP study. It uses only
old/new calibration and development arrays. No historical test or reserve is
opened by this experiment. The three already trained parents are 271/577/911.

## Question and permitted information

Can a label-free program compile a useful domain-statistics correction into
the existing 12×12 hidden receiver W, with the first encoder, normalizations,
financial table and trained readout frozen? Calibration fitting reads only x.
It uses no label-derived targets, output gradients, finite differences, learned
editor, parameter search on labels, added bias, new neuron, or modified forward
code. Development labels are used once after all three candidates are frozen,
for a predeclared candidate-versus-KEEP gate.

This matches the statistical/closed-form and label-free output-bound class of
operations admitted by WeightCode's main protocol; it is an inspired program,
not a reproduction of that paper or proof of arbitrary network construction.
The JVP method is separately called no-reverse-pass derivative optimization.

## Exact compilability

Keys are row vectors k and drive is k W. A fixed linear transport T of keys
is exactly represented by W' = T W. The actual recurrence, initial state,
feedback and head therefore execute the transformed drive without changing
architecture. A general affine transport k T + b cannot be represented by W'
for all k unless b W=0 (or the support has an exact constant feature). The
program adds no intercept and claims no correction of arbitrary mean shifts.

Use uncentered second moments C_old = mean(k^T k) and C_new, pooling the six
positions with equal weight. These are not centered covariance matrices.
Define d=12 and eps = 1e-3 (tr(C_old)+tr(C_new))/(2d). Let A=C_new+eps I,
B=C_old+eps I. The fixed symmetric positive transport is

T = A^(-1/2) [A^(1/2) B A^(1/2)]^(1/2) A^(-1/2).

Then T^T A T = B in exact arithmetic. Matrix roots use symmetric eigensolves;
nonpositive spectra or nonfinite spectral results cause KEEP, not an altered
solver. Malformed inputs or nonfinite parent outputs fail the run explicitly.
Regularization and later shrinkage mean the raw unregularized moments need
not match exactly. Report both residuals.

## Label-free strength and retention bound

Let Delta=(T-I)W. Set alpha_max=min(1, .5 ||W||_F / ||Delta||_F), with alpha=0
when Delta=0. Consider alpha_max * 2^(-j), j=0,...,12, then zero, in descending
order. Choose the first whose actual old-calibration predictions disagree with
the parent's predictions on at most 1% of records. This is the only strength
search, uses no true labels, and runs the original complete recurrent model.

For any unknown labels on those same old calibration records, the absolute
accuracy change is bounded by this disagreement fraction. This finite-panel
bound is exact; it is not a guarantee for other speakers or future data.
No gradient of this condition or task score is computed. Every candidate
evaluation and its cost are recorded. KEEP is the deterministic fallback.

## Forward check and development gate

Verify, without labels, that keys @ W' equals (keys @ T_alpha) @ W to numerical
tolerance. Save candidate W', base/encoder/head/table/source/data hashes and
all calibration statistics. Freeze all three candidates before opening dev
labels in a separate process.

The single development acceptance rule for each parent is new accuracy at
least KEEP+2 pp and old accuracy at least KEEP-2 pp. Report every candidate,
including failures, and the all-parent pass count. Development is the only
task-quality check and is a selection signal; no generalization result is
claimed. No refit or alternative statistical program is selected from these
outcomes in this experiment.

## Diagnostic limits and cost

Report rank of pooled old keys. If full column rank, preserving every old
preactivation K_old Delta=0 forces Delta=0; useful nonzero edits necessarily
rely on weaker output/task retention. Report the least-squares residual for
representing a constant by the keys, to show whether an intercept can be
silently folded into W on this finite panel (it is not added in any case).

Cost includes loading inputs/parent/table, encoding cal keys, spectral roots,
all old output checks, writing candidates and hashes; development loading,
encoding, evaluation and reporting are recorded separately. Acquisition and
prior parent training are shared excluded inputs. With N pooled key vectors,
the statistics and matrix work is O(N d^2 + d^3), plus input encoding, one
parent output evaluation and at most 14 candidate output evaluations. This
statement is not a measured speedup over BP.
