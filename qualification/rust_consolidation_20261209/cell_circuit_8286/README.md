# Cell circuit integration: executed validation

This package records the validation of the Cell circuit donor stack ending at
`34b75b02f2846d37e6dc871722a379c20afd660a` (PR #8286), its integration, and two
native qualification build-helper fixes discovered by actual execution.
It does not authorize branch deletion or assert semantic retention for other
Rust branches.

## Final executed source

- Candidate: `0a665e1bdf7fea3991c4bc42318a37ddd7f253ef`.
- Tree: `3417755bcf9d7e7a6a387afbcfcf9fe4d3dbb1dc`.
- Parent: `7773c4d2094ea73de12116c8238030ceace744cc`.
- Only two files differ from that parent: `build_native.py` and
  `test_build_native.py` under `qualification/cell_circuit_route_20261208/`.
- Native binary SHA256:
  `b228aa5cd8ac7d7b2857a5791bf8496258d4238ac6cf5639988ad6665372d93e`.
- All three qualification receipts bind this same binary. Cargo used Rust 1.96.0,
  explicit native target `x86_64-unknown-linux-gnu`, the locked offline dependency
  graph, debug level 0 for application/build profiles, and two Cargo build jobs.
  The build receipt preserves the full rustc link command and selected rlib hashes.

## Executed results

| Check | Actual result | Scope |
| --- | --- | --- |
| Final native build | Exit 0; 18.835 s | Exact final candidate above |
| Native circuit qualification | Exit 0; 4.723 s | 9 positive rows, 18 router evaluations across two processes, 7 child evaluations, 16 circuit runs, 39 completed activations; greedy tie controls and five refusal/failure controls |
| Native identity qualification | Exit 0; 1.959 s | Four head identity comparisons; six identity refusals and ten action-contract refusals before execution |
| Native inference port qualification | Exit 0; 10.371 s | Nine successful native calls, one expected failing child, three pre-dispatch refusals; relabeled contract changes native policy and decision |
| Equal-profile Cargo regression | Original builder: 1 failure + 1 pass; first fix: 2 passes | Real local Cargo crates; host and application feature/type identities differ while profiles are equal |
| Host procedural-macro regression | First fix: 1 failure; complete fix: 3 passes | Real local proc-macro re-export; all previous regression cases included; truly ambiguous application versions still fail closed |
| Original Rust integration tests | 6 passed | Source tree `f5f6220e00090f460ce74a33f70d3c72450f626f`; command and original log retained |
| Original Python adapter tests | 7 passed | Original merged qualification scripts; complete test log retained |
| Scoped Clippy | Exit 0 | `just fix -p codex-hepta-intelligence --locked --offline`; final production source tree `4188594500bae2fcf1100d457167fb6a51d2d0dd` |
| Formatting | Exit 0 | Final candidate; clean tracked tree and diff whitespace check |
| Archive blob policy | Exit 0 | Exact `9f59e0e4...` to `9bd9a475...` integration; 35 changed files; 512,000-byte threshold unchanged |

The gates use freshly created local fixture state. Their receipts explicitly
claim no production authority, no learning-utility result, and no fresh encoder
forwards. The expected failing child is a passing negative control; it is not
counted as a successful call.

## Discovered failures and fixes

The original small executor failed twice while rustc compiled `rama_http`
(signal 9 / SIGKILL; two jobs, then one). The surviving wrapper logs and result
receipts are retained. The two original `/tmp/.../cargo.stderr` files became
unavailable across that executor's reconnect; their absence is explicit in
`local-evidence-recovery.json`. No memory-exhaustion cause is claimed.

Desktop attempt 1 compiled Cargo successfully, then refused two equal-profile
Tokio and serde_json host/application artifacts before bridge rustc ran.
A real Cargo fixture reproduced this. The first fix used an explicit compiler
host target and bound selected `--extern` rlibs to both the application profile
and its target directory.

Desktop attempt 2 compiled Cargo successfully with that first fix, then bridge
rustc failed with E0463 because host procedural-macro metadata was outside the
dependency search path. Replaying the exact link command with the host dependency
directory added succeeded. A proc-macro fixture reproduced the same failure.
The complete fix includes that host directory for dependency lookup while
retaining application-only artifact selection and ambiguity refusal.
Desktop attempt 3, on the final source identity above, passed all gates.

All complete desktop Cargo artifact streams, compiler stderr, wrapper logs,
build receipts, fixture JSON, process evidence, and SQLite fixture stores are
retained in the archive. Native executable binaries and dependency libraries are
excluded from the archive; their actual hashes and full reconstruction commands
are in the receipts. The earlier immutable donor archives remain unchanged in
the existing repository, with exactly scoped allowlist entries and verified
original SHA256 values.

## Source and branch audit provenance

The already-published historical audit is commit
`5a6238abdadaac59898468ba0d4c84eebbf3e069`, directory
`qualification/rust_consolidation_20261209/history_audit/`.
Its original 18 datasets were restored and byte-for-byte checked; all 31 created
remote Git blob IDs were independently verified. The complete verification
receipt is included here, without duplicating the historical package.

The historical classifier uses baseline
`494689d10dde0883f9140b9ed6c42f1c97833fac` and frozen-head SHA256
`c11c994c644e8ff854c6792eba19a603be4bab5e0262ecbbef158e095b8d7a95`.
It conservatively protects 1,497 refs. The original published audit remains
bound to its original `9f59e0e4...` candidate.

An appended graph-only ranking at parent `7773c4d2...` finds 194 frozen refs
reachable, including 180 ordinary Rust refs, and 5,389 ordinary Rust refs still
uncovered. The separate candidate advance proof records the ten Cell stack refs
newly covered by the true integration merge. These are ancestry counts only;
they do not prove semantic preservation or authorize retirement. HIA-named and
HIA-history exclusions remain in force. No remote branch refs were changed by
this validation lane.

## Read and verify

Readable key receipts are outside the compressed payload. `MANIFEST.json`
contains the exact size and SHA256 of every archived member and each payload
chunk. `verify_package.py` concatenates the payload chunks in order, verifies
the compressed stream, inspects only regular relative members, and verifies
every member byte-for-byte. It does not execute archived content.

```sh
python3 qualification/rust_consolidation_20261209/cell_circuit_8286/verify_package.py
```

`PACKAGE_VERIFICATION.json` records the completed roundtrip. Exact original
logs and receipts are preserved even when an attempt failed. The final package
adds evidence files only beyond the two reviewed qualification scripts.
