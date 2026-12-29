# Receipt-based container sizing

These tools read metadata. They neither import the measured scripts nor open arrays, containers or checkpoints. No protocol pin is issued. Keep authoritative metadata, inputs, source-independent pins and resulting projections separate from this directory. Use Python 3.10 or later. The public profile constants match trnm-data-availability in tree 13d704ef5603c38d55f23476c8fd91b7b697d663.

## Reproduce

Run on the controlled manifest owner with only the approved manifest and its independent digest. INDICES holds space-separated zero-based indices covered by the prior measured change record. BATCH is the number of full-piece arrays per group. PIECE is the fixed, maximum TCM1 storage-piece length. The script writes a metadata projection to standard output. Keep this output on a private channel. The original manifest never needs to leave the owner.

```sh
python3 -IB axis75.py "$MANIFEST" --digest "$DIGEST" --piece "$PIECE" --batch "$BATCH" --indices $INDICES
```

Run on the holder of the prior records with PYTHONDONTWRITEBYTECODE, e.g. with the -B switch below. The format directory contains receipt.json, roundtrip.py and process.json. The projected change directory contains bytes.json, cell_bytes.py and receipt.json. Independent input pins map report, writer, session, edit, edit_program, edit_audit and axes to the SHA-256 of the respective file bytes, including newlines. The verifier returns JSON on success. It refuses mismatched files and unsupported evidence shapes. With --source it also verifies the 27 cited public files. Omission checks only the reference package.

```sh
python3 -BO verify75.py --format "$FORMAT" --edits "$EDITS" --projection "$PROJECTION" --pins "$PINS" --source "$PUBLIC_CHAIN"
python3 -BO profile63.py --public-check --source "$PUBLIC_CHAIN"
```

The format receipt is the canonical writer stdout including its final newline. The process receipt's private_receipt_sha256 binds a distinct full supervisor record absent from the projected evidence. For the earlier edit the original standard-output records differ from the agreed projection. The verifier binds reader_artifacts and both reported terminal statuses. It cannot reconstruct the private supervisor records, the original payloads, or the deleted containers.

## What the comparison establishes

The metadata pass reads only one pinned manifest. It reconstructs the complete tensor spec and grouping digests, validates one physically flat F32 file per logical tensor, then rebuilds the expected writer header, physical order, shape/dtype/range descriptor and reverse-file mapping digests. The desktop pass verifies those values for every pack against the actual official-writer report. Earlier checks using the official library cover payload equality. No weights are reparsed in this pass. The estimated TMT1 byte length is a count formula from tensor.rs 153–200. It is not the result of executing the Chain reader.

The change record covers a prepared edit to the first output coordinate. Only the report's measured positions and counts apply. File byte intervals include the actual eight-byte prefix and padded JSON header. All intervals are zero-based and half-open. Changed-row intervals describe F32 word ranges. A changed word may contain unchanged bytes.

The piece and leaf estimates assume the same names, offsets, logical shapes, C order, dtype, header, file ordering and all other bytes. They do not prove that a second container was emitted, accepted, transferred or used. A changed file contributes every chunk reference under its new manifest. Same-byte cache reuse and complete-catalog count are different quantities. Per-provider historical records remain charged. Rebuilding a complete paid plan may consume another obligation for every covered group. Provider arena capacity excludes catalog, cache, metadata and operational margins.

The full envelope adds the measured source sidecar and three positive one-piece upper bounds for composition, environment worker and runtime snapshot. These are budgeting assumptions. An original sidecar containing original hashes can be retained as historical metadata only. It cannot bind modified content. Updated bindings, a new manifest, configuration, owner context or environment may change the union. A context change can give every model file a new TCM1 identity. A separate CRR2 estimate includes this disjoint case.

## Public reader follow-up

For an independent positive test, produce a tiny newly generated public F32 fixture with the official writer and re-open it with the official reader. Use only public names, arrays, shapes and code. Preserve the exact writer version and distribution provenance, eight-byte little-endian header length, padded header digest, original key insertion order, on-disk order, shape/dtype/offset table, C-order payload witnesses and whole-file bytes and digest. Include a vector and a matrix, and use independently pinned expected values. Keep the byte fixture immutable.

In the Chain test, construct the real TCM1, TCD1, TMR1 and expected TMT1 roster and call CellTensorContractV1::verify_reader with the correct root, owner pin, canonical file index and original deadline. Assert the reported contract, model root, index, tensor count, bytes and full-file digest. A resident typed test must additionally read the two tensors by the expected identities and compare exact C-order payloads. Neither test grants production eligibility.
