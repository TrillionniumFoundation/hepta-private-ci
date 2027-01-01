# Checkpoint external-count classification repair

## Scope and provenance

- Repository: TrillionniumFoundation/Trillionnium-Chain.
- Exact baseline: 8ec1f0edb1258f0a66386e58aba0ddc1a3df585c (#1120).
- Worktree: /home/qian-qi/work/chain-checkpoint-fix-ed6d.
- Branch: fix/chain-checkpoint-overflow-ed6d.
- Source changes remain uncommitted and unpushed; root coordinates publication.
- Baseline CI observation: https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52820679028/job/163521675123

## Root cause

Existing pure length arithmetic was already checked. However, the external-count path reached CheckpointProfile::length through open_profile after opening the storage and lock. Its overflow returns InvalidLog("checkpoint journal length overflow"). The public cold-recovery contract and retained regression require InvalidConfig("external journal checkpoint length overflow") for an impossible externally supplied count. The later bounded-reader sentinel check already used that external-input category, but was not reached for multiplication overflow.

This is a functional error-classification and validation-order repair. It does not change a cryptographic primitive, serialized schema, stored bytes, adoption capacity, replay policy, or release qualification.

## Minimal change

At the public reopen_with_external_checkpoint entry, validate record_count * LOG_RECORD_BYTES_V2 + 1 with checked arithmetic. The extra byte is the existing pinned replay sentinel. Reject overflow before converting/accessing the supplied path or opening a lock. Internal CheckpointProfile::length and adoption paths are unchanged.

Extend the existing regression to call the same impossible checkpoint against an absent parent directory. It must return the same external overflow error and create no parent path. Retain the existing assertions that actual log and anchor bytes remain unchanged.

Changed files:

- trillionnium/crates/trnm-checkpoint-store/src/lib.rs: 9 inserted lines.
- trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs: 13 inserted lines.

## Actual ROG validation

Toolchain: cargo 1.95.0 (f2d3ce0bd 2026-03-21); rustc 1.95.0 (59807616e 2026-04-14). Pinned toolchain and --locked dependency resolution were used. Build target directory was independent of the concurrent V2 worktree.

| Check | Result |
| --- | --- |
| Exact baseline cold_recovery | FAIL: 14 passed, 1 failed, exit 101 |
| Patched cold_recovery | PASS: 15 passed |
| Patched whole trnm-checkpoint-store crate | PASS: 88 tests total (46 library, 16 main, 15 cold recovery, 6 cross process, 5 socket ownership) |
| cargo fmt --check -p trnm-checkpoint-store | PASS |
| cargo clippy --locked -p trnm-checkpoint-store --all-targets -- -D warnings | PASS |
| cargo metadata --locked --format-version 1 --no-deps | PASS; captured package/workspace manifest graph |
| git diff --check | PASS |
| project-preflight.sh --dev | PASS before setup, edits and validation |

The targeted cold suite is included in the 88 crate tests; its additional run must not be counted as additional unique tests.

## Independent review

Agent /root/chain_audit independently read the patch and approved the scope: pure checked multiplication and sentinel addition precede path/lock access; valid-input behavior and internal/adoption classification remain; the absent-parent assertion demonstrates input validation priority. No blocking issue was reported.

## Receipts

All files below are in /home/qian-qi/work/chain-checkpoint-fix-ed6d-evidence:

- setup.json
- baseline-cold-recovery.log and baseline-cold-recovery.json
- checkpoint-overflow.patch
- edit-preflight.log
- postfix-validation.json
- postfix-source-sha256.json
- postfix-cold-recovery.log
- postfix-crate-tests.log
- postfix-fmt.log
- postfix-clippy.log
- postfix-cargo-metadata.log
- postfix-diff-check.log
- cargo-version.log and rustc-version.log

This closes the reproduced local defect. It does not by itself close broader source-publication gates or certify whole-workspace CI. Those must run against the root's final integration commit.
