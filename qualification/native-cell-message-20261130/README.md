# Native numerical Cell messages — qualified recovery revision R1

The fixed experiment demonstrates actual native Cell A output changing native
Cell B's input and prediction through a numerical message and the existing
Sparse operator. The direct-input flat comparator has **lower error** than the
two-Cell chain. This is an opt-in mathematical example; it does not connect the
production Circuit scheduler to native numerical execution or demonstrate
learned routing, topology, representation, user benefit, or useful work.

The original Neuron package qualification passed **227 tests, zero skipped**.
The new example was then built with the original release profile and executed
once. All five comparison attempts completed and the frozen mechanism criteria
passed. Every example output retains `DENY_ALL` authority.

## Fixed experiment and controls

The protocol was fixed before any result. All coordinates are exact Q24 dyadic
values. A uses eight scalar training rows and learns target `a`. Each B uses the
same 81 training pairs and learns target `abs(a-b)`; evaluation uses 64 pairs at
disjoint coordinate values. The formula, task, encoders and topology are
deliberately authored and analytically known. This is not blind validation.

Both heads use the existing native parent-regularized ridge implementation with
`lambda = 1/4096`, the **SUM** squared-error objective, and regularization of the
bias as well as the weights. The zero parent has generation 1 and the trained
candidate generation 2. Uncertainty and the abstention threshold remain zero.
The actual widths are 1 for A and 2 for B; the admission bounds remain 256 rows,
64 features, 4,096 bytes of logical FP64 solver payload and 10,000 solver terms.
These are solver/input bounds, not process RSS or total execution-cost bounds.

The complete path is native fit → artifact serialization → create-new file and
file sync → actual file read and canonical decode → full artifact equality →
`SharedEncoderOwnerV1` → `CellHeadV1.evaluate`. A's evaluated action logit becomes
the typed numerical message. B's actual input is `[used_message, b]`. Its driver
calls the existing `sparse_tick` with `[m-b, b-m, 0, 0, 0]`, top-1 selection,
zero rates and thresholds, and fresh state for every row. The two consumed
activation coordinates implement a fixed positive-part feature map on these
bounded inputs. Sparse's other internal state can be projected; this report
does not assert that no internal projection occurs.

| Arm | Input used by B | Control meaning |
|---|---|---|
| Intact | Actual A message from the same row, plus `b` | Complete numerical edge |
| Cut | Zero plus `b`; A still executes and its original message is retained | Equal-call edge removal, with B refitted |
| Mismatched | Actual A message at `(37*i+17) mod N`, plus recipient `b` | Fixed counterfactual pairing; original source identity is retained |
| Flat | Raw `a,b`, through the same Sparse operator and B fit | Strong single-head comparator with direct access to both inputs |
| Dyadic fold | Fixed native A computes `a/2`, fixed native B computes `2m+b`; compare a native head computing `a+b` | Exact affine reparameterization control, with no fitting |

The source input and message structures contain no training label. Sender and
receiver supervision are materialized separately before fitting. Evaluation
targets appear in the output trace after the real forward calls. Every
receiver trace records the original message, used scalar, recipient identity,
actual input and feature digests, feature values, generation and prediction.
Source metadata is provenance, never a numerical feature or authorization.

The intervention check is distinct from the refitted cut arm: **the same fitted
B weights** receive a fresh `[0,b]` encoder input for each evaluation row. The
dyadic control also uses real serialized, cold-loaded native heads. Reusing a
row index with a different actual input is allowed by this encoder API, which
has no request-ID cache; that fact provides no authorization or replay guard.

## Observed quality and mechanism

| Arm | Heldout rows | Exact squared error, Q48 | MAE | MSE |
|---|---:|---:|---:|---:|
| Intact | 64 | 21,367,824 | 0.000028312206268310547 | 0.0000000011861525095469005 |
| Cut | 64 | 3,157,502,128,824,848 | 0.35156330093741417 | 0.17527657818621467 |
| Mismatched | 64 | 3,715,622,040,110,930 | 0.38455897755920887 | 0.20625845698679257 |
| Flat, same Sparse | 64 | 1,678,768 | 0.000008217990398406982 | 0.00000000009319034433019624 |

A changed one parameter and each fitted B changed three. Every serialized
artifact cold-loaded exactly. In the intact arm, the same-head zero-message
intervention changed the actual features and prediction on **64 of 64** rows.
The dyadic chain and folded head were exactly equal on **64 of 64** Q24 outputs.

All per-row and aggregate differences relative to intact are retained. The
mismatch permutation changes the source row without selecting on the result;
nine of 81 training rows and eight of 64 heldout rows naturally retain the same
scalar message value. Those cases remain in the traces and scores.

Intact's squared error is `1335489/104923` times flat's squared error. Thus the
message is used, but composition offers **no quality advantage over flat** on
this task. The fixed Sparse feature map already exposes the target relation to
a direct-input head. Edge ablation alone would not justify a claim of new
expressive power; the flat and exact affine-collapse controls are essential.

## Budget and timing accounting

The successful observed counters match the pre-execution count specification.
No per-row A output cache is shared across the intact, cut or mismatch arms.

| Scope | Encoder/driver calls | A forwards | Sparse calls | B/folded forwards | Native fits | Artifact decodes |
|---|---:|---:|---:|---:|---:|---:|
| Shared A fit preparation | 8 | 0 | 0 | 0 | 1 | 1 |
| Each intact/cut/mismatched arm | 354 | 145 | 209 | 192 | 1 | 1 |
| Flat arm | 209 | 0 | 209 | 192 | 1 | 1 |
| Dyadic control | 192 | 64 | 0 | 128 | 0 | 3 |

