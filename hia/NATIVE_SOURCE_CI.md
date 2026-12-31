# Fresh native source preparation in CI

The HIA workflow prepares the pinned native source CLI separately on each default
and native consumer runner, then explicitly selects the source CLI, HIA archive
backend and HIA ELF naming backend. There is no fallback to an earlier producer
or to a different backend after a selected path fails.

The workflow still runs every common build, original ABI, resource and admission
gate in each consumer mode, followed by that mode's complete consumer inventory.
The `native` aggregate admits exactly the successful default/native pair for the
same candidate commit, tree, lock, source identity and declared stage plan.

## Preparation and the actual component build

`native_source_preparation.py` requires a clean checkout of the exact revision in
`toolchain.json` and a new output directory outside both source checkouts. It calls
the pinned official cold replay unchanged. This exports the complete official
source manifest, creates a fresh home and temporary directory, and runs the full
original qualification, including its real B1/B2/B3 chain and refusal cases.

A successful cold qualification supplies its actual B3 bytes to the official
source CLI builder. The builder compiles its native policies, packs the executable,
runs its native `build` operation, and verifies native self-repacking. Preparation
records the exact executable, compiler, sourcekit, official source map, receipts,
selection and preparation driver. No previously captured selection is accepted
as a replacement for these steps.

The subsequent repository build retains its own real B1/B2/B3 qualification and
existing admission gates. The common `native-source-preparation` stage binds the
prepared selection and every selected input to that actual build's captured
producer receipt. Failure blocks the subsequent original ABI and applicable
consumer work; it never turns those stages into successful or skipped evidence.

| Boundary | Original effective limit |
| --- | --- |
| Official complete cold qualification | 180 seconds |
| Official cold process-tree cleanup | 3 seconds |
| Each official CLI bootstrap `build` or `pack` invocation | 120 seconds per invocation |
| Complete official CLI builder phase | No separate aggregate wall limit in the pinned upstream builder; actual elapsed time is recorded |
| Selected production CLI launcher | CPU 10 seconds; address space 256 MiB; stack 8 MiB; output file 16 MiB; 32 descriptors; core size 0; nondumpable; wall 20 seconds |
| Production member and workspace admission | 1 MiB each |

The preparation receipt names the 120-second value
`official_cli_bootstrap_invocation_wall_seconds`; it records
`official_cli_bootstrap_phase_wall_seconds: null` so it cannot be mistaken for a
total builder-phase deadline. Preparation does not claim that the repository's
production launcher limits govern the distinct official bootstrap calls.
The existing production resource witnesses remain required.

## Transport and pair admission

The compact artifact contains every input needed to re-admit preparation:
compiler, CLI, sourcekit, official manifest, cold and nested reports, original
selection, preparation receipt, actual producing build receipt and actual
producer receipt. Their complete inventory, sizes and hashes are bound before
transport and checked again by the aggregate runner against its own clean
checkout of the same official pin.

Runner paths, process IDs, inodes and timing receipts are expected to differ.
The aggregate first re-admits each runner's original local selection and actual
build separately. It then compares the portable identity: exact pin revision and
tree, compiler bytes, native CLI bytes, sourcekit bytes, complete official source
manifest, builder sources and retained compiler profile. It also binds each
reported compiler source identity to that admitted preparation. It does not
replace a full source map with a revision string or pretend that differing
process receipts are identical.

Both jobs must explicitly select the canonical archive and naming configuration.
Missing preparation, changed role bytes, changed producing build, mixed producer
identities, missing or zero-count stages, and unsuccessful or cancelled jobs
remain refusals. Fast orchestration tests use labelled fixtures; a fixture pass
is not evidence that a cold preparation or a consumer process executed.

## Replaying the CI entry points

After completing the workflow's unchanged tool, runtime and historical-oracle
prerequisites, choose an absolute clean compiler checkout and a fresh external
run directory. The following is the per-mode sequence used by CI:

```sh
python3 -B "$repo_dir/hia/native_source_preparation.py" \
  --hepta-root "$hepta_dir" \
  --output "$run_dir/prepared"

python3 -B "$repo_dir/hia/validate.py" \
  --repo "$repo_dir" \
  --hepta-root "$hepta_dir" \
  --native-source-producer "$run_dir/prepared/selection.json" \
  --native-source-preparation "$run_dir/prepared" \
  --native-archive "$repo_dir/hia/native_archive.selection.json" \
  --native-elf-naming "$repo_dir/hia/native_elf_naming.selection.json" \
  --consumer-mode "$consumer_mode" \
  --operations-original-workspace "$operations_oracle_dir" \
  --ndu-original-workspace "$ndu_oracle_dir" \
  --output "$run_dir/validation"
```

Each mode gets its own fresh preparation and output. After transporting the two
compact evidence directories, the aggregate command is:

```sh
python3 -B "$repo_dir/hia/validation_matrix.py" \
  --repo "$repo_dir" \
  --reports "$transported_reports_dir" \
  --hepta-root "$hepta_dir" \
  --native-source-producer --native-archive --native-elf-naming \
  --expected-revision "$expected_revision" \
  --job-result "$matrix_job_result"
```

These variables are explicit local inputs, not stored host paths. The workflow
uses each runner's own temporary directory, run ID, attempt and consumer mode.

## Completing and superseding validation runs

The existing workflow/PR-or-branch concurrency group uses
`cancel-in-progress: false`. An active qualification completes while GitHub
retains the latest pending revision in that group. A new push can replace an
older pending run; it does not automatically cancel the running qualification.
Cancellation is never accepted as a successful matrix result. Required check
names and qualification stages remain unchanged.

The configuration follows
[GitHub's concurrency semantics](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).
If an obsolete run must be cancelled, identify its exact candidate and preserve
its available evidence first. Cancellation can leave an `always()` aggregate
queued; verify the run's terminal status before treating the group as released.
GitHub's
[force-cancel endpoint](https://docs.github.com/en/rest/actions/workflow-runs#force-cancel-a-workflow-run)
is available when normal cancellation does not finish that identified run.

Artifact retention uses the existing `always()` conditions when GitHub permits
those steps to execute. A run cancelled before receiving a runner has no
execution artifacts to preserve.

## Remaining host boundary

The selected source CLI executes natively, and the selected archive and naming
kernels own their declared byte transformations. CPython still orchestrates the
official bootstrap and cold custody, repository builds, receipt capture and
matrix admission. The pinned cold replay records its shared CPython, GNU ld,
libc, kernel and hardware dependencies. Existing assembler/linker and build
orchestration responsibilities remain explicit.

These receipts set `whole_native_delivery_qualified` and
`whole_product_qualified` to false. Fresh source-only preparation isolates source,
home, cache and owned processes on the current host; it is neither a fresh
virtual machine nor evidence that the complete CLI/installer host has exited.
