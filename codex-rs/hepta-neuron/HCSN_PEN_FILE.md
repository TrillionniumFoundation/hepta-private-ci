# Pinned HCSNPD01 file loading

HcsnPenPhaseV1::load_file accepts one fresh readable File and an independently retained Digest32. It returns the existing owned HcsnPenPhaseV1 only after the complete local image passes the original decoder. The host opens the path; the method opens no path, discovers no model and changes no selected owner state.

## Exact supported backend

The retained hcsn-pen-phase-v1.bin is a 10,664-byte fixed-profile export: magic plus all 2,664 float32 values for the 24-cell, ten-class, eight-point PenDigits predictor. Normalization, the 1,025-by-two table, embedding, bias, gains, readout and intercept are included. Numerical topology and constants are defined by the existing implementation. No external learned tensor is needed for this particular predictor after loading.

The original fixture description is fixtures/hcsn-pen-phase-v1.md. It identifies the retained pen_phase_reader export at bba0205d677fb42bbecf570df7d08dc55883b30b, original float32 export, source data archive and independent frozen scalar outputs. This change did not retrain or independently reconstruct that history.

- Model bytes: 10,664; SHA256 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74.
- Frozen eight-row packet: 500 bytes; SHA256 284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10.

This complete fixed-backend image is not a complete Hepta network, an LLM, the shared_base/adapter/head CellParameterBundle or evidence of current model adoption. The separate Agentd owner-aware HCSN consumer remains unchanged.

## File and failure contract

The method reuses the existing LockedFile shared nonblocking lock. It rejects nonregular handles and conflicting cooperating writers through the original storage errors. It checks the exact encoded length before allocating the fixed byte buffer or reading payload, rewinds, reads the full image, probes at most one trailing byte and rechecks length. The original load method then verifies the caller pin, magic, finite values, normalization and table, and decodes all fields while the file remains locked.

A successful result owns every required model field. The lock and File are released before the caller can predict; there is no partial result. Storage(JournalError) preserves the existing lock and I/O-error-kind semantics. Model(HcsnPenPhaseErrorV1) preserves the original decoder rejection, including ModelSize, Identity and Format. Both expose the underlying Error::source.

Supply a fresh independent handle, not a clone/inherited handle. These advisory locks coordinate cooperating writers; they do not sandbox arbitrary concurrent writes. The caller retains storage authorization and execution-budget responsibilities. Ordinary blocking kernel I/O is not made interruptible. Fixed encoded bytes are not an RSS bound. A verified pin is not current selection, training quality, calibration, serving authority or final-use permission.

## First native qualification

ROG runtime job 1a29cdc6121-d253-8e4c completed successfully, without cancellation or timeout. One integration-test invocation passed 11 tests: seven new File cases and four unchanged scalar/codec cases. No formatter, fixer or test rerun occurred after the final tested-source freeze.

The new cases cover offset rewind and full ownership after deleting the input file, wrong/zero pin and lock cleanup, short/trailing inputs, a Linux pre-read size check, an independent exclusive writer, same-length changed bytes and original decoder errors, and Unix nonregular handles. The unchanged tests retain the original eight scalar traces, an independent analytic constant-drive calculation and existing numerical rejection behavior. They do not constitute a new held-out model-quality trial; scalar float32 tolerances and the documented tied-class behavior are unchanged.

Commands were normal just fmt, then just fix -p codex-hepta-neuron --no-deps --locked, exact three-source freeze, then one just test -p codex-hepta-neuron --test hcsn_pen_phase --locked --test-threads 1. The scoped fix does not claim dependency lint coverage or strict -D warnings. The pre-existing unused imbl patch warning remains in the original logs. The actual toolchain was observed from codex-rs, and the original fixed .cargo/config.toml was materialized unchanged in the isolated clone.

Full qualification metadata and original target output are recorded at qualification/hcsn-pen-file-20261221-518996/native-functional-gate.json. No TCP transfer, model owner, inference admission, new training or performance benchmark ran in this gate. The earlier unsuccessful two-host artifact attempt remains a separate negative result.
