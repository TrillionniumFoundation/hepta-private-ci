# Hepta 52 named packages and explicit target probes

## What changed

The objective target-host measurement driver called `cargo test` directly and
looked up its Rust toolchain from the repository root. That bypassed the
repository's required `just test` path and could record Rust 1.95 while the
actual Rust package ran under the pinned 1.96 toolchain.

The only executable source change is
`scripts/hepta-objective-target-measure.py`: use the existing `just` / nextest
entry point with the release Cargo profile and ignored-only selection, and
query both toolchain versions from `codex-rs`. Sample counts, fixture code,
locked resolution, the original nextest profile, and all assertions remain.
The measurement JSON schema and its non-authorizing interpretation remain.

## Source and counting boundaries

| Evidence                                | Exact source                               | Result                                                                    |
| --------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------------- |
| Four original CI shards                 | `8c107f7b1b934688bacd0c8d3a2db5d114b06327` | 18,825 passed, 48 skipped, one configured retry became a flaky pass       |
| Missing 15 packages                     | `5cc8d01c1dd5f5db0b0672222de42b30f725a972` | 656 passed, five original ignored measurements                            |
| Three explicit debug probes             | `5cc8d01c1dd5f5db0b0672222de42b30f725a972` | 3 passed, two slow; 111 ordinary tests excluded by ignored-only selection |
| Objective driver and two release probes | `72e7ede2881d4e9f69e981bd0ee661915acd0d0b` | driver self-test and both original target probes passed                   |

The CI head and merged main commit have the identical Git tree
`f7777da75c03f8c5f615ff040ffcd78d82c7ae7c`. The CI selected 143 packages,
including 37 of the 52 named Hepta packages. The 15 supplementary packages
have no overlap with those 37. All 52 names are selected across the two runs.
This is not an assertion that the entire workspace, all features, all
platforms, every entry point, or every source line was validated.

The directory inventory was taken at `ca038cae022d5371b6ee0a44c333d221d03c002c`:
49 direct Hepta package directories and three Hepta extensions under `ext/`.
Its 11,270 blobs are a fixed inventory count, not a new whole-tree inventory
of every subsequent commit. The actual supplemental test inputs comprise
10,634 root/build/configuration, `codex-rs`, `scripts`, and `docs` files;
their Git blob identities and SHA-256 hashes were checked.

The objective driver has a different whole Git tree. Its entire `codex-rs`
tree equals the merged-main Rust subtree `3f1b02098e1fe649fef4eadd0b15307e7b67998b`.
Its 10,207 recorded code/build inputs remained unchanged during measurement
and after the final formatter. The two objective results belong to the new
driver commit; they are not represented as a second execution of the old driver.

## Supplemental package results

| Package                           | Passed |
| --------------------------------- | -----: |
| `codex-hepta-cognitive-read`      |     33 |
| `codex-hepta-cognitive-types`     |     29 |
| `codex-hepta-compact-engine`      |      9 |
| `codex-hepta-compiled-use`        |      6 |
| `codex-hepta-infer-core`          |     58 |
| `codex-hepta-inferd`              |      5 |
| `codex-hepta-intuition`           |     35 |
| `codex-hepta-memory-federation`   |     26 |
| `codex-hepta-memory-retrieval`    |     53 |
| `codex-hepta-neuron`              |    147 |
| `codex-hepta-objective`           |     61 |
| `codex-hepta-operator-acceptance` |     43 |
| `codex-hepta-plasticity`          |     68 |
| `codex-hepta-types`               |     53 |
| `codex-hepta-wire`                |     30 |

The original `just test --locked --test-threads 4` invocation selected only
these 15 packages. Rust/Cargo were 1.96.0, build jobs were two, and nextest
used the unchanged local profile. The command took 82.248043 seconds including
compilation; nextest reported 12.266 seconds. No retries or new test exclusions
were introduced. The five ignored cases were then handled separately below.

## Explicit target-host measurements

Three existing debug-profile probes ran serially through `just test` with
`--run-ignored only --no-capture`. They took 93.674 seconds of nextest time
and 139.536320 seconds for the full command. The original 60-second per-test
watchdog and configured retry policy were retained; all passed on their first
attempt. The 111 excluded ordinary cases are deliberate filter exclusions
already covered by the default run, not 111 additional unresolved ignored tests.

| Probe                          | Observed result                                                                                                      |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------- |
| Single-writer durable history  | 32 / 256 / 1,024 requests retained across reopen; real append, update, exact retry, and recovery checks passed       |
| 512-candidate memory retrieval | 100 iterations; P95 125,606 microseconds; 512 expanded nodes, 2,044 traversed synapses, four settling steps          |
| Full memory structural ceiling | 4,096 nodes / 32,768 synapses; 50 iterations; P95 1,018,645 microseconds; 131,072 traversals and four settling steps |

