# Verification-only package

This bundle checks two already completed immutable originals. It does not run the
producer, the actual actor, the owner lifecycle, a risk solver, or a training step.

Inputs:
- Joint envelope blob eb48d890fcb1ed80693181ddb4672977cfb6b835.
- Baseline owner bundle blob 79803d36c814c38a4443c267cbdc9a198817a197.
Their exact inner/raw pins and every logical pin are in INPUTS_AND_READBACK.json.

The five computational modules are function-body JavaScript, loaded with
new Function(source)(). Merge their exported factories, create the trusted
ARCHIVE_HELPERS and FRAME_DECODER APIs from the pinned reference files, and supply
the named objects documented in REQUEST_v4.json to runFiniteLawAudit.
source/ASSEMBLE_INPUTS.js provides the explicit immutable-input reconstruction
adapter. It is source-only convenience code, not a second recorded audit.
It releases unneeded expanded members by returning only the necessary parsed
scientific objects; the compressed original remains available for provenance.

The recorded successful run is actual/RESULT.json. It followed three retained
incomplete audit attempts; HISTORY.json records their distinct sources, limits,
failures, work counters and execution records. The actual comparison source
never calls Python, H, the original scientific entry, a model or a Reader.

source/FINITE_LAW_DOMINANCE.js consumes the successful result and separately
verifies all 240 strict action margins, including the 72 baseline active choices.
The stronger exact finite-law optimum statement relies on these margins and
backward induction. It is not inferred merely from interval equality.
source/FINITE_LAW_INPUT_JOINS.js additionally checks original member manifests,
source pins and original H receipts. These two small postchecks have their own
actual counters and do not recompute flows.

The completed verification used 3184 logical flow backups, 116 distinct exact
flow inputs and five exponential inputs. All logical calls remain charged;
only identical fully specified exact inputs can use the local memo.
The independent checks cap changed from 1,000,000 in v1/v2 to 4,000,000 in v3/v4,
matching the numerical value of the original reference guards cap. This was a
verifier change, explicitly retained; no original scientific cap changed.
The canonical Fraction reader remains strict. Only the already matched theorem
literal 66/2^96 is normalized internally for a metadata comparison.

All source files are independently pinned in the bundle inventory.
reference/common_clock_reference.py is included unchanged for formula and
owner semantics review; it was not executed in this audit.
No Git ref was modified by this package's author.
