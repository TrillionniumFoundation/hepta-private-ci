# Dynamic actor information study

This independent candidate keeps the generator fixed and compares the original
live-state actor interface with encoded input plus complete previous action
labels. It fits every one of the 247 feasible fixed words as the static baseline.
It does not modify any previous qualification, training source, experiment or
evidence. The complete scientific design is in `PROTOCOL.json` and `PROOF.zh-CN.md`.

The source is not permission to submit or silently tune a study. Runtime launch
follows the root review and the complete new zero-update qualification.

## Required immutable inputs

Pass exact source directories for the numerical-v5 parent, CV-v5 candidate,
qualified dynamic-policy candidate and previous CV training-v5 source using
`--source`, `--cv-source`, `--dynamic-source`, `--training-source`. Their manifests
are checked byte for byte. `--ancestors` contains the original CHECKPOINTS.json
and hepta-17-32 MODEL.pt. `--data` is the original 3571-file qualification data.
`--dynamic-qualification` contains the complete original dynamic qualification
receipts from the same execution environment. A new backend requires its own
preceding numerical-v5 and dynamic qualifications with those same frozen source
and population profiles; historical ROG result hashes are provenance, not a way
to admit a different backend without qualification.

The original PyTorch model keeps 59 `requires_grad` blocks to preserve the
qualified numerical forward representation. Only the four actor blocks enter
Adam; all other parameter and buffer values are checked against the ancestor
after each update.

## Execution order

1. Run `components.py` with `--dynamic-source` and a new `--output` path. It runs
   only exact finite and structural checks, with no Torch or random experiment.
2. Run `qualify.py` with all immutable arguments and a new output directory.
   It executes exactly 18 complete paths, six actor derivative vectors and zero
   updates, including original live-path parity, complete information exclusion,
   same-raw actor derivative parity, and an actual zero-update four-parameter
   model/Adam checkpoint restore.
3. `plan.py <new-plan.json>` emits the complete population and 108 main jobs.
   Use `run.py --job-id <id> --qualification <new-qualification-dir>` for each
   job, with the same immutable inputs. Each training shard after the first
   requires its exact preceding shard directory through `--predecessor`.
4. Complete all 62 FIT and 32 training shards. Provide their complete mapping
   from `job_id` to evidence directory to `freeze.py --blocks <mapping.json>
   --output <new-freeze-dir>`. The selector verifies all original artifacts,
   retains all 247 candidate means, and freezes all four 120-update endpoints.
5. Only after this barrier may the 14 confirmation jobs run. Every one requires
   `--freeze <freeze-dir>`; trained endpoints also require their original final
   training predecessor. Preserve the dispatch journal so actual ordering is
   independently reviewable.
6. Run `analyze.py --blocks <all-108-mapping.json> --freeze <freeze-dir>
   --output <new-analysis-dir>`. Any missing or failed shard prevents endpoint
   comparisons. The complete output includes every endpoint and all 60 nominal
   risk/cost intervals; no winner is selected on confirmation.

Run Python with `-B` so source verification is not polluted by cache files. All
scientific outputs use exclusive creation and must be outside every source and
input directory. Preserve complete failed prefixes. There are no seed retries,
checkpoint substitutions or automatic numerical-profile repairs.

## Platform budget

The main study has 34920 complete paths, 139680 delivered media files and 480
actor updates. An independent new qualification adds 18 paths. A fixed-family
shard has at most 480 paths, training at most 60, and confirmation at most240;
the driver supports complete artifact transport under a bounded cloud collect
contract. Actual generated artifacts must still satisfy the platform limit;
they may not be silently omitted. The currently measured prior-study basis
suggests 20–50 minutes on four bounded ROG CPU workers and a conservative100GiB
free-space reservation, neither a runtime guarantee nor a substitute for actual
cost reporting. Use private cloud inputs only through the official admission
contract, with an explicitly recorded authorized fallback if that contract is
unavailable.
