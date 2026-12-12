# Dense Cell head update adapter

## Change and source scope

The dense affine fitter and codec from PR #7614 did not implement the existing
CellUpdatePortV1 contract. The new adapter connects that fitter to
propose_cell_update, validates the admitted immutable parent/data/plan, and returns
the original CellHeadArtifactV1 bytes for cold numerical inference. It does not
introduce another model family or change the existing dense optimizer.

Base: `efb8a3a80181220351141cae2caec328cbb78b3c` (#7614), which includes
`3c5f3cccf670c3e34ccd343ea5405313c936b0dc` (#7593). The latter integrates the native
Cell/readout/journal closure onto main `d28e19fb275915ec6336ca8c0e2a4d87ad871975`.
Main subsequently advanced to `b738c187016371a60165fdf82ca2a57112f5082a`; the
Neuron, Infer-Core and Types crate trees are unchanged between those main heads.
The current main still does not contain these pending native readout additions.

The adapter binds the exact parent artifact bytes, Cell definition, scope,
source frontier, source receipt, credit profile, full action/value scalar mask,
next generation, fit plan, training rows and retention rows. Caller source
receipts remain assertions for the admitting host to authenticate.

The original SharedEncoderOwner produces both parent-generation and
candidate-generation retention batches. Their inputs and actual feature words
must match; the adapter never changes a batch's generation. It rejects training
overlap, wrong generation, malformed labels and nonfinite plans. It keeps the
existing 1,024-scalar Cell update limit and frozen uncertainty row.

Retention checks execute the original integer head. Aggregate squared error,
per-output change and unchanged uncertainty/abstention are checked. An action
that was originally correct on a declared retention row must stay correct,
with first-action tie breaking. The test includes actual fitted logits that
improve squared error while changing a correct action to an incorrect one;
the proposal is refused. These checks cover the declared rows, not unknown tasks.

Successful and failed numerical attempts have exact in-memory replay. A changed
request cannot silently retry a completed attempt. No live parent or owner state
is mutated. Every candidate keeps `AuthorityPosture::DENY_ALL`.

## Actual execution

All commands use the original full Cargo workspace, Cargo.lock, package sources,
nextest configuration and `just test` entry. No stub, reduced workspace or
replacement dependency was used.

| Source epoch | Command | Observed result |
| --- | --- | --- |
| First invocation | `just test --locked -p codex-hepta-neuron --retries 0` | 227 old tests passed, but no new test was discovered. Shared target relative dep-info had reused the other worktree's newer binary. This is retained as a failed verification attempt, not adapter qualification. |
| Initial adapter after forcing its crate to rebuild | Same original command | 232 passed, zero skipped; 7.05 s build, 0.359 s tests. All five new tests were enumerated. |
| Independent review correction: correct-action retention and bounded stage time checks | `just test --locked -p codex-hepta-neuron -E 'test(cell_head_update)' --retries 0` | Seven adapter tests passed; 227 unrelated tests were filtered. 7.75 s build, 0.012 s tests. This is not a claimed full 234-case run. |
| Each tested epoch | `just fix -p codex-hepta-neuron --locked` | Exit 0, no source changes. Final scoped fix: 4.05 s. |
| Final source | `just fmt`, `just fmt --check`, `git diff --check` | Exit 0. No behavioral tests were rerun after final formatting. |

The first forced rebuild changed only the local source modification timestamp;
it did not change source bytes or disable the cache. The original misleading
227-case log, the actual 232-case log, the seven-test review log, both fix logs,
formatter log, and both tested source snapshots are retained in EXECUTION.tar.xz.
All archive members were reopened and compared byte for byte. FINAL_SOURCE.json
pins the formatted source separately from both measured epochs.

The seven final controls cover the real owner/trait path and cold artifact,
identity/mask/generation and all four request budgets, immutable parent/owner,
source and plan identity, malformed batches and labels, retained-task loss,
correct-action loss despite lower logit loss, expiry, exact failed replay and
changed-request refusal. Credentials and examples are explicit engineering
fixtures; no real user trajectory or production owner was used.

## Cost, scope and remaining integration

Solver payload and multiply-add bounds are inherited from the native ridge
profile. The adapter adds both retention heads' affine products to its declared
step count. Its internal payload bound excludes borrowed immutable inputs,
construction, allocator metadata and process RSS. Elapsed checks run before the
solver, after it, at each retention row and before retaining a result. The solver
itself is bounded but not interrupted; a hard process deadline belongs to the
host. Exact retries retain the original measured cost.

The dense action/value head is distinct from NeuronModelPort's drive/prediction
semantics. The adapter does not invent a drive mapping to claim daemon adoption.
The native update owner and the original cold CellHeadV1 evaluation are the
implemented boundaries. Durable candidate publication, a product caller,
authorized cross-user replay, independently observed utility, adoption,
FinalUse and Chain settlement still require their own composition.

The change is one complete typed binding plus stateful update adapter. Its two
production modules are 319 and 226 lines; seven tests occupy 411 lines. This
exceeds the 800-line change-size guideline because the first usable adapter must
include both immutable input admission and the trait/replay/retention contract.
No public partially usable admission API or duplicated production optimizer is
introduced just to split those inseparable checks. Review data admission first,
then the trait implementation, then the owner and cold-load controls.

Hosted CI is separate. At inspection the unchanged #7614 head had successful
Architecture, Linux/musl, ARM macOS, Windows and cargo-deny checks, but its
required CI result failed: macOS Intel PTY tests failed and the app-server shard
failed before cancellation. Those failures are not changed to passes by the
local Neuron results. See
https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46381284111/job/141721579295.
