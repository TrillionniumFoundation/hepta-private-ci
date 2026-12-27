# Actual combined-head default-library regression

The exact merged commit `fd2ebca193ca6d7ae431ce64ae2882b0e013789a` passed the
actual default Agentd library run: **288 tests passed, zero failed, one ignored
service test skipped**. This is separate from the earlier 279-test result on
42a plus the uncommitted patch. No frozen native-service qualification was rerun.

| Recorded identity | Value |
| --- | --- |
| Job | `ai395:1a2b7440a7b-d253-3d4e1` |
| Exit | `0`, no timeout, durable complete output, no automatic retry |
| Exact source commit | `fd2ebca193ca6d7ae431ce64ae2882b0e013789a` |
| `codex-rs` tree | `f85d6821230e21b472caf6b7526f41850c2b320b` |
| Rust toolchain | `1.96.0` |
| Whole driver elapsed | `200531398613` monotonic ns |
| Nextest test interval | `114.898` seconds, as recorded in stderr |
| Raw archive bytes | `60306` |
| Raw archive SHA256 | `85e18fa931c27730f92cfe389579a74fead18ec12f93023c669df1fc905b7eac` |
| Final result SHA256 | `2e3d7559db15e74922b063d0c7784e84c4d3805abd987bd73a6a8012a2afe94b` |

The actual command was:

```sh
just test -p codex-hepta-agentd --lib --test-threads 2 --retries 0
```

The driver first verified the exact original ten files and dirty-path scope,
fetched the immutable merged commit, checked each target source byte against
the final manifest, and changed only this task's exclusively owned checkout.
It required the expected HEAD, a clean working tree before and after the run,
and unchanged final source pins. It retained all stdout/stderr and the JUnit
file. Its final report binds the actual `codex-rs` tree and Cargo.lock digest.
[RESULT.json](RESULT.json) and [TESTS.xml](TESTS.xml) are readable copies of the
originals in the raw archive.

This confirms the integrated source compiles and passes this default library
suite. It does not replace the other crates' separately recorded tests, run
Bazel or all CI, supply live profile/signing/evaluation owners, or turn the
research service qualification into production adoption evidence.

## Binary retention correction

The original actual-service test recorded a 978,032,592-byte Rust test ELF with
SHA256 `8a42bd3aa45298a55b82ac7a7559a926429203537e09bc636cb3ce3974ecc136`.
The Rust test's own executable identity and the independent file-hash receipt
remain in the previous evidence package. Those old full ELF bytes were not
separately archived before the Cargo target was reused.

After the merged build, a read-only inventory found the same cache path holding
a 991,787,768-byte ELF with SHA256
`2085549042dd8a32f1cf86507e038e80122152f5c6838677f43572ed253d77bc`.
A subsequent attempt to make an independent full copy failed opening that
source path with `FileNotFoundError`, before copying any bytes. The cause of
its disappearance is not established. The initial archive job
`1a2b74ae4c9-d253-3d585` therefore exited 1. Its exact failure and terminal
receipt are preserved under `transport_receipts/`.

There is no claim that either full Rust test ELF remains independently stored.
[BINARY_INVENTORY_POST_MERGE.json](BINARY_INVENTORY_POST_MERGE.json) records the
actual later inventory; [BINARY_RETENTION_COMBINED_V1.json](BINARY_RETENTION_COMBINED_V1.json)
records the failed copy and limitation. These Rust debug ELF files are distinct
from the frozen qualified HIA numerical image `89f1f72a...`, which this regression
did not change or invoke as a service. Source identity and execution receipts
do not by themselves establish reproducible builds or preserve missing binaries.

The second archive job `1a2b74d3bb0-d253-3d5c8` succeeded after explicitly excluding
full ELF bytes and retaining the failure record. `COMBINED_EVIDENCE_V1.tar.gz`
contains 46 ordinary members: 45 source/log/receipt files plus its manifest.
All 45 hashes and the 288-case zero-failure JUnit were actually checked after
transfer. The archive does not contain a full test ELF.

Remote source and original logs remain under
`ai395:/home/qq/hepta-native-generator-3aaa-20261227/`. The archive and manifests
can be reviewed without triggering another build or any native-service request.
