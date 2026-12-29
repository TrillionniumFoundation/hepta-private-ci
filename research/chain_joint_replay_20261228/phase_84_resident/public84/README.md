# Native TMT1 and resident compatibility check

This independent Rust caller uses the public trnm-data-availability library on the exact public tree recorded in sources.json. It does not alter the library or add a production entry point. The two-tensor public fixture is the 172-byte reference produced with safetensors 0.8.0, comprising a length-three F32 vector and a two-by-three F32 matrix. The expected little-endian payload bytes are specified separately in fixture.py.

## Review

The public revision is 0992ec708fa08ade6a2128e21262f88a0f714e35, tree 538f5baf08762f5d5a1ca34b44334ee6a2001b1b. The build workspace was reconstructed from a prior index and the verified public source changes. 5,692 non-evidence files were verified byte for byte, with 36,222 evidence entries retained in the index only. All 162 locked package archives were verified against Cargo.lock. The build used the repository compiler, one offline release job, a fresh target and a dedicated persistent temporary directory. commands.json retains both early caller compilation failures. The first selected the non-project compiler outside the workspace. The second expected a report from prepare_cached, which returns unit. The final caller compiled under the project compiler, reads pool.usage() and treats compiler warnings as errors.

The caller accepts a local owner-supplied plan and fixed independent whole-file digests. It first verifies every file before placing any payload in a fresh scratch SQLite cache. It encodes and decodes a TMT1 tensor contract and a TMA1 model manifest. Only the transient manifest and content identifiers are handed to the next process through the parent. A second process verifies the whole files again, opens the existing cache read-only and rebuilds the model bindings from the retained manifests and independent tensor specs. It verifies all members with verify_reader, prepares one cached closure, drops the database handle and calls admit_local_tensor_model. Those three stages share one original ten-second deadline. Initial packing, file prechecks, metadata assembly and subsequent caller-side digest comparisons are outside this deadline. No overall latency conclusion follows.

The application checks every tensor name, ordered shape, F32 type and byte length, hashes every copied byte against its independent expected payload digest and compares selected read_f32 representations with the copied little-endian bytes. The sample exercises the first and last values of both tensors. This separate caller does not claim that all individual read_f32 offsets were rechecked. The reference repository test remains unchanged. The local identifiers represent only a test loader context. No signing, lineage approval, selection, deployment or inference takes place.

## Offline checks

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify84.py
```

The offline check recomputes the Git tree using sibling entries, binds the reference file bytes to the tree and checks the archived code and public receipt. The SHA-256 in pins.json is a file identity, not a signature. This source package does not include the ELF. If the original executable and pins.json are in a writable trial directory, use the following command to rerun the small public fixture there.

```sh
python3 -IB verify84.py --original "$TRIAL_DIR"
```

To rebuild in a clean environment, provide a project checkout accepted by the project preflight, the pinned Rust toolchain and an already populated offline Cargo home. Set NEW_DIRECTORY to a previously nonexistent persistent directory outside the project. The helper builds the same source and checks the fixture. A different local toolchain environment may change the executable digest, which the helper reports separately from functional agreement.

```sh
python3 -IB build84.py "$PROJECT" "$NEW_DIRECTORY"
```

The original run used the library command in commands.json and an independent rustc invocation from the same workspace. The standalone rebuild helper was assembled from those commands. No local data, deployment permission or outside network is required for the example.
