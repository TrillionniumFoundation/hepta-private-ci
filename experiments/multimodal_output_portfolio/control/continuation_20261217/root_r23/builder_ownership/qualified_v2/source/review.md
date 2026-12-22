# BUILD-PROCESS-OWNERSHIP-01: minimal CPU-delta revision v2

## Actual failure retained

The v1 native job 1a29cfacbc3-d253-90df exited 1. Its original RESULT, MANIFEST, after-worker report, complete observation record and rejected physical receipt are pinned in the source delivery a86e5862741862956a65470dceea4d2587f21d69. The actual old2 positive methods passed; the two old negative methods produced their specified lifecycle AssertionErrors; all four after methods passed without skips. The parent carrier subsequently rejected the no-spawn receipt at its finite/nonnegative accounting gate because cpu_seconds was exactly -2**-60. This is not a lifecycle-method failure and does not qualify the original product. The formatter was not reached. Historical objects are retained unchanged.

## Product and regression

Only the compile_once receipt expression changes: (after.user-before.user) + (after.system-before.system). The old left-associative sum can lose low bits even when both counters are unchanged. Separate deltas produce exact zero for identical finite counters and are nonnegative for individually nondecreasing finite counters. No clamping, tolerance, changed units, or expansion of measured CPU scope is introduced.

The existing pre-spawn rejection method gains eight lines. Both resource.getrusage calls return the same exact user=1.0 and system=3*2**-54 counters. The test checks the exact two RUSAGE_CHILDREN call arguments and requires the real compile_once receipt field to equal 0.0. The old sum-first expression returns +2**-54 for this case. This positive witness deliberately leaves the old original control receipt inside the unchanged nonnegative carrier gate, so its existing missing-SIGCHLD-guard assertion remains the intended first negative witness. It also catches a repair that only clamps negative values. The exact-zero counter fixture is a mock, not a measurement of native CPU use. A separate pure-JS check reproduces the negative cancellation class as well; it is not Python execution.

Product delta is 1 added / 1 removed line; test delta is 8 added / 0 removed. The original preimage and new-test absence remain bound to fixed 22e9 and its complete four-tree chain. All ownership guards, WNOWAIT order, destructive signals before reap, real exit0/23 preservation, cleanup behavior, builder main and packaging behavior are unchanged.

## Native carrier

The worker differs from v1 only in its single ROOT literal, changed to the same fresh native-v2 directory. Independent peer review caught the stale v1 worker ROOT in the first, undispatched v2 draft; that rejected draft remains archived. The final checker independently extracts the ROOT literals from both worker and carrier and compares each to INPUT.root, and explicitly detects the rejected draft mismatch. Carrier delta is only 2 added / 2 removed lines: a fresh native-v2 directory and an additional exact-zero requirement for the after pre-spawn rejection receipt. Every previous finite/nonnegative gate remains. Input/request inverse checks recover the original v1 objects after only the specified root, source delivery, payload identities, source views, scope clarification, carrier/input hash, one-line worker ROOT/content/hash and idempotency-key changes.

The same old2 positive / old2 specified negative / after4 plan remains: six actual compile_once entries, four stop_compiler entries, four tiny real Python children, two fully mocked stop calls and sixteen physical fixture/log/receipt files. No Rust, builder main, model, package install or new test method is introduced. Limits remain 1 CPU, 512 MiB, nice15, work80/publication95/H100 seconds, with the original child and file limits. Default SIGCHLD plus an exclusive waiter for the entire lifecycle remains a premise; no arbitrary external reaper, real PID reuse, post-spawn timeout or interrupt experiment is claimed.

All selected tests precede the actual original just fmt. Full sources and every physical receipt/log are retained; source identity must remain unchanged through tests and formatting. No tests run after formatting. The repository default formatter excludes these tools/hcsn Python paths; successful execution therefore establishes the actual selector/no-change result, not an all-Python formatter claim.

## Verification and release boundary

434 pure-JS checks passed: exact reproduction of the original 342 source/tree/carrier checks plus 92 delta, arithmetic, input/request inverse and actual failure-binding checks. No v2 Python compilation, test execution, native dispatch, formatting or publication has occurred in this child. The frozen new REQUEST is for the ROOT-only dispatch after independent peer review. A fresh current-main preimage and new-test-absence check remains required before canonical publication. This revision supersedes v1 for qualification and preserves every historical failure and protocol seal.
