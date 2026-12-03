# Native Replay: original Ubuntu qualification at a44195e

The original complete seven-package qualification succeeded at source
a44195e1607861c9b406a06915d5387dca975fdc, tree
f4577f34844f37c6f9ccb7d765baa4efc3c118b8. Its frozen product ancestor remains
9a80492efa038559d6817d8f428cb0039046f550.

Run 46611617062, Ubuntu job 142518018961, completed 1202 tests with no failures
and 13 original skips. Independent readback checked the 458395-byte original
artifact 15469981033 (SHA-256
b7011bf22405ec34289df727c51f3e21687a06635359f273d8dc6e982a8c0c5b),
all 40 ZIP members and 38 manifest files, all 502 selected Git source files,
all 16 source pins, the actual Cargo/nextest metadata binding, and every unique
JUnit case. The source-pin product header now agrees with the actual product;
the Cargo configuration is the original Git blob 8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44.

## Actual native cases and binary identities

The two capture cases passed in 0.018 seconds each; the two Replay controls
passed in 0.189 and 0.217 seconds. The actual Agentd/native CLI/controlled HTTP-SSE
physical case passed in 2.682 seconds. Every required case appeared exactly once.

The initial issuer receipt is 5d690fd11b800d1d4eaca8b905b49c00590e9be088156a7f26ea095185939f96.
After compiling the same seven-package test targets, its frozen identity is
54b6b8ff16350c041ff59c821a6270ab11cc49b0c2ead93cee4c774ffa32f4f1.
The original native tests, scoped fix, and final format all preserved that
frozen identity. The complete 510480-byte issuer ELF is retained inside the ZIP
and independently checked against the freeze.

The CLI receipt stayed at
ab8c9eb45f614710ae46b79c1d8b506aa8d73fd8bb3a7beb5bb05881ab426742.
Its 560146344-byte executable is represented by phase hash receipts; this
checkpoint does not claim custody of the complete CLI bytes.

The source diff remained empty, the private canonical temporary root was
cleaned, and no tests ran after fix and final format.

## Engineering execution cost

| Phase                            | Wall seconds | Waited child CPU seconds |
| -------------------------------- | -----------: | -----------------------: |
| Fixture binaries                 |   500.452239 |               948.963959 |
| Same-scope target preparation    |   352.962635 |               728.223388 |
| Original seven-package just test |   118.823628 |               197.445853 |
| Original scoped fix              |   233.428658 |               408.434746 |

The complete wrapper measured 1211.582041 wall seconds. All recorded waited
child CPU totals sum to 2284.439604 seconds. Checkout and tool installation
are excluded; parent-side hashing is not included in child CPU. Moving target
compilation ahead of native tests changes phase accounting and establishes
binary custody. These values are not evidence of training or model speedup.

## Platform and product limits

The original first-attempt workflow concluded failure. Mac job 142518019334 was
cancelled with runner_id 0 and no steps. Its cause was unknown at first byte
readback. Subsequent official GitHub annotations report hosted runner acquisition
failure and a macOS ARM64 capacity warning. One authorized infrastructure retry
of that unexecuted Mac job was requested later at the same source, with the
native test retry budget still zero. Any result of that attempt is outside this
first-attempt checkpoint, which proves the original Ubuntu qualification only.

The controlled fixture exercises live capture, explicit owner Memory storage,
and current Replay revalidation. It does not establish external-user consent,
third-party teacher correctness, a semantic encoder adapter, online Cell
training, cold capability restoration, adoption, or reward. The qualification
retains DENY_ALL authority for those broader claims.

The earlier three compile errors, the subsequent two-platform binary-identity
qualification failures, and the separate ROG read UNKNOWN remain historical
evidence. This successful epoch does not rewrite them.

## Independent readback

readback.py is a separate reader of the fixed ZIP and immutable Git objects.
It parses source literals and JUnit without executing archived source or ELF.
Its actual local invocation exited 0; it also passed Python AST parsing.
INDEPENDENT_READBACK.json.gz records the complete result and exact reader
identity. FULL_JOB.log.gz preserves all 160079 bytes of the decoded original
GitHub job log; its raw Git blob is b6c658810c5203cd248aacf4ad54ae461e4e0c81.

Decompress JOBS.json.gz beside ARTIFACTS.json and ORIGINAL.zip, then invoke the
reader with the fixed --source, --bytes, --sha256 values above, a repository
containing that commit via --repo, and a new --output path. No native, model, or
original qualifier runs during readback.
