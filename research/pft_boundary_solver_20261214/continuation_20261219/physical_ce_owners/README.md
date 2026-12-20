# Two physical CE owners: science v2 numerical preparation repair

This revision is registered before its first real execution. Previous science v1
files are preserved byte for byte in version_history/v1. The one real v3
transport preparation failed the original Q residual gate before any owner,
cloud job or key; it is retained as a failure, never a successful experiment.

Source freeze:

e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd

## Fixed problem and numerical repair

Profiles remain full_cache (2048 training / 256 protected training / 846 writable
classes) and colab_bounded (fixed first 64 / 32 / 16). All 128 features and the
complete 50,304-class softmax normalization remain. The smaller problem is a
separate objective; physical transport v4 registers only that smaller profile.
TRAIN SHA, row/class order, rho=1e-6, beta=16, variance scaling and even/odd
partitions remain unchanged. No model, calibration, final or old solution is read.

Preparation first executes the original D = -np.linalg.solve(Q,g0) on the same
materialized F64 Q. Its exact original F64 gate remains:

    norm(Q @ D + g0) <= 1e-8 * max(1, norm(g0))

An original direct pass is returned byte for byte and does not import SciPy.
Only a finite failing direct result can enter refinement. Factor that same Q
once with installed SciPy LU. Compute residual Q_LD D_LD + g_LD in longdouble,
solve its negative using that LU after F64 conversion, and add the correction
in F64. Stop at the first original-gate pass; at most five corrections. No
best-later-iterate selection, changed tolerance/ridge/operator/subset, alpha
solution or quality tuning is involved. Insufficient longdouble precision,
failed/nonfinite operations or five failing gates reject the proposal.

The prior registered read-only diagnostic result SHA is
4533532b11f1c408f337b165d15c8d7735d3128bdc136e322403af445e51917b.
It observed condition number about 8.34e8, direct residual 5.2936711695621166e-8
against the unchanged gate 4.3195969151363185e-8, and the first same-Q correction
residual 3.063241491130381e-8. These prior observations motivate this implementation;
they do not predeclare a successful new run or a rigorous forward-error bound.

Q_PROPOSAL_INPUTS_AND_ITERATES.npz retains exact Q, g0, the original direction,
and every completed correction/direction. Q_PROPOSAL.json retains all residuals,
array identities, accepted step or failure, actual versions and measured costs.
PREPARATION.json binds this artifact on success. Rejection writes a partial
trace and PREPARATION_FAILED.json before raising; no owner packet is written.
All output files are create-only. The complete preparation timer includes
input formation, imports, all attempted steps and artifact serialization;
smaller factorization and per-step timers have explicit scopes.

## Unchanged fresh owner feedback

wire.py, owner_worker.py, coordinator.py and build_colab_task.py are byte-identical
to v1. NumPy remains the sole owner numerical dependency; only central failing-
direct preparation conditionally imports SciPy. No environment is installed or
modified by this package. Six unnormalized sums and counts are aggregated using
global N/M and one ridge term. Later alpha values depend on two fresh verified
responses. Missing/stale/duplicate/failed/unknown responses cannot advance them.
Preparation never computes alpha or loads a saved optimum.

No whole-head/global optimum, new holdout, privacy, autonomous decentralized
training, distributed speedup or full-LLM inverse conclusion follows here.

## Validation and deployment

The final 12 local tests passed: five original objective/normalization/feedback/
transport checks plus seven numerical-repair checks. New cases cover bitwise
direct acceptance, first-pass stopping, five-step rejection, no extra LD
precision, correction exception, nonfinite direct output and failed-main trace
retention without owner packets. LOCAL_VALIDATION.json and .txt contain the
final frozen-source receipt. No real cache, model, CLI or remote task was run.

Root deploys the six sources and SOURCE_FREEZE into a new bundle and uses the
separately frozen physical transport v4. Before any new command it checks the
original exact nine-event ledger, known preparation exit 1, stopped group,
fixed stderr and absence of owner/cloud keys/jobs. An unknown job cannot pass.
Old outputs and bundles are never reused. Detailed v1 CLI examples are retained
only in the history README; their old science hash is not valid for v2.
