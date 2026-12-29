# Environment evidence and limits

The experiment does not treat a resource allocation, a historical package list,
or a numerical reproduction as proof that the original source consumer ran.
The evidence below distinguishes these stages.

## Colab: ownership rejection, zero science submissions

HeptaRuntime's actual `hepta-compute` router was used for
`evaluate -> plan -> execute -> inspect -> collect`. A ready observation was
followed by a concrete private-input CPU plan. The initial 120-second plan was
rejected because that profile requires exactly 600 seconds; the same not-yet-
frozen request was corrected to the declared 600-second profile.

Execution then returned `COLAB_RUNTIME_NOT_TASK_OWNED`. Both runtime and kernel
submission counts are zero. The allocated runtime was external, with neither a
task-owned runtime nor a task-owned kernel. Inspection and collection used the
same request. The task reservation was released as `released_not_dispatched`;
the external runtime was neither adopted nor released. No scientific artifact
was produced by Colab. A 600-second resource profile is not a 600-second run.

`cloud/lifecycle_projection.json` is the publishable projection. Original
account/endpoint-bearing tool records and byte-exact logs remain in the
gitignored `cloud/private/` directory. Their SHA256 digests are retained in the
projection. No automatic account rotation or new-request retry followed the
ownership refusal.

The minimal archive contains the exact diagnostic, the fixed direct-stem source
and loader, its upstream model/config, the independent numerical reference,
artifact utilities, package markers and license. Archive SHA256:

`97981fbfbec15595daf90ba9e0e07e3ecda016bffcb965e2bfd81bf6aeddbaaa`

Each member is individually size/hash verified before execution. The follow-up
causal script is a separate size/hash-verified member, so the original frozen
archive and the original 24-comparison experiment are unchanged.

## ROG NumPy: completed second physical environment

The same archive was executed in an independent task-owned ROG directory through
HeptaRuntime `h_process_start`, without using or changing any Colab runtime.
The job had a 180-second supervisor timeout, CPU quota 100%, memory limit 4 GiB,
nice 15, numerical-library thread counts 1 and empty GPU visibility variables.
The wrapper elapsed time was 2.435 seconds and it exited zero. This is CPU
execution; no GPU or HIA execution is claimed.

The environment was Python 3.14.4 and NumPy 2.3.5. The original experiment took
0.294 seconds and the causal follow-up 1.755 seconds. Local and ROG source hashes
and all dataset input hashes match. All original observed/clean accuracy,
expected error and expected Brier scores are numerically identical. All 180
causal fixed-readout scores and retained stage metrics are also identical.

`rog/numpy/` contains the result, causal result, exact diagnostic stdout/stderr,
exact causal stdout/stderr, environment, source manifest and execution receipt.
Every collected byte count and full artifact SHA256 was checked against that
execution receipt. Both stderr streams are empty. `actual_torch_consumer` remains
false in these artifacts: agreement between two NumPy environments does not
close source-consumer qualification.

## Isolated official CPU Torch qualification

ROG's system interpreter had no Torch. Recent historical Torch runner paths were
inspected, but their packages had been removed and retained metadata alone did
not make them usable. An existing Python 3.11.15 interpreter was verified to have
working `venv` and TLS support. A new task-private environment was authorized at
`/tmp/cell-rsi-torch-6b832395`; system packages and other jobs' environments are
outside its scope.

The official CPU wheel index returned the compatible Torch 2.5.1+cpu CPython 3.11
Linux x86_64 wheel. Its official SHA256 is pinned before installation:

`07d7c9e069123d5af08b0cf0013d74f680b2d8be7d9e2cf561a52c90c55d9409`

