# TRAIN wrong/correct guard removal, three fixed arms

Read THEOREM_AND_DESIGN_ZH.md, FIXED_SELECTION.json and PROTOCOL.json first.

This is a separate source-only draft: ORIGINAL379, WRONG22_RELAX357, CORRECT22_RELAX357. The 22 wrong rows are 11 original mirror pairs (8 Markov, 3 forced). The correct control is fixed from complete correct dynamic pairs in the same families, sorted by original seed/pair/row IDs. It is not difficulty-matched.

Only the action-protection rows are removed. All 384 TRAIN observations and labels remain in the same 12-parameter objective and evaluation. All25 non-guard constraints, the original-parent budget4, old48 words and the current regularization anchor remain unchanged.

Theoretical necessary correct-count ceilings are362/384,384/384,362/384; none is an attainability or optimal-accuracy claim. Every returned continuous optimum requires an independent exact KKT certificate. The three fixed F32 paths keep their retained-domain checks and save diagnostic slacks for all original379 rows.

Code under source/ is callable only through run_draft.run after a new independently reviewed owner/runtime/admission exists. This package intentionally has no runnable scientific CLI, provider request, production hook or admission. It does not modify or reuse the v5 task identity. It plans3 QP calls, at most192 iterations,3 independent KKT, up to3 fixed F32 paths and1536 new exact conditional TRAIN readouts; C.score and BP calls remain0.

Actual work in this package is limited to reading saved TRAIN identity metadata and static parsing/compilation of source. See METADATA_EXTRACTION_OBSERVATION.json. The private384-row identity table is preserved separately in the Library package; its descriptor is fixed in FIXED_SELECTION.json. It contains no newly generated data.

EXECUTION_REQUIREMENTS.json and COSTS_AND_BOUNDS.json keep execution eligibility false. A later Root decision must bind a fresh owner, actual environment, complete raw output custody and unchanged resource envelope. No heldout is accepted. New synthetic blind testing is not part of this package.