These are debug-build observations on an active shared desktop. Concurrent
I/O pressure was observed. They do not establish isolated production latency,
a cross-host circuit, a concurrent-writer capability, or a training speedup.

The corrected objective driver ran on the named
`desktop-linux-x86_64-84ee-20261202` profile with the existing release fixtures:
1,000 ordinary admission/compile samples and 64 conflict-extraction samples.
The conflict fixture retained 256 atoms and exactly 257 oracle calls per sample.
Ordinary P95 was 225,528 nanoseconds; conflict P95 was 178,312 nanoseconds.
The full driver command took 52.936518 seconds, including first compilation.
Both actual toolchain fields report 1.96.0. These tiny fixed fixtures are not
general workload or model-learning performance evidence.

The original objective driver captures per-fixture subprocess output internally
and emits its validated measurement JSON. Its complete emitted command log,
the JSON, source, sample counts, and successful process result are retained;
the unprinted inner stdout was not separately recorded.

## Failures and provenance corrections retained

- An initial supplemental command redundantly supplied `--no-fail-fast`, which
  the repository wrapper already adds. It exited 2 before any test ran. The
  exact failed log and environment remain; only that redundant argument was removed.
- The first attempt to materialize every repository asset was interrupted
  before testing, after one unrelated qualification document had become an
  empty checkout artifact. Its timestamp predates the native run. That file
  is outside the 10,634 verified inputs. The original diff was archived and
  the file was restored to its exact HEAD bytes; no test result is relabeled.
- The initial post-probe checker followed `vendor/bubblewrap/LICENSE`, while
  the source manifest hashes Git symlink text. Its false changed-path report
  remains unchanged. A mode-aware recheck confirms the exact link text
  `COPYING` and all 10,634 inputs unchanged; the working tree is clean.
- The first final formatter invocation lacked `uv` on PATH and exited 1.
  The original log remains. The existing official uv 0.11.19 installation was
  then put on this command's PATH; the unchanged formatter and frozen scripts
  lock were used. Final formatting and diff checking passed, with no changed
  measured input hashes. No tests ran after the final formatting step.
- The earlier bounded source-preparation pause and its timestamps remain in
  the evidence. No Rust test process was killed to obtain these results.

## Evidence and practical limits

See [summary.json](summary.json),
[package selection and scope](main-tests/scope-and-ci-package-selection.json.gz),
[supplemental results](main-tests/native-summary.json),
[explicit probe source recheck](main-tests/target-probes-source-recheck.json),
[objective measurements](objective-driver/objective-target-host.json),
[objective finalization](objective-driver/finalization.json), and
[archived-file-map.json.gz](archived-file-map.json.gz).

The four complete CI logs were downloaded through GitHub, copied without
changing their UTF-8 bytes, and compressed losslessly. Their original byte
lengths and SHA-256 values are in
[ci-tool-log-manifest.json](main-tests/ci-tool-log-manifest.json).
All raw local command logs, source manifests, ignored-test selection, timing
records, setup failures, and checksum corrections are retained. Gzip files
can be decompressed with standard gzip tools. `SHA256SUMS` verifies every
stored artifact except itself; the archived-file map additionally binds
compressed outputs to their original bytes.

The default CI run still has 48 skipped tests and one flaky pass. Five ignored
supplementary measurement cases now have explicit observations, but this does
not turn the original run into a zero-skip run. There is no production release,
reward authorization, independent-user learning claim, or full semantic audit
claim in this qualification.

The package-selection dataset and archive map use lossless gzip to keep the
source review compact. The package-selection bytes are unchanged. The map
only updates that stored path and compression checksum; all original byte
checksums remain unchanged. The previous layout is preserved at commit
`7db9a131e7880bfb00534492e346de7d704f118a`. No executable source changed and
no test or benchmark was rerun for this packaging step.

## Evidence packaging and Windows prerequisite

The original CI blob-size gate rejected the 837,361-byte compressed source
manifest. Its two ordered parts are independent gzip files, each below the
unchanged 512,000-byte repository limit. Decompress each outer part and
concatenate in filename order to recover the exact original gzip stream;
decompress that stream to recover the unchanged 2,704,753-byte JSON manifest.
The archive map preserves both original hashes and records both part layers.

This branch incorporates #7964 by a normal merge and is reviewed on that
prerequisite. Its two Windows fixture changes have their own retained native
and Windows CI evidence. The objective script and the historical measurements
above are unchanged; the combined branch requires its own CI results.
