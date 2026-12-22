# Fixed22e9 semantic audit — batch8

## Scope and outcome

This batch fully reviews seven previously pending executable sources and seventeen original records/protocols. It remains fixed at commit22e9f7df460818ba9aaeadd0e08961ca1e81abda / tree092e11e2f82905aa9703c3b098e97b69be7d5b0f. No live-head drift is folded into coverage.

The index grows3525→3549. All3525 inherited entries retain exactly the same blob, mode and byte count. Of782 changed leaves,185 now have semantic review and597 remain pending. Of156 recognized changed executable sources,129 are reviewed and27 remain. The chain-derived whole-repository denominator stays15206, with11657 paths not semantically covered, including11060 unchanged-subtree paths not reviewed by the prior chain. Templates2 and CoreJSON4 retain their earlier source review; their four runtime-integration obligations remain open.

One concrete process-lifecycle defect was found in the actual comparison package builder. A minimal two-file repair/regression proposal is sealed as DEL01bdb983281353c2cf256a746ca321db0fd8f131. It is not yet independently reviewed or natively qualified. The batch does not claim all blockers closed.

## Compiler/package/cloud execution chain

The complete build_package.py copies10 comparison Rust sources plus7 dependencies and10 support files into an isolated build snapshot. It fixes Rust1.95.0/edition2024/-O, records the actual executable identity, checks GLIBC requirements against the previously observed2.39 environment, retains source/binary/log identities and builds the sealed package. It states that source identity applies to enumerated files, not an asserted local HEAD or a complete compiler toolchain. Successful compilation/ABI inspection is not a scientific model run.

The old stop_compiler sends SIGTERM, calls process.wait(), then may probe the PGID and later send SIGKILL. Reaping can release the leader PID before the last mutating group signal; a group-existence probe does not prove ownership of a subsequently reused numeric ID. There is also no default-SIGCHLD/exclusive-waiter precondition. No historical unrelated-process signal has been observed here.

The candidate uses a default-SIGCHLD guard and an explicit exclusive-waiter lifecycle premise, WNOWAIT exit observation, all mutating group signals before the only reap, and a single cleanup for normal/error paths. It preserves real exit codes and rejects unconfirmed cleanup. Full main, compiler flags, ABI/packaging/sealed source logic are byte-identical. Four proposed real-helper tests use two tiny actual Python-child controls and two deterministic, safely mocked ownership/reaper counterexamples; they do not run Rust or induce OS PID reuse. Full patch, test absence proof,212 static/tree checks and applicability boundaries are in the separate DEL. Independent peer and actual native qualification remain required.

The complete cloud_bootstrap.py validates exact full-commit URLs, size/SHA bounds, redirects, archive inventory/member canonicality, links, expanded sizes, protocol and approved parent input identities. It then exec-handoffs the same process to the actual owner with the inherited600-second deadline. Pre-science failures retain a not-started/incomplete result. The embedded cloud_request_v1.py is exactly one fixed RUN_PLAN line followed by that entire bootstrap; the package/parent identities and1CPU/2GiB envelope are unchanged. No request is dispatched by this audit.

cloud_metadata_probe.py only discovers the task-owned environment, invokes an existing compiler's version command and checks a pinned README. Its post-capture stdout slices do not by themselves establish a small capture-memory bound; this observation does not close the separate bounded-subprocess engineering work. It supplies neither a trained model nor a full ABI execution result.

## What the Twig evidence actually establishes

The original offline checker wrapper pins its archived source/evidence inputs, runs the exact upstream checker once, retains full logs and requires nine named checkers plus the exact completion marker. The published script bytes match the protocol's historical v2 filename alias. Its original exit0 receipt embeds the same result as RESULT.json, and the complete8390-byte stdout matches that result's digest.

The log contains retrospective summaries of34 published tables, games, scores, tokens and paired statistics. The wrapper reports zero new author calls, neural forwards, games, training steps and scientific outcomes. These are recomputed published records, not independently replayed games or a fresh comparison against Hepta.

