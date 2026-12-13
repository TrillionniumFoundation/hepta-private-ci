# Frozen independent cloud-artifact validation plan

Prepared before this reviewer reads any cloud `result.json` or `observations.npz`.
The sources and protocol were already frozen for Kaggle kernel 149695046,
version 1. The validator and this plan are sealed together before artifact access.

## Inputs and independent mathematical path

Require the original result JSON, original observations NPZ, and their SHA256s.
JSON rejects nonfinite constants and duplicate object fields. NPZ loading disables
pickles. The archive must contain exactly 36 observed train/held arrays: times,
event flags, and known drift for six panels. No latent reset category, future
uncensored time, fitted-production helper, or optimizer is accessed.

The independent kernel uses `scipy.stats.invgauss.logpdf/logsf`. For reset distance
r, toward-boundary speed v, noise sigma=.6, the physical mean is r/v and shape is
r²/sigma²; SciPy's mu is sigma²/(v*r), scale is r²/sigma². The fixed refractory
duration .12 is removed before event-density or administrative-censor survival
evaluation. Survival during a refractory interval is one. Training likelihoods
are conditioned on the observed, independent censor mechanism, so its parameter-
independent density factor is omitted in both implementations.

No fitting occurs in the validator. Every final weight vector is replayed on
train and held observations. The fixed truth [.25,.5,.25] is used only to check
prespecified post-fit scoring fields; it never selects a candidate or enters an
optimizer. The simplex gap is independently computed as
max_j mean(a_ij/(a_i·w)) - 1, including all zero-weight coordinates.

## Frozen cohort and acceptance rules

Require exactly seeds 65101,65107,65111 crossed with counts 2048,8192, and exactly
four methods per panel: analytic_newton, mixture_em, autograd_lbfgs, autograd_adam.
Their caps are 200,10000,300,4000. Train sample counts and held counts 4096 must
match. Method order must match the registered NumPy permutation. The two fit
sizes deliberately reuse the same held sample at a given seed; verify equality.

Require the three emitted production source hashes to equal the source seal,
the archived NPZ hash to equal the declared hash, and the optional local source
files to match. Require declared CUDA device, CUDA float64 protocol, positive
device count, and the exact synchronized arithmetic-probe sum. These checks
corroborate the frozen executable and runtime record; they do not independently
attest a physical GPU. Cloud receipts and logs remain separate evidence.

All 24 candidates must have finite nonnegative weights summing to one within
1e-10. Compare independent scaled objective, training NLL, held NLL, CUDA gap,
and recorded production CPU gap within absolute 1e-10. Independent gap must not
be below -1e-11. Verify score conservation and row-scaling identities within
1e-12. The final optimization-quality threshold remains gap <=1e-8, without
loosening that threshold on replay. Check recorded quality/parity flags against
their original definitions and require the independent gap to pass as well.
Distinguish artifact correctness from optimization success: a faithfully recorded
capped failure can be a valid artifact and remains a failed candidate.

Check iteration caps, backward-call accounting, finite monotone trace clocks,
uniform initial loss/gap, final trace/result consistency, every-five-step trace
indices, and nonincreasing Newton/EM recorded losses up to 1e-11 roundoff.
Trace endpoint scalar parity uses 1e-13; timestamp identity uses 1e-12. Compare
CPU SLSQP final weights and gap independently, but do not require it to meet the
primary GPU gate merely because it is a reference. Check observed objective
differences do not exceed the corresponding convex gap plus 2e-10 roundoff.

## Timing interpretation fixed before results

Only pairs for which both CUDA candidates independently pass the same 1e-8 gate
enter per-panel time-to-quality ratios. Use the recorded first 1e-8 crossing;
verify it equals the final trace time because the frozen loop stops on that
threshold. The ratio is baseline seconds divided by analytic-Newton seconds.
Report every included pair, every excluded pair, the number of valid pairs out
of six, and the median of valid paired ratios. These single runs are exploratory;
no repeated-hardware or lifecycle speed claim follows.

A method stopping at its cap without independent quality has no time-to-quality;
retain its observed fit duration as a right-censor bound. A numerical parity
failure is separate from a convergence cap. Never substitute cap duration for a
successful threshold time. CPU SLSQP is excluded from CUDA speed ratios.

Validate first 1e-4 and 1e-6 threshold times against sparse trace inequalities and
clock order, but label their exact first crossings as not independently
reconstructable because intermediate candidate weights are not all archived.
Preserve import, GPU init, warmup, preparation, transfer, fit, export, and CPU
reference costs. Shared construction/startup and remote allocation/upload/
download/reviewer costs are not included in the inner-solver ratio.

## Required unresolved scope limitations

The two support-misspecification control summaries can receive a structural
check only: the frozen archive omits their original train/held arrays and their
full Newton traces. Do not claim their original-data replay is closed. A later
exact-version rerun must be separately labeled as a new reproduction, never as
the original cloud artifact.

This floating-point replay is not outward-rounded arithmetic certification.
It validates a known-support, known-noise, known-drift three-weight likelihood
for observable post-reset intervals. It does not validate hidden renewals,
learnable hidden features, native model adoption, neural-network pretraining,
multimodal accuracy, or replacing whole-network BP.

Before sealing, run only validator-primitive self-tests (including invalid
simplex/observation examples and a known-density parameterization identity).
These self-tests do not read actual cloud results. On malformed or missing
artifacts, write a rejected/incomplete receipt with errors rather than fabricate
completion. Record the validator SHA, plan SHA, input SHA values, validation
time, environment versions, every check and every independent replay in JSON.
