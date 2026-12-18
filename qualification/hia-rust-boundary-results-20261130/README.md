# Real Rust CellHead ↔ HIA: two complete archived executions

This evidence accompanies [source PR #7714](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7714). It preserves both original GitHub Actions artifact ZIPs, including native ELF bytes, original logs, manifests, and the first run's formatting failure. It does not modify runtime code, adopt a native slot, run training, or repeat the native execution.

## Result and scope

Both executions cold-loaded the same canonical CellHead bytes through the actual pinned Rust crate and compared its Q24 output with freshly built HIA machine code:

| Check | First run | Second run |
| --- | ---: | ---: |
| First-pass scalar outputs exactly equal | 51 | 51 |
| Measured repeated HIA scalar calls | 255 | 255 |
| Native traps matched to Rust rejection | 7 | 7 |
| Encoder / generation / cell / width binding refusals | 4 | 4 |
| Canonical codec / digest / zero generation refusals | 4 | 4 |
| Actual original-crate tests | 244 passed, 0 skipped | 244 passed, 0 skipped |
| Research-caller formatting changed | Yes | No |
| Tracked original-source formatting changed | No | No |
| Complete workflow outcome | Failure at caller format gate | Success |

The 51 scalar values correspond to 13 complete valid head evaluations across two finite three-dimensional fixtures. The repeated HIA run uses five measured repetitions plus one warmup per scalar case. The Rust repeated path evaluates 65 complete heads and includes owner result allocation, digest construction, equality checking, and `black_box`. These are correctness observations, not a statistical performance comparison.

Negative native cases actually terminated with SIGABRT. Binding and codec refusal cases actually executed the Rust owner and canonical artifact loader. No historical Python forward result was substituted for Rust execution. The original limited-domain research in PR #7711 is an independently preserved earlier experiment; its counts are not merged into either run here.

## Exact source identities

- Original Rust subject: `a8e9eebbdf37ce9c2d6f0edd4b23f7f536f395b9` (PR #7708).
- Prior canonical fixtures and corrected lowering: `844f2272620510b06f08fdc9d5551bb8a65e6fc9` (PR #7711).
- External direct HIA compiler: [Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548).
- First caller / workflow source: `46bb863d6ba61e710b2b57f831c5969fd5bdd233`.
- Second caller / workflow source: `115d42f85b4a8f9d5ad4312446ebf2c6fe18e2dd`. Only the two Rustfmt whitespace changes from the first run were applied.
- Both predeclared protocol bytes: SHA256 `238c2f8b68b218f7e390e5abfc7b67057921d6827c7105bbb33e671a58c2da84`.

The compiler above is distinct from the installed live HIA MCP worker. These runs used the pinned direct x86-64 Linux compiler and child runner, not the installed worker or a production runtime slot.

## Original runs and archives

| Item | First run | Second run |
| --- | --- | --- |
| Run | [46536199963](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46536199963) | [46537566144](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46537566144) |
| Job | 142262673201 | 142267449721 |
| Original artifact | 15433853054 | 15434452855 |
| ZIP bytes | 80,152 | 79,778 |
| ZIP member count | 91 | 90 |
| Manifest-pinned members | 90 | 89 |
| ZIP SHA256 | `16212718adec2d1b32859b73978a211dbf9ae8036efed36d01d324a06e16c6bf` | `90c342422a614b927712c1783182a3daa2dfa468e3be1266199ac06e70223aaf` |

Each original manifest covers every archive member except the manifest itself. Every member's byte count and SHA256 was checked against that manifest; complete ZIP identity was checked against the download identity. The first archive includes its original `FAILURE.json`; the second does not. Readable result, gate, command, manifest, and full crate-test log copies are included beside the archive.

The archives are stored as base64 so all original bytes, including the two small fixture ELF files, remain available after GitHub's artifact retention expires. They contain neither a trained model checkpoint nor a training dataset. Base64 encoding is storage, not a new native execution.

## Observed costs

These are raw scope-specific observations from two finite correctness runs. They are not repeated independent benchmark trials and do not justify a speedup claim.

| Scope | First run | Second run |
| --- | ---: | ---: |
| GitHub job wall, including setup (one-second resolution) | 58 s | 69 s |
| Queue before job | 242 s | 16 s |
| Boundary runner, before crate and format gates | 24.533135 s | 30.355472 s |
| Boundary runner including crate and format gates | 35.953652 s | 44.944489 s |
| Cargo release build wall | 21.765087 s | 27.482531 s |
| Cargo build child CPU | 33.022540 s | 42.939931 s |
| HIA source preparation wall | 0.846752 s | 0.802017 s |
| Primary HIA build and link wall | 0.116534 s | 0.142825 s |
| Cancellation HIA build and link wall | 0.049311 s | 0.069756 s |
| Original crate command wall | 10.540053 s | 13.904007 s |
| Original crate command child CPU | 20.294315 s | 26.937346 s |

For the second successful run:

| Native / Rust operation | Recorded cost |
| --- | ---: |
| Primary first-pass child wall, 48 scalar cases | 101,962,512 ns |
| Primary first-pass FFI calls only | 55,558 ns |
| Cancellation first-pass child wall, 3 scalar cases | 98,789,225 ns |
| Cancellation first-pass FFI calls only | 12,452 ns |
| Primary repeated child wall, 240 measured scalar calls | 100,876,850 ns |
| Primary repeated FFI calls only | 208,243 ns |
| Cancellation repeated child wall, 15 measured scalar calls | 94,371,589 ns |
| Cancellation repeated FFI calls only | 14,056 ns |
| Rust cold artifact decode, primary / cancellation | 12,784 / 14,838 ns |
| Rust first 13 valid complete owner evaluations, total | 7,133 ns |
| Rust repeated 65 valid complete owner evaluations, total | 31,630 ns |
| Rust 13 valid encoder calls, total | 16,441 ns |

HIA FFI-only times exclude process startup, input preparation, and output snapshot work; native child wall includes that boundary. Rust timings include different work, so their raw numbers must not be divided to claim HIA or Rust speed superiority. Build and source-preparation times are included above because they matter for one-off updates. Authoring, operator review, and model-token costs were not measured.

## Verify the preserved evidence

From this directory:

```sh
python3 verify_archives.py
```

The verifier checks complete ZIP byte identity, exact file and manifest cardinality, every member's hash and size, the archived result counts, each run's actual crate summary, and preservation of the first format failure. `VERIFIER_RESULT.json` and `VERIFIER_STDOUT.jsonl` record one actual execution of this archive-integrity check. This is a readback check, not a fresh CPU execution or independent authentication of the remote host.

To inspect every original file without changing the stored archive:

```sh
python3 -c 'import base64,pathlib; p=pathlib.Path("second/EVIDENCE.zip.base64"); p.with_suffix("").write_bytes(base64.b64decode(p.read_bytes(), validate=False))'
```

The source PR's pinned workflow and protocol provide the complete fresh-execution procedure. This results-only PR intentionally does not re-trigger those native runs.

## Remaining boundary

This closes the actual Rust-codec / Rust-owner versus HIA execution boundary for the declared finite three-dimensional affine Q24 fixtures. It does not establish equivalence for arbitrary networks, all encoders, all native dimensions, cross-user training, Circuit emergence, training-time savings, or proof of useful work. Runtime authority remains DENY_ALL, and all training-benefit and production-adoption claims remain false.
