# Fixed official TestSpec input preparation

This stage prepares a deterministic integration panel from the same original
SWE-Gym file pinned by stage A. It changes neither that file nor the original A
report. It reads the original nine columns and, when the physical Parquet schema
contains it, `environment_setup_commit`. The gold `patch` column is not decoded.

The fixed selection rule is the first original-A-schema-valid physical row for
each repository, in original file order. Every repository and its original row
denominator remain in the result. A repository without such a row remains
unselected. A selected row is never replaced after an environment-identity,
resource, dependency, script-generation or later evaluation refusal.

The pinned official `swebench/harness/utils.py` uses the present
`environment_setup_commit` for requirement/environment resources; only an absent
key falls back to `base_commit`. A present null, malformed value or disagreement
with the Parquet column schema is therefore refused here. The old nine-column
projection hash is retained, and a separate domain-separated generator-input hash
also binds the new field's presence and original value. Neither hash authenticates
an external producer.

The reader hashes the same in-memory Parquet bytes that it decodes and verifies
the existing 29 decoder source/package pins before importing the decoder. It
retains all 2,438 physical rows in the metadata denominator, including original
schema refusals. Selected input objects contain the exact source values. Neither
test-list order nor repository/version/commit spelling is normalized by this
stage. The original A empty PASS_TO_PASS lists stay visible and do not become a
Cell retention measurement.

`prepare_tasks.mjs ORIGINAL_PARQUET DECODER_PACKAGE NEW_OUTPUT` creates a new
output only. `selection_controls.mjs` exercises authored schema fixtures. This
preparation invokes no official generator, task, model or Docker container, and
all authority flags remain false. An actual future generator qualification must
use the original fixed official functions and preserve their complete source,
dependency and resource identities, scripts, commands and refusal outcomes.

The official generation integration remains separate from obtaining a real
producer's workspace patch and a physical container/remote metering owner. The
existing native turn record contains settled text, not a workspace patch. A
declared cost receipt is not physical metering or useful-work payment authority.
