# Complete public qualification entry contracts — DRAFT

No input bytes were materialized and no reference, Rust compiler, Bellman computation, control, private input or provider was executed while authoring these files.

## Fixed shared protocol

All Python entries require the one integrated owner protocol:
- schema: hepta33-integrated-public-owner-protocol-v1
- status: FROZEN_FOR_ONE_PUBLIC_RUN
- cases: grid_complete_33, nongrid_weighted_alias_complete, in that order
- source_bindings_complete=true and artifact_capacity_proof_reviewed=true
- source_files: paths relative to the bridge root with exact bytes/SHA256
- python_phase_limits.prepare: 5 process CPU seconds / 15 wall seconds
- python_phase_limits.reference: 50 process CPU seconds / 100 wall seconds.

These are upper limits. The ordinary owner's inherited lower remaining-budget limits remain authoritative. No Python entry raises resource limits or starts another process. The owner separately authenticates its repository-relative execution_source_files map and the exact subset relationship to source_files.

## Preparation

`/usr/bin/python3.12 -I -B -S prepare_inputs.py --output INPUTS_DIR --protocol PROTOCOL --protocol-sha SHA`

Exactly two calls to public_fixture.make_case occur. These are public constant byte construction, not forward or reference evaluations. Each case's six returned files is create-only and file/directory synced before the external layout/count gate. The result is PREPARATION_RESULT.json with status COMPLETE and all twelve file pins. PREPARATION_JOURNAL.jsonl and PREPARATION_PREFIX.json retain the original construction/retention prefix. An error retains PREPARATION_FAILURE.json when owned storage is available and exits nonzero; nothing is retried or removed.

## Native

Use the previously specified exact six option pairs. One native process is allowed for each case; case B cannot start after any failed or unknown case A phase. The native main changes relative to b070 are solely directory-sync completion, fail-on-any-IO nonfresh guards and full Prefix before/after equality, plus bounded diagnostics. All object math, two wire snapshot calls and the three case-B wire-only observations remain unchanged.

Every save syncs the file and its parent directory. A successful newly created native output directory syncs itself and its parent. Snapshot receipts preserve codec, file-sync, parent-sync and prefix-retention errors separately. Any missing or failed sync prevents complete qualification. The two nonfresh IO implementations count and immediately return Error on any read/write/flush. Full cloned prefixes are compared after restoring only rejected_reentry; both original Debug representations are retained before the gate.

Normal stdout is one bounded fixed-schema summary (less than 2 KiB for the admitted case/count domains). Failure stderr emits at most two diagnostic records, each limited to 1024 Unicode detail characters; at most six escaped ASCII bytes per character gives a combined bound below 16 KiB. Full primary error text is retained in the owned NATIVE_RESULT.json when storage succeeds. A limited diagnostic explicitly reports its full byte length and whether its detail is complete. It is not called a complete error artifact.

The root's original fee_cache_guard.rs is copied unchanged from 061f5936a3a8654a231e6683184b887e145690ec, 12160 bytes/SHA256 7a2432cb4aa871e6cba3f780b79cd82a232d8eb8fd894bfb6e44d3556b3ee956. It is a compile dependency; this source operation does not invoke it.

## Independent reference and wire readback

`/usr/bin/python3.12 -I -B -S reference_cli.py --case NAME --input CASE_DIR --native NATIVE_DIR --output CHECK_DIR --protocol PROTOCOL --protocol-sha SHA`

The owner must already have reaped the corresponding native process and authenticated its original outputs. The CLI checks all six prepared inputs and, independently of public_fixture, checks every stored coefficient/control/root word against the two public formulas. This is input validation, not another forward/Bellman computation. It does not call make_case again.

Exactly one full-path Fraction reference runs before any candidate action/Q/chart is parsed. Returned reference nodes are each preserved once in REFERENCE_JOURNAL.jsonl. REFERENCE_PREFIX.json uses a lossless reference to each already-fsynced whole journal record: byte offset, byte length, SHA256, record index and value SHA. A purported completed-node reuse must match its original whole value bytes; a mutated node rejects. Incomplete nodes remain inline. The same recursive encoding preserves any nested failure pending event without copying all completed nodes again.

RETURNED.bin is independently parsed as inert canonical records. All complete node/action/outcome paths, legal Q values, charts, fees and branch values are compared. Successful comparison records retain their exact identity and returned Boolean; numeric values remain in the original native wire and original reference nodes. A failed comparison preserves full actual and expected values before raising. WIRE_READBACK.json is grammar-only. WIRE_COMPARE.json has status PASS only after the full comparison.

Added source-only census checks count literal fee operations independently from the reference continuations: WAIT=4, READ/REPAIR=5. Attempted and returned must equal this count and must not exceed 5550; wide attempted must not exceed 1415446 and equal returned. These are integer count checks, not new arithmetic primitive calls.

The same Python process finally calls reference85.qualify_case exactly once. It consumes the same six original bytes, NATIVE_DIR, a fresh CHECK_DIR/extras and a no-argument budget callback. Its original returned dictionary is saved before requiring status COMPLETE_PUBLIC_SOURCE_REFERENCE. The single reference process includes the source-profile observations, all six-state/specific-refusal comparisons and fee checks; it launches no native child.

Final REFERENCE_RESULT.json uses status COMPLETE only after all original outputs, prefixes and comparisons are retained and the current phase budget passes. Its final receipt/exit tail is observed by the ordinary outer owner.

## Current bounded-output proposal

Per reference case: REFERENCE_JOURNAL <=32 MiB, WIRE_COMPARE journal <=12 MiB, all small metadata/failure records share <=8 MiB and <=16 files. Of that small pool, normal work may use at most 4 MiB, preserving at least 4 MiB for failures. Each small file is <=4 MiB. Runtime extras' independently enforced 8 MiB per case are additional, not charged to this 52 MiB pool. A cap failure retains its existing original prefix and is not converted into success.

The initial proposed owner 128 MiB artifact was never frozen. The ordinary owner is now preparing 256 MiB artifact / 240 MiB raw bounds, pending complete source-specific proof for four wires, native IO diagnostic prefixes, these reference journals, runtime extras, source/ELF, all command streams, failures and archive overhead. No compression ratio is subtracted in that proof. Whole 300 CPU / 600 wall remains unchanged. This file does not authorize execution or certify the unclosed capacity.

## Scope

These are two predeclared manufactured six-tick laws, including nonnormalized independent b and full-prefix RN charges. They are not original OwnTableLaw constructor/table-key equivalence, cached Oracle.q identity, original installed Hepta85/H49 F64 or real-checkpoint quality. No private input, old experiment, RNG, optimization, deployment, retry or stopped private publication work is involved.
