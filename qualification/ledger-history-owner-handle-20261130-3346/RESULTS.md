# Historical Ledger fixture reads through the owning locked handles

## Observed failure

GitHub Actions run 46345992803, Windows shard 2 job 141608403481, at native parent f01e71275f83d212a88b37a416850e1d41435db0 failed four historical receipt tests at historical_append_tests.rs:86 with Windows OS error 33: another process had locked a portion of the file. The actual job reported 75 passed, 4 failed, 1 ignored and 79 filtered. The job log repeats the same failure output later; those repetitions are not additional distinct test cases.

Source: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46345992803/job/141608403481

The test helper opened the durable Ledger and witness paths with fs::read while their live owner still held exclusive file locks. The second file handles are disallowed by Windows mandatory locking. The production historical-receipt queries are not the source of that error.

## Minimal repair

The three existing bytes_for_test helpers remain test-only and are now compiled under cfg(test), rather than additionally requiring the qualification-ack-only-recovery feature. Their implementation is unchanged: the original locked File is read in place, with its previous cursor position restored. There is no cloned handle, lock release, production API, append change or recovery relaxation.

The historical fixture now reads bytes through its actual durable backend and witness owner, then retains the same complete raw-byte, snapshot and witness-frontier comparisons. Exact acknowledged facts, committed-but-unacknowledged facts, absence, poisoned-owner refusal, altered request/evidence rejection, expiry/revocation behavior and reopening behavior retain their original assertions.

Four source files change. This is entirely test-build code. The existing historical test file remains over the soft 500-line guide; this narrow correction does not restructure or weaken that fixture.

## Exact source and execution boundary

The isolated local checkout copied native checkpoint 4b08b7d707bb3f5268e6343665b6c7ffbd384d3a, whose relevant code equals canonical f01e. It used its own Git metadata and build target. Only this agent's registry cache was reused; the original native workspace and target were not modified.

Publication is stacked on the current native owner-cache follow-up c3b6289468df220f76e9f46b3b66959f4eacbc09, tree 519e7c05661cf733871db3c04325fcd15812ce39. Each of the four complete preimages was independently read from that exact GitHub commit and equals the tested f01e preimage. The unrelated native model ownership repair is inherited in the published parent; the Ledger-only Linux test is not presented as a combined native-model test.

## Actual local validation

Command:

    just test -p codex-hepta-learning-ledger --lib --locked --offline

Actual nextest output:

    Starting 129 tests across 1 binary (1 test skipped)
     Summary [  11.542s] 129 tests run: 129 passed, 1 skipped

The command exited 0 and all four scoped source files remained byte-identical. Scoped just fix exited 0 without any scoped or collateral change. Canonical just fmt exited 0 on the exact four-source/configuration projection and changed no bytes. Tests were not rerun after fix/fmt.

The successful gate ran on Linux. The actual Windows CI must execute this candidate before the original Windows blocker can be declared closed. Linux success is not Windows verification.

## Evidence

The evidence package preserves exact original/tested/final source identities, all local command records, the final patch and lossless gzip/base64 copies of local logs and the original GitHub-decoded job text. The original job export is labeled as decoded UTF-8 text; its exported bytes, not an unavailable original server-side archive, receive the recorded digest.

These are regression fixtures, not real-user training results, external grants, useful-work or FinalUse evidence.
