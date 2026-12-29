# T7: interior peaks, matched acceptance gates and retained results

This directory freezes a constructed, finite-model mechanism experiment.
It follows the complete T6 result, where all fresh families took identical
boundary paths. The primary contrast compares adaptive step sizes with a fixed
step under the same interval acceptance rule. A third unconditional fixed-step
arm retains the original finite-step cycling behavior.

- [PROTOCOL.json](PROTOCOL.json): all 24 catalog identities, seeds, rules,
  candidate budgets, cost accounting and reporting criteria.
- [METHOD.md](METHOD.md): the analytic interior-peak construction, rounding
  scope and interpretation of the three controls.
- [SOURCE_LOCK.json](SOURCE_LOCK.json): the 35 exact source identities,
  including unchanged T4/T6 dependencies and the cloud packaging code.
- [CLOUD_BUNDLE.json](CLOUD_BUNDLE.json): the deterministically generated,
  119,694-byte cloud entry identity and its 37-member source payload.
- [preexecution](preexecution): independent source, import-layout, archive and
  fixed-algebra review performed before any T7 data or native execution.

## Actual execution and independent review

The source and preexecution review were published at
`d03960646fbb1b00f2a7a54b13c453dc74e1c603` before data generation.
The one completed local bounded run and its independent checks are preserved in
[local/README.md](local/README.md): 72 fits, 2,229 candidates, 4,458 native calls,
all 24 primary mechanism comparisons positive, and all actual costs retained.
Independent numerical and strict-integer reviews passed on the same original
artifact. The cloud selection attempts did not execute scientific work.
The frozen scientific files and their source lock remain unchanged.

## Local reproduction

After the source and review have been published, run from the repository root:

```text
python3 -B research/cell_system_review_20261227/t7/run_bounded.py /tmp/new-owned-T7-attempt --freeze-commit FULL_PREEXECUTION_COMMIT_SHA
```

The output directory must be new. The caller supplies the actual published
preexecution commit; the wrapper validates every local source against the
fixed lock and records the supplied commit. Source-lock matching alone does
not authenticate an arbitrary commit string. A reproduction is a distinct new
execution and must preserve the original study's artifacts and outcomes.

## Owned cloud execution

The generated `cloud_entry_t7.py` is the same bounded study packaged for the
existing HeptaRuntime Colab CPU route. It creates a new payload directory,
refuses preexisting output paths, retains every completed fit with flush and
fsync, and packages full or partial observations in `hepta_t7_artifacts.tar.gz`.
The process has CPU 240-second, wall 300-second and address-space 1-GiB limits.
The source is suitable for the existing 600-second public-ML resource profile;
it contains synthetic model data construction and no private task dataset.

The scientific success criterion is the inner `successful_child`, unchanged
source identities and complete reviewed result/journal, together with the
actual owned provider lifecycle. An outer script, transport or collection
success alone is insufficient. The fixed protocol and this preexecution note
are retained when separate actual-result files are added.
