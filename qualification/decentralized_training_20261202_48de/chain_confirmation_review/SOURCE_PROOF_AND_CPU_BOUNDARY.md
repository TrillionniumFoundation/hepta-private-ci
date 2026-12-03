# History product reuse: source proof and retained failure boundary

## Status

The original Chain #1059 qualification remains **FAIL: `CONFIRMATION_TARGET`**. Its zip is retained at SHA-256 `c978aac822346705322024aebac8eb9205f227e8c4956bf308df0d8df42fcfe5`; the tested commit is `972c6e42f88bd978cbec5ac5714c3d3212b2053d`, tree `5099872c3bb008e6f6c9327415dfff4b0a12e5ae`. The five named Rust executions passing does not turn the separately failed finite business gate into a pass.

The candidate starts at `64959abfd627ab112614c02706b15f42099d7a82` and consists of two separate commits:

1. `506b0b80f`: explicit full-limb entry for the existing mathematical product cache; the original transposed entry remains available as a differential control.
2. `b5081fddd65431bed14413bf86cd1d43acf6efa6`: independently owned, initially empty History product session and native importer controls.

Candidate tree: `e20330592908db6914aea77edee9b2c6003c798f`. Seven source files changed. The source is frozen and its snapshots use `.rs.txt`, so generic Rust formatting cannot silently rewrite evidence. The [source manifest](SOURCE_CANDIDATE.json) records exact file hashes. Preflight and `git diff --check` passed. **This review has not executed rustfmt, Rust compilation or the Rust tests.** Later native qualification must identify its actual formatted source, not retrospectively describe this source-only review as execution.

The original four-second fixture, its sixteen attack clients, receiver policy, fixed Host checker, raw public importer APIs and failure artifact were not edited.

## What the failed artifact actually shows

The [read-only reconstruction](FAILED_ARTIFACT_ANALYSIS.json), produced by [the analyzer](analyze_confirmation_artifact.py), verifies the zip hash and checks that the examined original native paths still match the failed tested commit byte for byte.

The baseline confirms one transaction after 3.025622301 seconds from business start. Under pressure, seven honest submissions succeed, but only two independent History page imports run. The first succeeds; the second returns `PUBLIC_REQUEST_DEADLINE`. Pressure therefore has zero independently confirmed transactions within the original window. Its receiver matches the valid honest prefix and no attack is accepted; full receiver-versus-independent-client native state equality is false because the client did not finish. Those are different facts.

| Pressure replay | Caller CPU | Replay wall | Work-phase fresh Host calls | CPU inside those Host calls | Fraction of caller CPU |
|---|---:|---:|---:|---:|---:|
| First | 78.337424 ms | 1.589681654 s | 1,099 | 62.606298 ms | 79.92% |
| Second | 72.975421 ms | 1.196095960 s | 1,099 | 64.563624 ms | 88.47% |

Each page contains one different packet. There is no evidence of a duplicate W1 replay of the same packet. The first pressure page also spends about 400.738 ms in its page CPU-reserve wait; this is a separate wall interval and is not another 400 ms of CPU.

The optional whole-parent CPU sampler has four intervals per replay, with eight endpoint samples. Their combined caller CPU is 1.118098 and 1.097888 ms respectively. Removing that diagnostic cannot explain away the much larger required Host cost.

The receiver already installs an exact negative W1 cache. The artifact has 471 observed cache attempts: **448 cached refusals and 23 actual full replays**. The latter count is consistent with sixteen different false proofs and seven honest proofs. Receiver mutation dispatch CPU is 255.379564 ms in total, of which W1 attempt CPU is 54.845929 ms. W1, body decoding, signing and CPU-settlement samples are nested parts of dispatch and must not be added to it again.

The real fixed parent samples also show throttling during both independent work intervals: 9/9 and 10/10 observed periods are throttled. Whole-parent CPU deltas are 217.780 and 260.610 ms. Those values include all concurrent processes under the parent and must not be added to the per-actor CPU figures below.

## The mathematical result that can legally be reused

