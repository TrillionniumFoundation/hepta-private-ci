# R1 V5: actual parameter-owner closure and ordinary Reader consumer

The three V5 validation stages passed on parent 47067a56e3dfdb2196e694e8fbbd7bf5037cd43c. The final 17 source files were formatted after testing and require static review; no test was rerun after scoped fix or formatting.

## Actual test scopes

| Stage | Passed | Skipped | Scope |
| --- | ---: | ---: | --- |
| V5 targeted | 5/5 | 0 | Agentd sequence_parameters integration target |
| V5 owner/worker full | 386/386 | 2 | learning-artifacts 195; worker-host 191 |
| V5 Agentd library | 310/310 | 2 | Agentd library only |

The original V2 owner-targeted 5/5 is inherited using unchanged source/dependency/tool identities. No new owner-targeted stage was run. The full owner suite naturally includes these tests. Targeted and full counts overlap and must not be added as unique coverage. The worker-host 191 comprises 178 library, 1 final-use process, 4 crash-matrix, 4 Sequence/Agentd integration and 4 worker-bin tests. This 386 is unrelated to the earlier CJ05 Neuron 386.

## Preserved failures and scope repair

V2 passed the original five owner tests, then Agentd compilation stopped on nine E0659 diagnostics; zero Agentd tests ran. V3 removed one duplicate test constant and actually ran 1 pass / 4 StateLocked failures. V4 reordered the six test endpoint constructions to respect the unique verifier owner; it actually ran 4 passes / 1 failure because the fixed read-specific evaluator correctly rejected a changed selected abstain candidate. V5 changed only that positive fixture: read and abstain evaluation materials were independently fixed before dispatch, then bound to the actual selected use. Production thresholds, numbers and 16 production/support candidate sources were not changed by these fixture repairs.

The scoped just fix command returned 0. Its outer guard returned 1 because Clippy also changed two existing files outside the 17-source scope. Complete dirty snapshots, three original hunks and logs remain. Only those two files were restored byte-for-byte from the fixed parent, after current post-fix hashes and parent blobs were checked. All 17 tested candidate files remained unchanged. The original fix was not rerun. The original frozen fmt and diff-check then both returned 0; final scope and protected-input checks passed.

## Actual causal path and limits

The positive test loaded all three payloads through the real Artifact/Parameter owners and current frontier, decoded the real numerical head, ran the original Reader, committed the real Cell checkpoint, and consumed that output in the ordinary Agentd preparation path. Passing assertions compared actual captured axis0 values 10485760 and 7340032; their confidences were 5/8 and 7/16, and actual selected candidates were read and abstain. The test does not print its captured array. The separate assertion-evidence file quotes its executed assertions and PASS log; it is not an invented raw trace.

The source, signer, scorer and evaluation trust are explicit research fixtures. No upstream encoder/adapter model forward, complete V3/default daemon, CLI, joint adoption, hot installation or learning gain is qualified by this result. No new HIA library call was performed; real Rust Reader computation did occur.

## Evidence

Original commands, stdout, stderr, manifests, versioned failures and source snapshots are retained. FINAL_FORMAT_PARTS_V5 contains per-file static format diffs; FINAL_VS_TESTED.diff remains the complete original diff. The 17-source delivery has parent, tested and final SHA256/Git-blob identities. Only the root agent publishes Git.
