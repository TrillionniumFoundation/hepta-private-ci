# Frozen Emit continuation execution

All new source must be published before the first qualification. No imports or
scientific calls were used to prepare these files. Use the exact qualified
Python executable, host and NumPy version declared in PROTOCOL.json.

The outer entry point is run_once.py with one immutable JSON plan. Required
fields are mode, source, source_commit (full new Git pin),
source_manifest_sha256, parent_source (unchanged c718 source), reference
(original weighted-root source closure), anchor (original retained NPZ),
parent_qualification (complete original r2 results), and output (a new path).

Modes and extra fields:

- qualification: no extra input; this is the unique first new qualification.
- segment: qualification and qualification_sha256, segment_index in1..8.
  For index>1 also previous and previous_sha256. Only successful
  segment_completed results can continue.
- assemble: qualification pair and segments, an ordered array of
  {"path": complete_segment_results, "sha256": FILE_MANIFEST_SHA}.
  Include every original completed segment. An unfinished prefix is rejected.
- selection: qualification pair, training and training_sha256 from assembly.
- evaluation: the same plus selection and selection_sha256.

Run with PYTHONDONTWRITEBYTECODE=1 and an actual outer timeout:120 seconds for
qualification,600 for other modes. The wrapper sets all four numerical thread
limits to1 and enforces child110/570 seconds. Use nice15 where supported.
There is no automatically retried job, timer or cloud allocation in this code.

Each outer output contains the original plan, staged complete source/reference
and input phases, child plan, pre-import admission, raw stdout/stderr, complete
phase results, and an original ZIP plus manifests/receipt. The32MiB check occurs
only after creation of the full ZIP; retain a larger or failed archive and do
not rerun science to fix transport.

New first qualification: a fixed quadratic fixture compares the original full
32-iteration loop with8 successive4-iteration segments. It is an execution
test, not Hepta training. The real cache test reuses the original2 saved
qualification inputs, makes1 Emit3 and2 complete QVI assessments, and performs
no gradient call. Sixteen checkpoint refusals and zero-call restore spies are
included. Complete original and reconstructed F64 arrays are retained.

Only after PASS may segment1 generate the original16 fit examples. Every later
segment restores their exact words. The new source never changes the parent
32/12 schedule, prices, candidate IDs, target law, actor or fixed Emit blocks.
Selection32 and evaluation64 inputs are generated only after their required
complete seals. An early optimizer stop preserves the original meaning and
cannot be used to resume a terminated run.