The existing `TaskProductFactCache` was present in the failed source, but the Node/History importer did not reference it. Unlike a challenge-specific transcript cache, this cache contains the challenge-independent product.

In the actual W1 construction, over the compiled finite field:

\[
E=E_L E_R,\quad F=F_L F_R,\quad A'=A+E,\quad B'=B+F.
\]

The fresh transcript computes the masked product \(C'=A'B'\). The correction code returns

\[
C=C'-(A F_L)F_R-E_L(E_R B')
  =(A+E)(B+F)-AF-E(B+F)=AB.
\]

Consequently, complete canonical A/B bytes and the compiled profile, dimensions and field determine the true product independently of challenge, target, task eligibility, owner permissions or State. Reusing that product does **not** justify reusing the current challenge's trace or its authorization.

The artifact reconstruction parses all seven exact honest packet wires, finds seven distinct challenges, verifies identical complete A/B bytes, checks each current task/ticket binding, and independently computes the integer modular product. Every claimed product equals that result. The common A/B SHA-256 is `312ad8d99b89dbfb0ab13916e97048d8b5fb5e92e695da2d7b7e132fdd475321`. This Python check is not a signature, native State or transcript-replay qualification.

For these exact challenges the callback count is:

\[
1099 = 256\;\text{noise} +128\;\text{mask rows}
     +512\;\text{transcript tiles}+200\;\text{product rows}+3\;\text{boundaries}.
\]

A true exact-product hit avoids recomputing the 200 correction rows. It retains the fresh noise, mask preparation, all 512 transcript tiles, current C comparison and final boundaries: **899 callbacks**. One cold packet followed by six exact hits therefore changes 7,693 to 6,493 callbacks, saving 1,200, or **15.5986%**. This is an operation-count derivation. It does not establish an equal CPU percentage, a latency percentage, the cheapest verification algorithm, or a four-second result.

## Candidate ownership and publication boundaries

The public `HistoryTaskProductSession` exclusively borrows one actual Node and creates one empty cache slot internally. Its fields are private. There is no external cache parameter, serialized cache input, producer/receiver fact import or Clone implementation. The source, target tip and original absolute deadline are fixed for that session. Constructing a replacement session starts cold, including on the same Node. It does not replace the Node's original persistent CPU owner or create new service credit.

The private cache is passed into the existing WorkCheckedPacket construction inside the original metered History admission. It repeats current encoding/field/task/target checks, uses exact complete A/B equality for lookup, and replays the entire current challenge transcript with the explicit full-limb kernel. The old transposed cache entry is retained. The plain public History APIs and shared poller still choose the raw path. The continuous-owner path explicitly refuses this new opt-in instead of silently substituting another owner protocol.

Every actual arithmetic callback still invokes the original fresh Host/resource/deadline/CPU check. The 200 callbacks disappear only when those arithmetic rows are genuinely not computed from an already proved product. No successful Host verdict, file descriptor, membership result, resource text, task eligibility, M06 result, owner permit or commit decision enters the cache.

The cache publishes only after successful W1 arithmetic, current claims and the final W1 callback. A later M06/commit or final Host failure can leave a **true mathematical product** in this volatile cache. This is deliberately not a native admission receipt. Every retry still enters current native context, M06 and commit validation. Cancellation before that W1 completion publishes no new fact; previously established positive facts remain mathematical facts. Poison is an explicit local error without an implicit raw fallback. Contention preserves the existing cache contract of doing accounted arithmetic rather than waiting or granting work.

Per-packet observations report exact-input hit, product reuse, transcript entry/completion, product reconstruction and native packet-call success separately. A successful packet call can still be followed by a failing page cleanup/final Host check. The overall API return remains authoritative for local completion; the observations do not certify independent operators, fairness, useful work or confirmation.

## Disjoint CPU accounting and the necessary condition

For a fixed window \(W\), choose disjoint scopes:

\[
C_{\rm verifier}(W)+C_{\rm server}(W)+C_{\rm attack\ clients}(W)
+C_{\rm honest\ clients}(W)+C_{\rm other}(W)\le B_{\rm parent}(W)
\]