This version is chosen for bounded, source-compatible CPU qualification, not
claimed as the newest framework release. NumPy is pinned to 2.1.3. All resolved
wheels, sizes, expanded sizes and hashes are recorded. The installer reserves
25 GiB free disk, checks a combined download/expansion budget below 2 GiB, uses
only binary wheels, and installs from the inspected local wheel directory with
`--no-index`. It downloads no model. `rog/install_cpu_torch.py` records the exact
admission and installation procedure. Installation succeeded in 128.929 seconds:
200,539,114 downloaded bytes plus 754,856,279 expanded bytes, below the 2 GiB
combined cap. Free disk afterward was 58,715,480,064 bytes, above the 25 GiB
reserve. `rog/official_cpu_install_receipt.json` records all ten wheels.

### Actual source-consumer result

The original `--backend torch` experiment then ran in a new task-owned directory
with the same CPU/memory/thread limits. The wrapper exited zero in 6.018 seconds;
the original experiment took 3.678 seconds and its measured process peak RSS was
527,454,208 bytes. The causal follow-up took another 2.119 seconds. This is actual
Torch 2.5.1+cpu execution, not the earlier NumPy-only result.

The unchanged artifact builder and loader assigned and verified all 37,212 F32
scalars in 32 tensors. The original source consumer handled all 24 comparisons
through `forward_checked`. A separate parity fixture compared hidden, all seven
heads and both state components of every layer with NumPy; its maximum absolute
difference was 2.98e-7. The causal script also used the actual Torch edit cache:
its original F32 trace differs from NumPy by at most 2.98e-8, and its first-layer
difference-recurrence check has discrepancy 1.13e-7.

All source and dataset input hashes match the local run. Twenty-three of the
24 classification/expected-error results match exactly. The order-sensitive
task's direct-temporal readout has expected error **0.4970703125** in Torch versus
**0.5** in NumPy, a one-example clean-decision difference among 256 test examples.
Its expected Brier difference is about 6.01e-14. The largest Brier difference
among all 24 rows is 2.38e-12. This threshold sensitivity is retained as a real
numerical difference, not rounded away or used to claim a capability gain.

The 180 causal classification/expected-error scores also match exactly across
NumPy and Torch. Their calibrated Brier scores are less stable: the maximum
absolute difference is 0.002244. Thus agreement in decisions must not be
reported as agreement in every metric. `rog/cross_environment_comparison.json`
retains these distinctions.

The loader's original receipt field `model_forward_calls: 0` describes the
loader phase, which deliberately performs no forward call. It is not an
instrumented counter of the later scientific run. The executed diagnostic's
parity and result artifacts, exact source and external execution receipt carry
the forward-execution evidence. The original diagnostic's chunk check is a
NumPy-reference check; `rog/torch/torch_continuation.json` separately records a
direct Torch chunk-continuity check.

That separate check executed four source-consumer forwards. Whole-sequence
versus split/continued hidden differs by 7.45e-9, any final state component by
at most 1.19e-7, and any head by at most 3.73e-9. Reset pairs are exactly
identical; retained versus reset hidden differs by 9.36e-4 on this fixture.
This qualifies bounded numerical continuation, not session/owner identity of
an untyped state tuple.

`rog/torch/` retains the result, causal result, exact stdout/stderr streams,
environment, source manifest and execution receipt. All artifact sizes and full
SHA256 hashes were checked after lossless collection. Both scientific stderr
streams are empty. Raw transport/installation logs that contain local account
paths remain under the gitignored `rog/private/` directory. The public receipt
projects only lifecycle, capability, source/data identity and artifact hashes.

This closes the bounded **original Torch source-consumer reproduction** item.
It does not close the separate Colab ownership restriction: Colab executed zero
science, and no owned cloud runtime was acquired or released.

## Scientific interpretation across environments

The complete-history Bayes classification error is 0.125 under the declared
label noise, while a collapsed current-input representation has error 0.5.
Finite observed accuracy may be above 0.875; it is not the distributional Bayes
quantity. Paired examples are dependent, so independent sample counts are
counts of generated pairs.

Fixed-ridge failure is not evidence that every decoder must fail when the
representation still differs. Conversely, successful numerical parity and
source loading certify only this bounded programmed `smoke` computation. They
do not demonstrate learned semantics, a trained large stem, the seven cell
families, an HIA integration, useful recursive improvement, or RSI.
