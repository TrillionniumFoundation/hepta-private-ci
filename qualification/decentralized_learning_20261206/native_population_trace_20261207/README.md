# Native HCSN population substep: source-bound numerical trace qualification

This independent research candidate ports the frozen Python FP32 Thomas / escape / reset / age substep into codex-hepta-neuron under **hepta.hcsn.population-step26-age2.native-f32.v1**.

**Actual result:** 439 native tests passed, 0 skipped; all 3,840 native steps (96 chains × 40) matched the original Python before / solved / after bits. Exact Fraction replay of 1,470,720 normal binary32 operations and 898,560 recorded values passed; all complete local residual bounds and 11,520 mass-aware feature-message bounds passed. A solve-only residual bound underestimated the true local error on **1,098 actual native steps**. Exact mass drift was nonzero on all 3,840 steps.

The proof is scoped to the supplied original rate tape. This is not a full native nonlinear forward, a continuous-rate ν certificate, a global stability proof, a fresh task-quality experiment, a training speedup, or PoUW authority.

## Files

- PROOF.zh-CN.md: full derivation, actual counts, assumptions, limits, runtime identities.
- CALL_GRAPH.zh-CN.md: concrete native call paths and why the old planning/activation/phase paths do not implement this exact population law.
- PROTOCOL.json: frozen workload and gates.
- INPUT_MANIFEST.json: source URLs, Git blobs, and SHA256 for original code, tables, parents, and data.
- SOURCE_MANIFEST.json / ENVIRONMENT_BINARY.json: actually compiled source and executable identity.
- capture.py: the actually executed observer/constructor adapter; original arithmetic methods remain unchanged.
- oracle.py: independently written integer/Fraction binary32 replay and exact residual checker.
- ORACLE_RESULT.json / NEGATIVE_CONTROLS.json / CAPTURE_RESULT.json: actual observed outcomes.
- PORT.patch: only the four native changes, based on the frozen native tree.
- native/: readable copies of the actually tested Rust kernel/tests/runner/lib changes.
- complete-evidence.tar.xz: deterministic full evidence archive, including original inputs, raw traces, every step bound, binary, logs, adapter variants, failed runtime-install receipt, and immutable call-graph query output.
- EVIDENCE_MEMBERS.json: full archive member size and SHA256 list.
- MANIFEST.json: reviewable file and complete archive hashes.

## Source and execution identity

Native baseline commit: 19abea1ce8eada2716361c87f8113f1af3b7c227; codex-rs tree: 97921812e7b0c4b595ad429f4a0441500a7efc5b.

The isolated Mac checkout reconstructs the immutable projection tree 1b0a9db07c36c7c7b7862951082b0e5aef8b9846 as local baseline commit 6ea8dadd498c6c8dd54734a0817dead62ef94450.

Actually tested local source commit: aec74d46050227e60b9cbfc11abf8af452cc9784; codex-rs tree f1a5d29c2a0acb0e228fac4e8c5cd24ed13fe662. Scoped just fix and just fmt both exited 0 with no diff.

Actual project compiler: rustc/cargo 1.96.0, LLVM 22.1.2, aarch64-apple-darwin; Nextest 0.9.143. Run ID c7adf917-305c-46de-9dc5-4d6a7a610c37.

Actual source capture: Python 3.9.6, NumPy 2.0.2, SciPy 1.13.1 on macOS arm64. The old-version isolated install timed out; that attempt is retained and not passed off as a successful or identical environment.

Original Python source: commit 951e6f06b6b5a0595a3714df7767426f8e71c546, dynamic_network/deployment_precision/backend.py. Binary32 TABLES are the exact retained export identified by INPUT_MANIFEST.

## Replay

Extract the complete archive into a new directory. The original evidence is read-only input; replays must use new output paths.

1. Apply PORT.patch to a clean checkout with the stated codex-rs base tree. Run `just test -p codex-hepta-neuron` from repository root using an independent CARGO_TARGET_DIR. The original command/environment is recorded under native-attempt01/EXECUTION.json.
2. Build the example with `cargo build -p codex-hepta-neuron --example hcsn_population_trace` from codex-rs. Execute it with arguments pointing to retained python-attempt01/python_frames.jsonl and a new native output path.
3. Execute the retained oracle with the new native JSONL, the original Python JSONL, inputs/TABLES.json, and a new result directory. CLI: `python3 port-v1/oracle.py NATIVE.jsonl ORIGINAL.jsonl inputs/TABLES.json NEW_RESULT_DIR`. It needs only Python standard library.
4. To regenerate the original Python capture, create a separate new task root containing the retained INPUT_MANIFEST.json, PROTOCOL.json, inputs/, upstream/ and capture-runtime01/capture.py. That script computes its root from its parent directory and creates python-attempt01 exactly once. Use the explicitly checked package versions; the script refuses a different NumPy/SciPy runtime.
5. Compare output hashes and full results. A different platform/runtime may require a separately declared profile; do not silently substitute it for this receipt.

The archive executable is the actual debug aarch64 Mach-O trace runner; its SHA256 is 68ab10e469d7961cffd037cffd55533cd604cb50c5153f88c035b9507f0c3979. Executable identity does not prove compiler/hardware correctness.

## Review boundary

The new code grants no dispatch, selection, training, publication, source-use or Chain-reward authority. Existing owner/TaskFlow/HIA services are not modified. Synthetic corruption is clearly separated from normal native execution; raw oracle aggregate counts include its 331 extra rounded operations and 181 value comparisons, which are excluded from the normal counts quoted above.

GitHub API write rate limiting was reported by the parent audit. This candidate is first frozen in an immutable local Git commit with a portable archive. No credential substitution or quota probing is required to continue the numerical work.
