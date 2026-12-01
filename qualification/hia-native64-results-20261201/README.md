# Actual 64D CellHead ↔ HIA executions

Two independent executions of the frozen protocol completed successfully: GitHub Actions run [46542842215](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46542842215) and operator-host job `1a22efcfd10-4d5a-252` on ai395. Each used the original Rust `CellHeadArtifactV1` codec, `SharedEncoderOwner` and full head evaluation, followed by freshly compiled HIA scalar and borrowed-buffer programs. Each original Rust workspace ran **239 tests: 239 passed, 0 skipped**, then `just fmt` and clean worktree/index checks.

The reusable buffered program returned the exact Q24 output bytes of the original Rust implementation for both real trained heads. It also reduced calls across the Python/native boundary. **The current HIA byte-buffer implementation did not outperform the original Rust evaluator in these observations. No training was performed, and no training speed advantage is established.**

## Exact sources and data

| Component | Pinned identity |
| --- | --- |
| Research runner [PR #7729](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7729) | `278043effcdef6e38662b4fe0669f82350910c64` |
| Scalar and byte-buffer compilers [PR #7726](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7726) | `cbbf9240cdbc42386fbe1e32feb94a626d52dc17` |
| Original Rust subject | `3d33174a7d2d50c80b666f86000c10c3aec736f3` |
| Previously qualified Rust caller | `115d42f85b4a8f9d5ad4312446ebf2c6fe18e2dd` |
| Actual external HIA compiler | [Hepta at f33d8da](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548) |
| Frozen protocol SHA256 | `a6f821583b261e6fe0cb37b19e4de2c29f42a7c43f3e7b6d354fc46a1bdb62d9` |

Both source inventories agree exactly: 141 original subject files and all research files. The codec caller is copied unchanged into each fresh original workspace. This is a different pinned subject from the older 3D run whose crate contained 244 tests; those five tests are not added to this run's count.

The parent and child are the already trained 64-feature, 10-action native heads from the successful retention archive in run 46534932207. Their complete canonical artifact bytes are preserved inside each archive.

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| Parent, generation 2 | 3,664 | `0f818635e2ecdc63f7cdd180564eed7f0d929335a9cba3480d889d031d7ff500` |
| Child, generation 3 | 5,480 | `b2a34d0f0230c94601a9755a5979e59c11f9d078be176102f917232b453dd3c2` |
| Existing parent training source | 45,185 | `903357d085c7278b239d9bd29c55c35f98dcd313354c9af7e0d9c833f5408848` |
| Frozen first 64 rows, labels omitted | 50,140 | `f62bde7a2de9b629754f0db573953baec6195c3228ee0200bb07b2d182f50335` |

Selection was fixed before execution: the first 64 of the existing parent125 training rows, in their existing order. Pixels use the original mapping `pixel * (2^24 / 16)`. The four batches are prefixes of size 1, 8, 32 and 64. They overlap; the output counts below are not independent samples. This is neither a held-out accuracy study nor a balanced 10-class benchmark. No UCI final data was read or scored.

## Actual results in each execution

| Observation | GitHub Actions | ai395 |
| --- | ---: | ---: |
| Rust first complete-head evaluations | 128 | 128 |
| Rust measured repeat complete-head evaluations | 640 | 640 |
| HIA first scalar-row returns | 2,520 | 2,520 |
| HIA measured warm scalar-row calls | 12,600 | 12,600 |
| HIA first buffered calls | 8 | 8 |
| HIA measured warm buffered calls | 40 | 40 |
| Actual SIGABRT negative cases | 8 | 8 |
| Ingress identity refusals before native execution | 4 | 4 |
| Original crate tests passed / skipped | 239 / 0 | 239 / 0 |
| Original archived files / manifest entries | 117 / 116 | 117 / 116 |

Each head has 12 output rows: ten actions, value, and uncertainty. There are 2,520 output positions across the overlapping prefixes in each first/last-warm snapshot phase. Five measured warm repetitions compute 12,600 scalar output positions. The pinned native driver checks every measured repetition, aggregates mismatch status, and retains the last observation and captured buffer bytes. An additional warmup iteration is excluded from measured-call counts. The archives preserve all 32 positive child invocations and eight negative invocations per execution.

All three generated ELF files are byte-identical across the two machines:

| Program | ELF bytes | SHA256 |
| --- | ---: | --- |
| One reusable borrowed-buffer kernel | 22,000 | `e5e0b4673bc5f9346929c0c520e3c99a35ee2006cd24d3c1553abe69ac71cc3e` |
| Parent constant-weight scalar rows | 215,216 | `a47647dbaff492f5e5b04bbd62669589c5e04cc34f6e097703052649b98cc228` |
| Child constant-weight scalar rows | 215,216 | `a9d17770f3e30a64d138c4e8222a6760e4f0df16ad693b0c78c22a821daefa22` |

The scalar program's real ABI accepts 64 signed integer parameters for each row. The generic kernel takes weights, bias and features as read-only borrowed byte buffers, an exclusive output buffer, and a batch count. It uses the actual f33 byte load/store operations to assemble and store little-endian signed i64 values. The same generic ELF evaluates both exact heads.

For the qualified 64D domain, the absolute prefix bound includes bias and every intermediate accumulation: 1,155,173,304,420,532,224, below i64::MAX. Checked multiplication/addition and a single division toward zero preserve the original Q24 expression; feature, weight, output and nonnegative-uncertainty checks remain. This does not qualify every feature width admitted by the wider Rust API or prove the entire HIA backend.

The eight real trap cases cover an oversized scalar feature, oversized buffered feature or weight, negative uncertainty, shortened feature or output buffer, zero batch, and batch above 64. In the negative-uncertainty case, the first eleven output words had already been written and match Rust. The last word remains the initialized zero. The native call traps and the whole batch is rejected; those partial bytes are only diagnostic evidence. The code does not promise transactional rollback.

The generic kernel does not authenticate model identity. The frozen ingress separately binds canonical head bytes, head and encoder digests, generation, cell, feature layout, source row IDs, exact arguments and compiled ELF. Four explicit substitutions—head digest, encoder, generation and layout—were rejected before native invocation.

## Costs, including setup and checks

These are two finite diagnostics on different machines, not randomized performance trials. Rows below are nested scopes; do not add all rows together.

| Measured scope, seconds | GitHub Actions | ai395 |
| --- | ---: | ---: |
| Whole job, including checkout/tool steps and publication | 75 | Not measured as one host job |
| Runner including original tests and format checks | 47.759340 | 43.700279 |
| Runner before original repository gates | 36.432541 | 31.712635 |
| Original Rust release build command | 24.325920 | 14.238226 |
| HIA generic kernel emission and linking | 0.114495 | 0.103066 |
| HIA parent scalar emission and linking | 1.006292 | 0.695543 |
| HIA child scalar emission and linking | 0.991233 | 0.686367 |
| Parent source/digest admission | 1.859537 | 1.277909 |
| Child source/digest admission | 1.888244 | 1.347307 |
| Original crate test command, including preparation | 10.437460 | 11.735147 |
| Actual nextest test execution from raw log | 0.770 | 0.662 |

The local outer wrapper measured 43.768150 seconds and 55.092066 child CPU seconds. Before that, a failed official-tool download took 3.855617 seconds and returned HTTP 618 `jwt:expired`. It installed no tool and ran no model. A separate, recorded preparation used the same official assets with fresh redirect queries and exact SHA256 checks: 48.004926 seconds, including both tool downloads and three exact source checkouts. These three measured local intervals total 95.628692 seconds. Host readiness probes, earlier input freezing, authoring, connector latency, readback and publication are outside that sum. The existing Cargo package cache was declared; this is not a clean-room, empty-cache build claim.

The complete official just 1.59.0 and nextest 0.9.152 archive/binary pins, preparation commands, stdout/stderr, failed traceback and successful tool versions are in the metadata archive. No replacement `just` wrapper was used. The CI job spent 948 seconds queued before its 75-second execution; queuing is not model CPU time.

At batch 64, the following warm observations each correspond to five repetitions of 64 complete heads, or 320 heads:

| Host / head | HIA scalar FFI, ms | HIA buffer FFI, ms | Scalar child wall, ms | Buffer child wall, ms | Rust full-head evaluation sum, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| CI / parent | 31.566041 | 14.976915 | 192.518208 | 101.305799 | 0.343425 |
| CI / child | 31.372281 | 14.934131 | 192.172339 | 101.612393 | 0.360564 |
| ai395 / parent | 18.487062 | 8.701760 | 141.017655 | 79.393007 | 0.242150 |
| ai395 / child | 22.737453 | 10.012336 | 146.692060 | 96.742229 | 0.233704 |

The HIA FFI scope includes the Python-to-native call; buffer reset and full-byte hashing are outside that narrow timer but inside child wall time. Rust's timer includes the actual full-head evaluation owner, uses in-process calls, and excludes encoder execution and artifact decoding, which are separately recorded. These scopes differ; no cross-language speed ratio is asserted. The data nevertheless offers no evidence that this HIA implementation is faster than native Rust. Its byte assembly, checked scalar loops and FFI/child overhead need to be addressed before any performance claim. The narrower demonstrated benefit is fewer FFI calls and one reusable kernel instead of recompiling the weights.

`TIMINGS.csv` retains all batch/phase/mode measurements. Each original `RESULT.json` also records input preparation, expected-output hashing, admission, FFI, child wall and post-readback checking. `RUST_TIMINGS.json` derives codec, encoder and full-head totals from the original per-row Rust receipts. The archives contain those complete receipts and all original build/link reports.

## Retained bytes and verification

| Archive | Bytes | SHA256 |
| --- | ---: | --- |
| Original GitHub artifact 15438915592 | 412,443 | `b3c01e03207386ad948157e61437bc3fc98beab3ec64fd97b2e3303b7ed528d9` |
| All original local execution files, packed after execution | 419,360 | `0ed7e294ecdd739d78e9b222046773a8af18521ff719569770c125686479d2d9` |
| Preparation failure/success, wrappers and job provenance | 40,550 | `e4e890618b028b13f4ae25f493dd2d3a62a773a5614d844035debd60cee33ee6` |

`ARCHIVES.json` pins every base64 part and archive. The original GitHub ZIP is preserved byte-for-byte. Local packaging changes only the archive container; every original file is checked against its execution-time manifest. Each model execution archive contains 117 files with 116 manifest entries. The metadata archive contains 72 files with 71 entries. The small readable copies of results, manifests and logs are conveniences; the complete archives are authoritative.

Run:

```sh
python3 qualification/hia-native64-results-20261201/verify_archives.py
```

This offline reader verifies all archive parts, complete manifests, exact frozen input features and row IDs, canonical head and source identities, positive native cardinality, all retained scalar values and actual buffer bytes against actual Rust, eight real traps, four ingress refusals, the late-trap partial write, test counts, gate order and byte-identical ELF outputs. It never launches Rust or HIA. Its actual retained result is `OFFLINE_VERIFY.stdout`; job `1a22f079699-4d5a-25d` exited zero, with 0.037272 seconds inside the verifier and 0.075138 seconds for its wrapper. This readback is not described as another model execution.

To reproduce new native executions, use the pinned runner in PR #7729 and its three exact checkouts and tool versions. That will create new timings and receipts; it must not overwrite or be confused with these archived runs.

## What this closes, and what remains

This closes a bounded cross-runtime integration question: real native 64D CellHead weights can be cold-decoded by original Rust, lowered to the actual pinned HIA compiler, evaluated through a real 64-argument ABI or borrowed buffers, and compared exactly with failure handling and full costs retained. It also demonstrates reuse of one numeric kernel across parent and child.

It does not train an encoder, implement backpropagation replacement, establish multi-teacher distillation, infer a useful circuit, demonstrate long-term retention or grant a deployed model any authority. HIA is serving as an explicit numeric representation and execution boundary here. Routing usefulness and new-task acquisition remain separate experiments. Production authority remains **DENY_ALL**; runtime adoption, whole-model equivalence and statistical speedup flags remain false.
