# Persistent sequential helper — reviewed preparation

This revision implements the proposed one-helper, one-outstanding-query protocol for the fixed saved88 route fixture. The six Python sources and four documents are frozen by SOURCE_FREEZE_V1.json. Root has read all six complete sources and the full protocol/runtime/provenance documents; ROOT_SOURCE_REVIEW_V1.json records that scope.

The design history is in ../native_persistent_sequential_helper_design_v1/. That original design is preserved as history. This executable preparation corrects its inherited CPU hard-limit conflict: owner soft/hard CPU is 15/25 seconds and helper CPU is 25/25 seconds. The owner also has a 115-second main deadline and a second alarm five seconds later that exits124 if cleanup has not completed.

All replies remain provisional until the parent receives an authoritative exit0, verifies all176 postexit snapshots, confirms unchanged sources and runtime, and retains complete bounded evidence. A live helper reply never asserts process termination. External Runtime generation leases and production adoption are not implemented in this revision.

Current status: source reviewed, no new helper/native/model/control execution. The sixteen literal wire controls are prepared separately from the scientific owner. A later actual record must bind a new explicit admission to these exact bytes; this directory's SOURCE_ONLY preparation records are not rewritten into actual results.

The original339-file Hepta closure, original ELF/body and earlier single88/batch88 experiment are unchanged. Private staging paths and preparation history are retained in the private delivery, outside this public frozen source roster. New Library delivery remains pending because the local executor is offline.
