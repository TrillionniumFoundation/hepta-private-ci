# Hepta kernel widening: a bounded numerical study

This directory freezes a numerical study of the original GRU, diagonal SSM,
default CfC and shared two-layer head at commit
`60f4d38498221be8083edd5e7ab19b8c7fcc8de8`.
It contains an exact source projection and original Git commit/tree/blob proofs.
The projection has no `.git`, does not pretend to be a full checkout, and does
not create a formal CI, merge or adoption receipt. `source_control_commit` is
null; `source_ref` identifies the original vendored bytes only.

## What is frozen

There are six cases: three kernels and seeds 41 and 67. Recurrent hidden width
and the actual head hidden width both change from 4 to 8. Each narrow model
receives two warm Adam updates, then four arms receive two updates each:
original narrow, wide with raw copied moments, wide with moments mapped by the
same parameter map T, and common narrow-coordinate Adam supplied with actual
wide BPTT gradients pulled back by T-transpose. This is **60 physical Adam
updates**, counted from actual before/after step counters.

For archival verification, each non-carrier update explicitly computes raw
gradients before calling the original fit_step, whose unchanged body recomputes
BPTT. A complete successful run therefore performs **108 actual source BPTT
evaluations: 48 narrow and 60 wide**. The direct-entry counter sees 60 BPTT
calls; it does not instrument the 48 nested calls. The common-coordinate arm
uses wide BPTT and narrow Adam, and is never counted as narrow BPTT.

Positive checks cover full replay, a copied midstream hidden state, the complete
parameter map including both head layers, gradient pullback, constrained
optimizer continuation, actual parameter counts, the original wrapper's
rejection of an old-width state, and preservation of the archived parent.
Negative controls omit the outgoing head compensation, clear new hidden
coordinates, or use either ordinary wide Adam moments convention. Every seed
and both steps are retained. The gate and tolerances are in protocol.json and
are not changed after results are observed.

DERIVATION.zh-CN.md supplies the real-arithmetic proof and the limits: finite
floating-point comparisons do not prove bitwise identity; constrained updates
remain in the narrow hypothesis class; and symmetric ordinary wide Adam can
stay clone-symmetric while changing its effective learning rule. This study
does not measure independent task utility, seven-role benefits, software cell
splitting, owner adoption, arbitrary parameter-state migration or RSI.

## Remote entry

Send only source.py to an already provisioned HeptaRuntime Colab/Kaggle CPU
runtime, or to an existing HeptaRuntime CPU host when cloud is unavailable.
No network, Git executable, package install or download is required. Python
must be at least 3.10 and NumPy must already import; actual versions and module
paths are recorded. This numerical study can observe another NumPy version,
but does not claim to satisfy the repository's original NumPy 2.3.5 CI pin
when it differs. The original requirements and CI recorder are unmodified.

```bash
python3 source.py --attempt widening-attempt-001 --artifact widening-evidence-001.tar.gz
```

The worker timeout is **45 seconds**, with one CPU affinity where supported and
BLAS/OpenMP thread counts set to one. A parent cloud budget of 120 seconds can
leave time for preflight, extraction and archiving; it is not a request to burn
the whole budget. stdout, RESULT, actual step deltas, input arrays, before/after
parameters/moments, raw gradients, source proofs and errors are preserved in the
tar even after an ordinary worker failure or timeout. Forced host termination
or an unavailable filesystem cannot be guaranteed to permit final archiving.
The launcher reports worker user/system CPU separately from its own CPU and
wall time; the final outer tar and remote transport are outside that interval.
Attempts and tar destinations must be new so prior evidence is never replaced.

Only the unmodified generic execute_logged function is used from
hepta_ci_exec.py. The formal run()/clean tested SHA/CI lane guards are not
called, weakened or impersonated. JSON schemas are specific to this numerical
study and explicitly have no CI approval, merge or adoption authority.

## Verification after retrieval

Keep the remote attempt immutable. The supplied verifier does not import Hepta
models and performs no forward pass, BPTT, fit_step or optimizer execution.
It verifies source and artifact hashes, independent gather/scatter parameter
maps, saved trajectory comparisons and 70-digit Decimal reconstructions of the
original clipping/Adam equations from recorded raw gradients and moments.
It does **not** independently rederive the source BPTT gradients. These are
numerical identities and engineering checks, not new scientific samples.

```bash
python3 verify_artifacts.py widening-attempt-001 --report widening-readonly-verification-001.json
```

The report must be a new file outside the attempt. Original evidence remains
unchanged. A verifier failure is retained and investigated rather than silently
changing the frozen experiment or relabeling failed comparisons as successes.

## Static build provenance

build_job.py reads exact objects from the existing local repository, verifies
the embedded source projection, parses every Python file and writes source.py
and BUILD_RECORD.json. It evaluates only pure provenance functions, never
imports Hepta numerical modules and does not run models, training or tests.
Building or reading this directory therefore supplies no behavior result.
BUILD_RECORD.json identifies the launcher, payload, protocol, runner, verifier,
documentation and exact source-manifest hashes used for a remote dispatch.
