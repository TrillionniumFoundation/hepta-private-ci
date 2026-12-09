# Resume a canonical intelligence run after NDU

The canonical prefix computes the objective and NDU on the original ports. Its live continuation retains those ports and the original absolute deadline. The neuron owner reserves one attempt before dispatch. Finishing it rechecks the original input, journal anchor, witness and deadline before previewing a checkpoint. The original commit path still owns journal and witness publication.

The caller supplies the monotonic deadline and must retain a dispatched task and its execution permit across cancellation. Dropping a handle leaves the reservation occupied. The existing synchronous path keeps its prior timing behavior. The new API covers one live owner incarnation. Ordinary host admission, durable continuation recovery, artifact eligibility between a later read and Ready, serving policy and measured model benefit remain open.

## Reproduction and results

The source parent is commit 69b648f5e75a3af7075ff034b041bdf4dc05b7a4 on #8240. The 14 Rust files span hepta-neuron, hepta-intelligence and hepta-agentd. The original per-case timeouts, serial test execution, default targets and zero retries were fixed in the plan. Six new mechanism cases and 39 existing cases passed in the single behavior run. The tests used the actual journal, witness and canonical stage code with a labelled feature-control fixture. The three actual ELF identities match before and after the run.

| Attempt | Result | Wall time |
|---|---|---:|
| v1 compile and list | Missing root compiler input docs/modules/MODULES.json. Zero behavior cases ran. | 111.672 s |
| v2 compile and list | New nested test imported an ambiguous assert_eq macro. Zero behavior cases ran. | 34.994 s |
| v3 compile and list | Explicit import compiled on the complete source projection. | 64.601 s |
| v3 original just test | 45 of 45 passed. The current-run JUnit and exact test binary roster are included. | 9.278 s |
| First just fix | Exited 101 while resolving neuron metadata. The shared cache contained multiple fingerprints. | 70.466 s |
| Independent just fix | Exited 0 on a new empty target. Clippy left all 14 candidate file hashes unchanged. Three unrelated baseline changes were archived and excluded. | 252.944 s |
| v4 just fmt and check | Both exited 1. The comparison checkout treated unrelated Bazel and Python sources as new and selected missing tools. | 47.634 s and 20.861 s |
| v5 just fmt and check | Both exited 0. The complete comparison baseline contained 10,789 files and selected exactly the 14 published paths. | 0.409 s and 0.189 s |

The first formatter invocation after behavior testing also exited 2 because the partial root checkout lacked the repository formatter policy. All attempts are retained. The three compile/list attempts and subsequent tooling used different materializations. No additional behavior cases ran for formatting. The publication contains the final formatted files. The native archive also contains the actual source bytes from the successful test run.

The archive contains 96 files and occupies 555,356 bytes. SHA256 is a7c71480dd1db48f4a28c2c258b6b78f345c46b86e6d421e4fa1c801c401afee. EVIDENCE.json pins each member, the tested and published source and their Git blob identities. The recorded wall times are nested where a wrapper invokes a child. The test was a scoped native mechanism qualification. The parent 49-package gate and its 14 failures retain their original status.
