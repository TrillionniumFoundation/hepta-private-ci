# Visible input and two declared outcomes

This source stage extends exact FrozenTask evidence commit
8ebf10f54a8675d5b361bf4ddb508831fbcdf9ac. It imports the unchanged
task_schema.mjs and bind_evaluation.mjs. It does not extract or execute code
from evidence archives, decode the original Parquet file, or run a task/model.

projectVisibleInput(sourceBytes, rows, locator) validates the supplied row
relationship with the existing schema, then projects only problem_statement
as exact UTF-8 bytes. It rejects unpaired surrogates and non-round-tripping
strings. The task identity is a separate sidecar; hints, test lists, test/gold
patches and results are not part of visible_input_bytes. Actual decoder
provenance and delivery to an agent remain unverified.

bindTwoProducerOutcomes(sourceBytes, rows, locator, pairs) binds exactly two
ordered slots. It runs the original evaluation-byte validator for each slot,
then binds recipe bytes, operation, current task/patch/image/evaluator,
visible bytes, and unparsed report bytes to declared PASS/FAIL/UNKNOWN.
Different recipe bytes and operation IDs prove only different declarations.
They do not prove independent models, producers or execution.
The same patch is allowed for two declared producers.

Only two structurally valid, known declarations produce declared_targets_q24:
[2^24*y0, 2^24*y1, 2^23*(y0+y1)]. UNKNOWN keeps this field null.
These are untrusted declared targets, not task truth or admitted training data.
All results retain DENY_ALL and false producer/label/cost authority.
No Q24 input features are generated. A visible text digest is never substituted
for the existing SharedEncoder Q24-vector input_digest.

The original fixed-source size/count supply upper bounds of 43,644,473 source
bytes and 2,438 supplied rows. Additional limits are new adapter admission
bounds, not claims that all original rows qualify: 64 KiB problem UTF-8,
16 KiB recipe, 4 MiB individual report/metadata value, 64 MiB aggregate
metadata value bytes, 100,000 values, depth 16, and 8,192 array entries.
Checks precede inherited parsing/hashing and buffer copying. Inputs must be
plain in-memory JSON-like data and Buffers; this is not a JS proxy sandbox.
The original validators and scientific/holdout gates are unchanged.

The following companion control stage B supplies control_fixture.mjs and
controls.mjs; source stage A does not itself contain those files.
control_fixture.mjs is entirely authored data, including its two recipe names,
patch, reports, image metadata and numeric cost declarations. controls.mjs
executes structure/byte controls only. There is no genuine producer receipt.
A future owner must separately prove source permission, actual generation and
delivery, complete official test observation (not only resolved=false),
fresh evaluation and complete metering before any scientific use.
