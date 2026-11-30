# Reachable history, event labels and direct hidden projections

At 2026-11-29 21:21:47 America/New_York, the frozen advertisement contained 24,002 rows. All branch, PR and tag tips together had 237,873 distinct contents. All reachable commit ancestors contained 389,013 distinct contents. The refreshed audit covers Git-represented data. Contents inside archives are counted by their outer Git blob unless a separate experiment replay opens the archive. Scientific review targeted the mechanisms and measurements described below.

| Item | Result |
|---|---:|
| Branches / PR heads / PR merges / tags | 8,243 / 7,511 / 5,780 / 2,231 |
| Distinct tip commits / tip trees | 15,104 / 9,710 |
| All reachable historical commits / trees / annotated tags | 89,263 / 419,200 / 236 |
| Tip blob bytes / historical blob bytes | 21,094,653,929 / 29,798,097,533 |
| Nonbinary text object versions matching HCSN markers in all histories | 21,066 |
| Raw history metadata objects rehashed in this audit | 508,699 |
| Reused content-hash rows from earlier history / additionally from updated tips | 387,453 / 1,404 |
| Additional history-only contents independently read and hashed | 156 (3,222,298 bytes) |

An earlier comprehensive ledger covers the 18:52 ET tip snapshot. Current tip verification reused 237,522 of its rows after verifying its full fingerprint, acquired all 351 new immutable blob bytes (14,979,792 bytes), and dropped three no-longer-reachable blob identities. The other 156 content reads concern earlier commit versions reachable from current refs. The 18 newly read history-only text matches are prior revisions to financial obstacle proofs, the transport study, speech reporting, qualification workflow sources, and the shared audit. Fresh runs did not re-download all older raw bytes.

## Reproduction

The previous reference advertisement and baseline content ledger can be recovered using snapshot_evidence.zip, verify_snapshot.py and restore_ledger.py in [the preceding repository audit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/09711724e5a5a3838ec5cc3602973e15c7ea2e53/qualification/hcsn_repo_audit_20261129). The original HCSN_Free_Boundary_Evidence.zip has SHA-256 5a13661e43000d019a83114c233fbe1961241456f9db2fd53c9106b1a7c1172c. This archive includes the older complete-history ledger used by both reconstructions.

Commands below assume this packet is the working directory, a prior reference TSV, a prior tip ledger and the original ZIP. Both incremental reconstructions were executed and matched the fingerprints in counts.json and history_counts.json.

~~~bash
python recover_tip_receipt.py --prior-ref-tsv old-refs.tsv --prior-blob-ledger old-tip-ledger.tsv.gz --receipt . --out replay
python recover_history_receipt.py --prior-history-zip HCSN_Free_Boundary_Evidence.zip --tip-ledger replay/current-blobs-identity.tsv.gz --receipt . --out replay/history-blobs.tsv.gz
~~~

Full Git object reproduction uses an object store containing every frozen reference, or a suitable complete-history filtered clone that can obtain all promised objects. Supply the reconstructed advertisement to both readers. Without baseline inputs these commands read and rehash original file bytes.

~~~bash
python refresh_ledger.py --repo /path/to/repository --advertisement replay/live_advertisement.tsv --out full-tips
python history_ledger.py --repo /path/to/repository --advertisement replay/live_advertisement.tsv --out full-history
~~~

The DVS gesture replay was executed from [GitHub Actions run 46329600657](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46329600657), archive hcsn-dvs-sealed-scores ID 15336844461. replay_dvs.py verifies the artifact checksum, all eighteen arrays of held logits, the subject-balanced summaries and five exact paired tests after Holm adjustment. Its only argument is the downloaded artifact ZIP. Subject-balanced accuracy was 54.58% for the common-wall put, 54.02% for credit loss, 51.99% with the channel off, 41.35% for surrogate-trained LIF, 59.29% for attention, and 36.54% for time-binned ridge. Six subjects contributed 264 held clips. None of the five adjusted p-values was below .05.

The original three-seed native speech protocol and source were fixed in [the preceding research branch](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/09711724e5a5a3838ec5cc3602973e15c7ea2e53/qualification/hcsn_native_direct_20261129). The new CPU reproduction fits the raw teacher, six hidden projection directions and final readout directly from labels and distinctly charges each. See native_verify.json for all 48 endpoints and checks. Physical recurrence gains stay fixed in this run. Each seed uses precisely 48 batches of 24 exposures from the original training set and 2,200 official held utterances. The tests share the same original test cohort. Supervised put and credit-loss readouts reached 92.36% and 92.33%. The same cross-time raw teacher reached 92.27%. Both channels beat their PCA and random controls in all seeds. Against the raw teacher each passes the stricter joint accuracy-and-NLL gate in two of three. The full run consumed 56.080 seconds of wall time on one CPU thread, including loading all controls. DVS and history corroboration are independent replays; the new speech result is a fresh CPU fit.

Pinned main was additionally read independently in full. All 10,974 unique payloads (117,570,112 bytes for 11,112 file paths) were decoded and rehashed against the tip ledger. The HCSN regex matched 12 paths. The four specific entry points each matched only a definition, library export and tests. The research Python package name did not occur. See main_symbol_results.json and main_symbols.py. The Allen study was also rerun from the eight original pinned specimen archives using the prior branch's allen_replay.py; the resulting JSON exactly reproduced its published bytes. No additional donor was introduced.

The complete original CPU speech runner used here is supplied as native-direct-runner.zip (31,623 bytes, SHA-256 fa4dc01ed6adfd9946abba3eb2b989ae0ee46943c92f1584df605e66890c96f5). Its included MANIFEST.json binds every Python source. Use RUN.md inside the archive with the explicit cpu device. The public speech ZIP SHA-256 is 3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d.