The transformer record is more concrete than a paper description: it records one actual invocation of the pinned upstream weight-bank replay,46 edit programs,92 plans,46 applies and51 published identities. The full available CANDIDATE_IDENTITIES rows have turns1..52 with13 absent; the five keep turns37/48/50/51/52 preserve the preceding identity, and all46 edit turns map exactly to registered program filenames. The original actual environment is Python3.14.4/NumPy2.3.5, with the author's older pin explicitly distinguished by the protocol. A compatibility interval does not mean every version was tested.

The original final record reports26 arrays,1479938 F32 parameter words and38011 numeric nonzeros, preserving signed-zero representation. Its final identity agrees across the candidate list, frozen protocol, original compiler result and independent byte-verifier receipt. The reviewed verifier reconstructs the sparse word representation and canonical packed-tensor document; its outer receipt reports exit0.

The current fixed Git snapshot provides five complete output member bodies and the eight-member manifest, but does not provide these three bodies as ordinary files:

| Archive-only member | Bytes |
|---|---:|
| FINAL_WEIGHTS_SPARSE.json | 661780 |
| PHYSICAL_CALLS.jsonl | 108983 |
| UPSTREAM_STDOUT.txt | 62 |

This audit independently checks the five available member identities and the complete manifest accounting:803871 bytes excluding the1044-byte manifest,804915 logical bytes, and1610884 bytes including the805969-byte archive. It does not claim a fresh reconstruction of the missing sparse words or a replay of the missing421-event stream. Their verification remains the original reported verifier result.

The finite compiler path supports WSP-style checked weight editing and byte-identical artifact construction. The parent graph is explicitly opaque. The original result has zero scientific forward, game, optimizer, gradient or author-model calls and does not recreate rejected turn13. It cannot establish global NDU improvement, semantic equivalence of an executed multimodal model, training convergence, or a matched-information/cost quality advantage. HIA/runtime integration and those model-level obligations remain separate.

## Pocket4 metadata failure is preserved

The full probe source limits two fixed read-only commands, streams bounded outputs with cap+1 sentinels, limits aggregate reads and wall/CPU use, opens filesystem components without following symlinks and exports projections rather than raw sensitive environment fields. It distinguishes a stable live-PID observation from configured-only fallback. It does not authorize phase-B or infer historical failure causality.

The actual saved attempt read903 bytes from one successful systemctl command, then failed CONFIG_FILE_COUNT_LIMIT. The tested source predicate requires at most four config paths and uniqueness; the sanitized evidence does not reveal whether excess count or duplication triggered it. No config file, process environment/stat, state payload, journal body or magic was read after that refusal. Model/encoder/broker/replay/write operations remain zero.

All three original stdout records reproduce the separate RESULT and TERMINAL exactly, including the terminal byte offset. The operator terminal is durable complete exit1 with no timeout/cancellation/truncation. This is a definitive original failure, not a successful source binding or new data collection. The guard is not relaxed and the attempt is not replayed.

## Exact verification and remaining work

The24 new semantic rows are bound through nine complete shallow Git trees and572 connected-tree/path checks. The saved-evidence checker performs249 exact source/record consistency checks, including the whole embedded-bootstrap equality, all71 registered upstream input rows, all51 candidate records, original failed/successful terminal distinctions and the explicit unavailable-member boundary. These are pure-JS verification of stored evidence, not new Python/model execution.

The3549 coverage index, all782 changed leaves and full597/27 pending lists are delivered. Existing research/engineering boundaries are preserved. CE05 canonical publication is reported by ROOT atd3388ca1c07434a7d2da34f0b9e2818cd25918d4 with receipt2edea0d6dff44ea993d466e8d7e3210051f4a251. FIRSTHIT's original native gate is independently accepted in peer6cd60b353084d377dc0f7db98eb653b3b02f84fd. CE06's source/carrier peer1cc2772134b46546b203fa473c89da065d24ccc6 accepts the unchanged request for one actual qualification; that actual gate remains ROOT-owned. None of these later states substitutes new bytes into the fixed22e9 index.

Next source work is the remaining finite-controller construction/audit/seal/export chain and the large CoreTab cloud entry/recovery path. The new builder lifecycle proposal also needs independent review and a bounded real-function native carrier before any canonical adoption. No H, ref, model, compiler or optimizer action was performed by this auditing agent.