Each fitted B's 192 forwards comprise 64 trace forwards, 64 same-head
interventions and 64 native holdout forwards. Counters are boundary attempts;
the native holdout's completed row count is available on success. If it fails,
partial internal head-call counts are unknown and its inclusive elapsed cost
must still be retained. A failed output-directory or journal write could stop
later records. Neither occurred in this qualification.

The one complete numerical child took **31.251095 ms wall time** and **18.677 ms
CPU time** (12.452 ms user plus 6.225 ms system). This includes all arms, shared
preparation, artifact I/O, traces and result writing. It is a single descriptive
observation, not a comparative speed experiment. Nested stage timings are
retained in full and must not be summed twice. Any circuit-cost comparison must
include A's common fit/freeze/load; flat does not incur that preparation.

## Actual commands and test composition

The original workspace, manifests, lockfile, profiles and features were kept.
The complete workspace was hydrated with original files, with no dummy targets
or removed members. The actual original commands ran in this order:

1. `cargo metadata --locked --offline --no-deps --format-version=1` — passed.
2. `just test --locked --offline -p codex-hepta-neuron --all-targets --retries 0`
   — **227 passed, zero skipped**, 27.894533939 s complete-command wall time.
3. `cargo build --locked --offline --release -p codex-hepta-neuron --example native_cell_message`
   — passed, 31.214984870 s complete-command wall time.
4. The frozen actual release executable ran the fixed protocol **once** — all
   attempts completed; no tuning or rerun followed its quality results.
5. `just fix --locked --offline -p codex-hepta-neuron --all-targets` — passed and
   changed no source bytes.
6. `just fmt` and `just fmt --check` — passed.

The all-targets command compiled three test binaries. The library owns all 227
test cases. The existing `digits_head_compare` example and new
`native_cell_message` example each have **zero unit-test cases**. The new
example's numerical path was exercised by the separate actual release run,
not by inventing an additional test count. Results from earlier qualifications
are not added to this total. Complete logs, JUnit and the three test-ELF
identities are retained in `TEST_MANIFEST.json` inside the evidence archive.

No tests or numerical execution ran after fix/fmt. Of the 363 recorded
qualification source/configuration inputs, 357 are unchanged and six example
files changed only through the original formatter. For each of the six, the
actual formatter's output from the measured bytes equals the final bytes
exactly. `SOURCE_COMPARISON.json` records this mapping. The executed release ELF
is bound to **measured source**, not falsely relabeled as built from final bytes.

Rust and Cargo were 1.96.0, just 1.59.0, and cargo-nextest 0.9.152. Lost tools
were restored from official upstream release/CI artifacts; nextest is the
official same-commit Linux CI binary, not the previous environment's ELF.
Original checksums, URLs, command versions and selected environment variables
are in the evidence. No replacement just/nextest wrapper was used.

## Source recovery and publication identity

The publication base is commit
`efb8a3a80181220351141cae2caec328cbb78b3c` (#7614), tree
`10c6f026f5f85d1e8b95d218538391c71f1935bc`. The local worktree's real Git HEAD
remains `d28e19fb275915ec6336ca8c0e2a4d87ad871975`; the exact native directories
and original manifests were materialized from the published tree. The existing
native overlay is not part of this example's publication payload.

The earlier temporary worktree was lost when the execution environment was
replaced. This is **recovery revision R1**, not a claim to have recovered the
original six source files byte for byte. Contract, fixture and message were
rebuilt; the other three modules were transcribed from complete prior readback
without pre-loss hashes. The initial R1 checkpoint is retained. Before any
execution, static review added only missing reporting: MAE, paired differences,
and both dyadic feature vectors. Task, split, lambda, controls and gates stayed
fixed. The original protocol was recovered exactly, SHA256
`fb4bdd9b6c1e93666279024f01d8d1c1a1936e18f677668d4b6f13aa3a3095d3`.
Its original `source-only` status is a **pre-execution declaration**; its bytes
were deliberately not rewritten after execution. `OBSERVATION.json` records
the later actual qualification.

The new code consists of six private example modules, with no library export,
dependency or production-launcher change. The formatted modules total 1,095
lines, each below 500 lines. Review stage 1 is contract/fixture/message plus the
protocol (433 added lines); stage 2 is fit/controls/entrypoint (718 added lines).
The evidence is a separate mechanical stage. Source byte hashes, file modes and
nanosecond mtimes are checked before and after packaging.

## Evidence and remaining boundary

`EXECUTION.tar.xz` preserves the original complete command receipts/logs,
28 numerical outputs, pre-execution freeze, measured and final named source
snapshots, source blobs/maps, exact formatter mapping, original R1 checkpoint,
tool provenance, JUnit, read-only verification and independent review. Its
member manifest is checked after decompression. Actual release and test ELF
bytes are retained in the separate complete downloadable companion,
`native-cell-message-r1-complete-evidence.tar.xz`; their identities remain in the
Git evidence. The companion does not claim to contain the entire machine,
Cargo cache or upstream tool binaries. `MANIFEST.json` binds the publication
payload and both archive identities.

Independent review read all 28 raw output files, the release ELF identity and
363 measured-source identities; it independently recomputed the 256 heldout
rows, 192 paired differences, intervention counts and 64 dyadic equalities.
It did not rerun the example, tests or the author's verification program. Its
complete report is included with SHA256
`ad2a7a077910d7aa264e3a238719b3494af1bbe33006a0e50135cf089e01fece`.

The next production gap remains a real numerical execution adapter connecting
the Circuit scheduling layer to native Cell messages. This example does not
implement that adapter. It also leaves learned edge selection, joint credit
assignment, multi-user authorized trajectory training, sustained improvement,
heterogeneous latent interoperability and foundation-model convergence open.
No owner, signature, grant, adoption, payment or real-user claim is made.
