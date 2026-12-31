# Continuous audit and numerical work: publication V31

This additive research publication follows `16a4db7dd4dd0446413829446440f1e05f7b276f`. It preserves the executed source and result bytes, original failures and all 31 blocker closure conditions. Report revision V25, historical learning experiments V29–V36 and the added numerical diagnostics V26–V30 have separate numbering sequences. Directory names, source commits and digests distinguish them.

## Included work

| Directory under `tools/hcsn/chain_history_budget_20261229_a053/` | Result and scope |
|---|---|
| `retained_r4_diagnosis_v26` | Reconciles the original 1,536 R4 rows and 12 quality comparisons. Parent and last-observation predictions differ on 36 high-hazard rows despite equal observed accuracy. No new trajectories or candidate selection. |
| `conditional_risk_gate_v27` | Conditional-risk proof and 6,138 exact prefixes. A valid interval for the true conditional mean is a prerequisite; wrong parameter coverage has an explicit counterexample. No production admission claim. |
| `q30_support_loss_v29r1` | Two constructed paths expose irreversible zero support in the original integer reference. R1 is a new arithmetic revalidation after loss of the original full V29 output, not a recovery of that missing body or a new statistical sample. |
| `exact_static_decision_v30` | Exact signed-count decision state for K=1, h=0, uniform prior and fixed Q16 observation parameter; 20-byte format and 502,328 arithmetic predicates. No general Markov/mixture, native ABI or Owner binding claim. |
| `history_readout_loader_v1` | Exact typed loader and readonly retained-history consumer. Three actual qualification phases passed; 1,536 old rows have identical F64 score bits and predictions. Ordinary Owner online feature generation and adoption remain separate. |

`research/trillionnium_chain_audit_20261229_a053/main_delta_v28` records the complete c5623ed→ce74 tree delta: 457 changed files, including 449 additions and 8 modifications. Thirteen selected sources were read in full. Production codex-rs and workflow trees were unchanged. `v25_current_audit` contains the master report, CSV and preservation check for the original closure conditions.

## Reproduction and full inputs

The source programs are preserved as actually executed, including their original fixture paths and exclusive result creation. They are not silently edited into new portable wrappers.

- V26 expects `/tmp/a053-posterior-diagnosis-v26/POSTERIOR_VALIDATION_V1.original.zip`, 1,566,730 bytes, SHA256 `72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c`. Its other input is `/tmp/a053-posterior-risk-v25/latest_SUMMARY.json`: the already published sibling `high_hazard_diagnosis_v25/latest_SUMMARY.json`, 20,810 bytes, SHA256 `2a7f10e97a31a97beee13926b4d4173052ff2ed07f392068c43fc4f204f99f02`. Arrange these paths in a separate clean environment, preserving existing results.
- V27 exclusively creates `/tmp/a053-interval-risk-v27/EXACT_INTERVAL_GATE_RESULT_V27.json`. Use a clean directory for a separate reproduction.
- V29R1 uses paths relative to its checker. Copy the checker, source snapshots, plan and old terminal receipt to a fresh directory without existing result files.
- V30 likewise uses relative paths. Copy `exact_static_decision.py`, `qualify_static_decision_v30.py` and `PLAN_V30.json` into a new empty directory before running the qualifier. Do not overwrite the retained result or count a rerun as an independent task sample.
- The readonly consumer has its own frozen protocol and exact source/field/row binding. Its 36,297-byte gzip publication member restores the original 244,767-byte consumption JSON exactly; it is not a new result.

The original MANIFEST and ARCHIVE_MEMBER_PINS files describe complete retained packages. The selected Git subset intentionally omits large original connector/tree-response bodies; those are available, with their original input ZIPs, in the following complete packages. No repository size rule or allowlist was changed.

| Complete package | Library |
|---|---|
| R4 diagnosis V26 | [HCSN_R4_High_Hazard_Row_Diagnosis_20261229_a053_V26.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-01664f68c2408191a78d841fda04b882_8da960a3c0b48191a74898256d846263&account_id=personal) |
| Conditional gate V27 | [Hepta_Conditional_Risk_Gate_Proof_And_Exact_Checks_20261229_a053_V27.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-309d102ca35c8191bbb18bdf72b1118d_8da960a3c0b48191a74898256d846263&account_id=personal) |
| Main delta V28 | [Hepta_Main_Delta_And_Research_Status_20261229_a053_V28.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-928560fc4bb48191b179a8a45001e18e_8da960a3c0b48191a74898256d846263&account_id=personal) |
| Q30 revalidation V29R1 | [HCSN_Q30_Support_Loss_Exact_Revalidation_20261229_a053_V29R1.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-cab675aa800c819196ab07ad9411f6c6_8da960a3c0b48191a74898256d846263&account_id=personal) |
| Static exact decision V30 | [Hepta_Exact_Static_Decision_State_20261229_a053_V30.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-d6ca1faa64ec81919bc10403ede195f4_8da960a3c0b48191a74898256d846263&account_id=personal) |
| Readonly consumer V1 | [Hepta_Readonly_History_Consumer_Complete_Actual_20261229_V1.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-cb52090c28fc81919d242b2d10337cc3_8da960a3c0b48191a74898256d846263&account_id=personal) |

## Qualification boundary

These are verified finite engineering and mathematical results. They do not establish a production consensus engine, decentralized long-term model improvement, independent operators, public model availability, full-chain post-quantum migration or production throughput. The excluded cryptanalysis lane stays open and unexecuted. No 20-hour elapsed-time assertion is made. Later B71 and P2P import results require their own actual receipts and do not retroactively change earlier snapshots.