as a necessary capacity condition for a completed execution. It is not sufficient: CPU must also be scheduled soon enough, and the remaining sequential I/O and validation must finish. The nominal rate budget is \(0.25\times4=1\) CPU-second. The artifact's actual parent has a 25,000 μs quota per 100,000 μs period. This review does not assert that exactly 1,000,000,000 ns is a hard upper bound for every arbitrarily aligned four-second interval. Period boundaries and measurement brackets must be handled before making that claim.

The analyzer conservatively selects client calls fully inside the original window, receiver accepted-to-task-close envelopes fully inside the observer-mapped window, complete independent replay intervals, and only a fully contained W1 interval from the partial second replay. For the latter it bounds the observer epoch using both enclosing replay timestamps and the latest observed Host endpoint; it does not pretend that nested observers share an identical zero.

| Disjoint known pressure scope wholly inside the original window | CPU |
|---|---:|
| 464 attack-client calls | 248.585340 ms |
| Seven honest-submit calls | 3.975083 ms |
| Two honest-History network calls | 1.479555 ms |
| 31 head-client calls | 16.846667 ms |
| Receiver dispatch owner samples in 504 contained connection envelopes | 261.756938 ms |
| Separately recorded receiver scoped-worker CPU | 0 ms, known in this sample |
| First complete independent replay | 78.337424 ms |
| Contained W1 portion of second, incomplete replay | 67.941920 ms |
| **Known disjoint lower bound** | **678.922927 ms** |

This is a lower bound, not total in-window CPU. It excludes reactor/authentication/I/O overhead, diagnostics and setup outside the selected scopes, CPU from boundary-crossing calls, the non-W1 remainder of the partial replay, unknown clocks, and other parent processes. Whole joined attack-thread CPU (331.299164 ms), reader-thread CPU, nested Host CPU, full W1 CPU, settlement totals and whole-parent counters are deliberately not added again.

The number of completed attack calls is **endogenous**. Changing verifier cost changes scheduling and can change how many attack calls finish before the same deadline. The 464 calls cannot be treated as an externally fixed workload in a proof that completion is impossible or that the new path will succeed. An upper budget for the whole parent also provides no application-level minimum CPU reservation for this particular verifier. Real service fairness therefore remains separate from the product reuse improvement.

## Necessary native controls and next qualification

The retained cache suite already exercises six structured/dense input families across fresh challenges, exact-input non-aliasing, eviction, malformed/current claims, target changes, cancellation, contention, poison, concurrent challenges and storage bounds. Two added controls compare the explicit full-limb path against both retained transposed cache and scalar reference, including matching callback sequences and warm current-claim/cancellation failures.

Five Node controls were added:

1. Two fresh challenge imports, first cold/second warm, compared with independently executed raw native state.
2. Warm product plus current resource refusal, wrong page parent and forged C; failures preserve native state and do not turn a product into authority.
3. Cancellation at actual fresh W1 noise after a warm exact-input lookup; no partial transcript is accepted and retry uses the retained true product.
4. New session and different Node both start cold; the original CPU domain is preserved and an already expired deadline is refused.
5. The public session calls the real fixed Host entry. An unprovisioned Host must refuse before W1 and print that branch explicitly. A provisioned Host must perform two real guarded replays and identify the second product hit. Neither branch is the original pressure gate.

The injected callback used by the first four component controls is explicitly a **test cancellation instrument**, not a synthetic production credential. The fifth is the real public boundary. Source review is not execution of any of these controls.

Use an already warm target for focused native qualification, with the actual compiler/format/source inventories retained:

```bash
cargo test --release --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives --lib pon_work::task_product_facts:: -- --test-threads=1
cargo test --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib ingress::history_task_products::tests:: -- --test-threads=1 --nocapture
cargo test --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib ingress::history_import::tests:: -- --test-threads=1
```

A later opt-in performance observation must carry a new source identity and explicitly report reuse. It must preserve the original failed report, absolute window, attacks, target, and missing/late outcomes. It cannot be attached retrospectively to the old raw gate or described as proof that every blocker is closed.
