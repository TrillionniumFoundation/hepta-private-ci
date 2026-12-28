# Retained policy-version qualification: run 01

All **10 tests passed** from frozen source
`064c54a001678969fda208e0a69c0e9cb8903016`, with no failures, errors or skips.
The test suite took 5.440 seconds. The enclosing runner recorded 5.509997467
seconds of wall time, 3.3891084 seconds of parent CPU time and 1.03 seconds of
child CPU time, using Python 3.12.16 and NumPy 2.3.5.

The runner required every package and direct dependency file to equal its
committed bytes, checked those bytes again after execution, and verified all
51 original source files at `b98332e42a15986c576b7adbdaf6bd53a10c4d65` before and
after the suite. Exact inputs and scope flags are in
[SUMMARY.json](evidence/run_01/SUMMARY.json), with the complete execution log in
[TESTS.log](evidence/run_01/TESTS.log).

## Actual transition exercised

The original semantic producer trained two candidates from eight reconstructed
committed observations, using 64 SGD steps and learning rates 0.2 and 0.3.
Their negative log likelihoods on the already inspected six-cue panel were
0.1640689840064376 and 0.12556376075715123 respectively. These values qualify a
mechanical configuration-migration example. They are not a new holdout,
algorithm-level advantage or generalization result.

The new candidate first failed the original owner's frozen update-rule check.
A separately evaluated policy migration then installed an immutable successor
plan while preserving the actual current model identities. The candidate still
needed a second, full-cohort model qualification before adoption. That adoption
consumed the eight original MEM observations. An actual original
`SemanticComponent` subsequently served the adopted candidate under its accepted
cohort snapshot. The exact policy, model and consumer receipts are retained in
`cases/test_actual_rule_change_needs_separate_policy_and_model_decisions/case/ADMITTED.json`
inside the archive.

| Check | Retained observation |
| --- | --- |
| Frozen controls | A denied exact policy request leaves all tables unchanged. Changes to objective, evaluation profile, budget, observation threshold or installed evaluator envelope are refused. |
| Separate authority | A policy decision alone does not adopt parameters. The original model lineage, allowed parameter delta, evaluation profile and observation gates still apply. |
| Stale work | An owner opened before migration cannot reserve new work afterward. An old cohort cannot start a new consumer under the successor policy. Reopening observes the accepted policy snapshot. |
| Auxiliary rollback | An auxiliary callback failure restores plan, group definitions, policy history and auxiliary rows. A callback that changes original resource rows is detected by the protected-row hash and rolled back. |
| Pending operations | An unresolved original intent blocks migration. A known pending consumer must be explicitly aborted before policy cutover; its completed original operation remains retained. |
| History and rollback | Reinstalling an earlier plan creates policy epoch 2 rather than returning to epoch 0. Previously adopted model parameters remain unchanged, and the eight consumed observations remain consumed. |
| Fixed capacity | Exhausting the installed migration allowance refuses a further transition without changing the owner. |
| HIA continuity | A real nonzero native eligibility trace is explicitly reset inside policy cutover; its cursor stays monotone. Exact replay does not repeat the hook, and a changed hook contract under the same operation ID is refused. |
| Process interruption | Own-process exits after staged group changes and before commit preserve the predecessor. Exit after commit permits exact ACK readback and replay without a second evaluator call. |

The three actual worker exits returned codes 81, 82 and 83. The HIA case executed
one native state call to establish the nonzero predecessor trace. It reuses the
already qualified Linux x86-64 artifact; this suite does not rebuild the compiler
or qualify a native policy owner.

## Evidence preservation

[raw_cases.tar.gz](evidence/run_01/raw_cases.tar.gz) contains all **212 case files**,
totaling **3,787,167 uncompressed bytes**. Its compressed size is 444,104 bytes and
its SHA-256 is
`3b1aec259a4f61dd47b179bbf0fa0cb8425fe354510b5a4ecfb266dc94a0516b`.

The 10 tests create 12 fixture instances because the process-interruption test
uses three different transaction boundaries. All **24 SQLite databases** passed
`PRAGMA integrity_check` through read-only immutable connections, without changing
their bytes. Every original policy version remains present and equals its
original fixture plan. Each active plan equals the latest retained version.
No WAL or shared-memory sidecar was present in the completed output.

[MANIFEST.json](evidence/run_01/MANIFEST.json) is copied byte-for-byte from the
qualification output. Every recorded file was hash-checked before and after
packaging; every archive member was also checked against that manifest.
[VERIFICATION.json](evidence/run_01/VERIFICATION.json) records the independent
readback checks, process outcomes and native-call count.
[PACKAGE_MANIFEST.json](evidence/run_01/PACKAGE_MANIFEST.json) binds the package
files and archive. Canonical archive metadata changes no file payload bytes.

The 24 original producer executions across the repeated fixtures are mechanics
coverage, not 24 independent learning experiments. Refusal cases deliberately
retain pending work where required by the original owner contract. That is
preserved evidence, not an invitation to silently rerun those operations.

## Scope of the result

This result closes the finite implementation question of how an explicitly
evaluated learning-rule version can coexist with immutable policy history,
original model admission, coherent cohort snapshots and auxiliary state.
The tested change is an SGD configuration change. The generic contract can bind
another admitted learner implementation, but this suite itself does not test a
new learning algorithm or produce a new scientific efficacy confirmation.

The implementation remains a trusted Python owner extension. The evaluator,
components and callbacks remain trusted; contract digests are consistency
commitments rather than independent credentials. All writers must use the
extension. Direct SQL or an old base-owner connection remains outside that
contract. A callback must not commit, roll back or perform external effects.

Host-side search and evaluator computation are not charged by the original Cell
step limits. Durable trial reservations, a complete search-cost ledger,
independent evaluator control, learner artifact admission and native policy
enforcement remain separate requirements. Representation, architecture,
objective and evaluator-profile changes require different contracts and are not
authorized by this rule-only API. No production activation or RSI claim follows
from these ten passing tests.
