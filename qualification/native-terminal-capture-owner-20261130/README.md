# Native terminal capture qualification

This change connects an independently signed Outcome to a physically observed native terminal through the existing Agentd learning owner. A terminal is separate from usefulness: the executable fixture explicitly records a censored Outcome with no value and no observed-at label.

## Contract

Prepare reads the current Memory Replay grant, then under the existing sole Ledger writer checks live Agentd admission, the exact terminal run, and an exact historical witness-acknowledged Decision. It retains the unchanged Decision support and creates a separate typed capture binding. That binding includes the original Decision event, native request/thread/turn/correlation, current source policy and revision, consumer/workspace, and complete run fence.

Commit rereads Memory outside the writer lock, rechecks admission and source/run identity after acquiring the lock, samples the real millisecond clock, and verifies both the complete Outcome and its capture relation with the existing independent Observer identity. The actual append uses the same production learning sink. A known append survives post-commit source or admission failure as a recovery result. The API creates no trust root or signer and grants no selection, dispatch, training, or payment authority.

The companion caller invokes this only after the public durable AppServer driver has verified correlation and settled the physical record. Missing host configuration refuses capture explicitly. The old NativeRunOutput and existing wire retain their meanings.

## Actual verification

The archive contains original complete stdout/stderr, result records, every source hash recorded by the runners, and the failed attempts. The index gives each member's byte length, SHA256, and Git blob. The archive was decoded and every member compared before export. Raw compiler logs are kept inside the lossless archive so spelling checks do not scan compiler diagnostics.

| Gate | Actual result | Source boundary |
| --- | --- | --- |
| Both packages, all-target strict Clippy | Exit 0; await-holding-invalid-type denied | b3676a4b7180e5651c58383f2768decd4136d2cc |
| Public daemon and physical driver integration | 1 passed | Same b367 checkpoint |
| Native owner and capture unit gate | 14 passed: 6 capture plus 8 prior native tests; 219 filtered | Same b367 checkpoint |
| Scoped just fix | Exit 0; two intended test-only suggestions | One unused import and one needless borrow |
| Final all-target strict Clippy | Exit 0; await-holding-invalid-type and unused-imports denied | 6de9db8cc843236a35cb1b73ab2faedbe8c4808b |
| Explicit just fmt --base | Exit 0; all 17 changed Rust files and 1 BUILD | Final 27b75a68b0af7bbca6632293abee147c011f5e6d |

The source-only formatter baseline fde442b6b89678016ad5068b28fc6f63135095fd has exactly the canonical c3b6289468df220f76e9f46b3b66959f4eacbc09 tree, 519e7c05661cf733871db3c04325fcd15812ce39. The API publication commits have their own metadata; the recorded tests ran against the stated local source checkpoints.

The first default fmt covered only two dirty files, so it is explicitly partial. A later explicit-base invocation formatted all Rust sources but failed because DotSlash was missing. The next invocation found the interpreter but the sparse checkout lacked tools/buildifier. The successful final invocation restored the exact canonical buildifier manifest, used the official DotSlash 0.5.9 binary verified against its published SHA256, and ran the repository's unchanged Buildifier 8.5.1 pin. No test was rerun solely for the resulting mechanical formatting.

The public fixture initially failed because its source owner was not registered in Fleet. After that fixture correction, the real driver exposed a production generation-domain bug before any teacher request. The caller layer fixes that bug. A separate all-target lint failure exposed expect calls in a helper imported by the integration target; the shared helper now returns Result, without a new lint allowance. These failed epochs remain in the archive.

## Scope still open

These are local qualification keys, a local fixture provider, and real production code paths. They are not live-user enrollment or independent evidence of useful model output. The capture relation covers physical terminal observations; complete tool-action trajectories remain separate work.

The signed attempt is retained by the live caller when a reply is unknown, and the existing exact historical ledger API can reconcile it. This change does not persist capture attempts across loss of the entire caller process. A durable attempt journal and concrete authenticated Observer query protocol are the next layer.

Memory source checks surround the transaction but do not form an atomic cross-store withdrawal fence. Sibling Artifact and Memory time-window changes are not silently included in this canonical c3b-based layer. This evidence does not establish cross-owner adoption, FinalUse, payment, training quality, or a new foundation model.

Files: [validation summary](VALIDATION.json), [source identities](SOURCE_IDENTITY.json), [complete evidence archive](capture-evidence.tar.gz), [archive member index](capture-evidence-index.json).

## Owner layer size and dependencies

This first layer changes 11 source files, with 1,559 additions and 252 deletions. Production and protocol changes account for 643 additions and 2 deletions. Shared fixture changes account for 625 additions and 250 deletions; 288 lines of actual durable-owner fixture are extracted for reuse by both the existing unit tests and the companion public integration test. Test cases and module registration account for 291 additions.

The owner layer contains the typed preparation, independent signature verification, actual Agentd terminal-state reader, and the sole-owner request/reply arms together. Separating those pieces would leave public types with no authorized owner implementation or an uncallable implementation. The caller and its physical-driver test are kept in the next layer.

The 14-test combined execution includes the caller's source epoch, although these unit cases exercise this owner and the prior native owner. No separate execution of this API publication commit is claimed; normal CI must validate its exact tree.
