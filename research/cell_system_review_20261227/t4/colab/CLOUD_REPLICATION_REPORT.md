# Frozen T4 v2: owned Colab replication, 2026-12-27

The exact frozen `cloud_entry_t4.py` from `cell-system-20261226-3aaa` commit `42a5717d4c79f04160998724c8efb3b3eb366475` completed once on a newly allocated, task-owned Colab CPU runtime through the existing HeptaRuntime compute router. The router collected and verified the artifact, then released the owned kernel/runtime. This closes the pending cloud execution receipt for that bounded development experiment.

## Source and resource identity

- Entry: 37,997 bytes; SHA256 `800c5ef0f446a52ea8507bcef0d906df9c93dd4faa4d0a042109ed95e977ef6a`.
- Source lock: `fb8cea776573099c62637b3a7350159ab8ebb8fbce4a7ad756a91045d140575d`; all 14 locked files matched before execution.
- Frozen payload: `1b28c863c71b0ece90893383bac0f19ac9f1445c0217d030f103b95303b91935`.
- HIA native image: `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.
- Resource: Colab CPU, STANDARD/DEFAULT; outer timeout 300 seconds; child wall 240 seconds, CPU 220 seconds; child address-space cap 1 GiB; artifact/file cap 32 MiB.
- Scientific request: `cell222d-t4v2-sunfo-20261227`. Runtime allocation, kernel submission, run submission and release each occurred once. Final router state `COLLECTED`, provider state `succeeded`, cloud execution stopped, release phase `released`, missing artifacts zero.

The first planning request, `cell222d-t4v2-20261227`, was rejected with `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY` before execute. A later read-only evaluation found a different explicitly selected account ready with zero active runtimes. A new request was planned and executed after the original rejection was terminal and fully observed. No existing unrelated runtime was adopted, and no ambiguous execute was resubmitted.

## Observed result

The child exited zero without timeout. It completed 96 fits, 9,216 native scalar updates and 18,432 durable native-call intent/return events, with zero reference mismatches and no unresolved intent. Child CPU usage was 29.098429 seconds; child wall time was 96.922677 seconds. Colab used Python 3.13.18 on x86-64 Linux. These timings include the particular validation and journal overhead of this research harness; they are not a production throughput benchmark.

| Comparator | Recursive wins | Recursive losses | Mean recursive minus comparator assessment NDU |
|---|---:|---:|---:|
| Fixed discount | 13 | 11 | 0.0006287307112843424 |
| Shared broadcast | 24 | 0 | 0.009768015984096075 |
| Unit credit | 0 | 24 | -0.05144779044241621 |

The negative result against unit credit is retained. This experiment does not establish that recursive weighting improves learning. Equal iteration counts also do not isolate effects of credit direction from update magnitude; a separately frozen normalization follow-up is appropriate before claiming an advantage.

## Independent local comparison

`compare_t4_outputs.py` returned `passed: true` with all 13 checks. The cloud archive manifest was independently verified, and all frozen source-lock and protocol bytes matched. Training worlds, assessment worlds, exact checks and training curves matched the independent local replay byte for byte. All 96 fit outputs and scientific summary values matched exactly, with no floating-point tolerance. The native trace digest also matched: `ad7fc3c9fcc64b7dcaa04a53338681c0355c5f62e09b211edf1ba687201511f0`.

Comparison excludes only timing fields and the native journal's independently checked byte identity, which differs because journal events contain monotonic-clock timestamps. Both full 18,432-event journals were verified for contiguous intent/return sequences, completion, exact expected/actual values, monotonic timestamps and reconstructed trace identity before those fields were excluded. Negative outcomes were not filtered.

The collected archive is 1,069,870 bytes, SHA256 `0157fd8e4449fcccf954c4af6d24c5108a93f9bdb93f849237671b0ff8452290`. Its 17 transferred chunks, full digest and stdout/stderr digests were independently verified locally.

## Evidence scope

This is a finite known two-state nonlinear NDU development model with four fixed credit rules. Forward and gradient computations remain Python binary64; the existing HIA image performs the Q32 scalar parameter update. It is neither native full-network differentiation nor a newly registered production NDU. It provides no independent data custody, no new production Agentd acknowledgement, no adoption/next-use/rollback trace, no full-lifecycle net-benefit result and no RSI qualification. It is an execution replication of a previously frozen experiment, not a new independent task family.

## Reviewable files

- `OWNED_COLAB_RECEIPT.json`: public projection of the terminal lifecycle, source identity, caps, artifact hashes and release confirmation; operational account/session identifiers and private host paths are omitted explicitly.
- `SOURCE_VERIFICATION.json`: all source-lock entries checked against the frozen branch.
- `TRANSFER_VERIFICATION.json`: all 17 chunk hashes and complete artifact identity.
- `LOCAL_CLOUD_COMPARISON.json`: complete cloud scientific result and exact comparison checks.
- `compare_t4_outputs.py`: reproducible comparison verifier.
- `hepta_t4_artifacts.tar.gz`: original collected archive, unchanged.
- `stdout.log`, `stderr.log`: complete task output, 850 bytes and 0 bytes.

Original full router receipts are retained separately in `*.private.json`. The comparator's `COMPARATOR_LOCAL_CHECK.json` is only its local self-check and must not be counted as cloud evidence.
