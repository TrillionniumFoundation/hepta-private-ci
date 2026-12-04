# Hepta source audit scope and concrete boundaries

## Pins and coverage

The default branch was inventoried at `494689d10dde0883f9140b9ed6c42f1c97833fac`
(tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`): the complete recursive GitHub
tree returned 13,096 entries and 11,575 files. Candidate integration #8000 at
`3a001eaa79bdfc149d42afbd3120a327c80a1939` has 11,676 tracked files and includes
Cell/statistics work absent from that default-branch snapshot. Conclusions
about those components use the integration candidate, not the older main.

This is complete file inventory plus focused risk-based code review. It is not
a claim that every line of the roughly eleven thousand files received manual
security review. The native package run executes all 376 discovered tests for
`codex-hepta-neuron` on the final patch. Other crates, generic Codex/UI/network
components, all model payloads and deployment hosts were not exhaustively
executed in this audit. Separate, newer research branches are not silently
covered by #8000's test result.

The concentrated read paths were Neuron Cell definition/inference and replay,
diagonal readout, dense head fitting and statistics, source-set aggregation,
update bindings, owner/journal recovery, shared encoder identity, sparse and
plasticity semantics; Agentd signed shared terminal training; the terminal
Bellman profile; Neural Circuit V1/V2 compilation/execution; and the memory Cell
lab's feature and corpus construction. Relevant test cases and retained native
qualification were checked in addition to prose claims.

## Findings tied to executable source

All links below pin the integration source; this audit's replay fix is described
separately in the adjacent README.

### P2: failed readout admission was reusable — fixed here

The original [readout `propose`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_readout_learner.rs#L256-L363)
recorded a decision only after successful fitting and retention checks. Native
red/green regression confirms that changing a mask could turn a rejected
admission into a candidate. This violated the intended single-attempt budget
boundary within one instance. It was not an observed payment or authority bypass.
The existing dense adapter already retains unsuccessful attempt results in
[its `propose`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_update.rs#L352-L392).

### Architecture blocker: training owner and adoption remain different seams

[Cell update proposals](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_update.rs#L67-L151)
check owner snapshots before and after the learner call, immutable parent/source
bindings, masks and budgets. They return a proposal and do not commit a training
attempt or install new weights. The [journal's frozen admission table](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_journal.rs#L38-L50)
binds fixed definitions and requires host-owned lifecycle transfer for a new
definition. Its witnessed inference history is useful recovery infrastructure;
it is not a durable training-attempt owner or dense-artifact adoption receipt.

The [signed Agentd replay path](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs#L92-L137)
does authenticate original Generator relations and revalidate the source. Its
actual fit call goes to a [constant-state terminal tabular profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-bellman-operator/src/owner_terminal.rs#L76-L175),
which requires homogeneous objective/action sets and terminal owner outcomes.
That path cannot be cited as completed general dense-head imitation from every
external agent trajectory. Joining those concrete seams on one final source
and testing withdrawal/restart/adoption is still required.

### Implemented: bounded weight solving without backpropagation

The [statistics accumulator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs#L89-L131)
builds exact Q48 Gram/RHS moments in `i128`; it is limited to 64 non-bias
features and 256 admitted rows. Merge checks parent/objective identity and
rejects duplicate row IDs; subtraction checks the complete original content
commitment before removing a contribution. The [fit step](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs#L256-L387)
adds the common parent ridge prior once, solves, checks bounded parameter
changes and freezes Q24 weights. The [FP64 solver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs#L13-L100)
uses Cholesky with inverse-residual, condition and relative-residual diagnostics.
Those diagnostics are explicitly not interval arithmetic or a consensus proof.

For fixed features, this solves the convex objective
`sum_i ||W z_i - y_i||^2 + lambda ||W - W_parent||^2` without iterative gradient
updates. This is a real implementation of a useful restricted case. It does not
establish that feature extraction, recurrent state learning, deep language
model pretraining, communication or verification costs disappear. Accumulation
and construction occur outside subsequent fit timing; end-to-end comparison
must include them. Stored heads allow up to 4,096 features, but that is not the
solver's supported feature dimension.

### Architecture blocker: cross-source algebra is narrower than asynchronous learning

The [source-set constructor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs#L24-L120)
permits at most 16 source contexts and 256 rows. It requires identical complete
parent, head binding and consumer scope, route policy, action semantics and
target recipe. Source contexts remain separate. The [single-source profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs#L39-L97)
uses private validated owner batches; its source declarations do not themselves
authenticate independent users, consent or target truth.

Therefore same-parent moment pooling is implemented, while arbitrarily
merging asynchronously changing encoders, generations and action spaces is
not. A future compatible version-transport or distillation protocol needs its
own validation. More source declarations do not prove more independent users.

### Scientific blocker: retained samples do not prove open-world positive transfer

The [dense dataset checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_update_data.rs#L108-L165)
exclude training IDs/inputs from declared retention rows and bind actual
parent/candidate feature batches. The [retention evaluation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src/cell_head_update.rs#L193-L251)
also prevents an originally correct action becoming incorrect on those rows.
These are meaningful local safeguards; they do not certify unknown tasks or
independent populations. The [memory lab encoder and smoke corpus](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/data.rs#L156-L203)
use 32 hashed-word features, a supplied domain bit and generated fixture
variants. Such smoke data cannot establish autonomous cross-user specialization
or foundation-model scaling.

A simple reason no unconditional monotonic gain theorem is available: for one
feature `x=1`, parent zero and ridge one, one source with target `+1` yields
weight `1/2`; adding an indistinguishable source with target `-1` yields zero.
The first source's squared error increases from `1/4` to `1`. Useful routing
needs discriminating context and independent outcome evaluation; user count
alone is insufficient. This is a mathematical counterexample, not a measured
production result.

### Architecture blocker: existing Circuit execution is sequential control flow

[Circuit V2's declared runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-automation/src/circuit_v2.rs#L1-L34)
and [claim path](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-automation/src/circuit_v2.rs#L1199-L1308)
advance durable activations under an existing Automation owner. A completion
chooses a single successor and creates its next activation. Versioned ports,
route digests, bounds and recovery are substantial control-plane machinery;
they do not establish parallel learned tensor circuits, topology growth or
emergent organizations. Those claims need measured routing and communication
costs and a held-out benefit over a fixed sparse or best-single-cell baseline.

## Next discriminating checks

1. One final-source capture-to-dense-update integration run, with fresh authorized
   source events, a persisted consumed attempt, forced restart and no repeat fit.
2. Install the exact resulting artifact through an explicit owner transaction;
   require incompatible encoder/generation to fail before inference and source
   withdrawal to invalidate affected uses with no replay or payment authority.
3. A small, preregistered independent-population comparison: local-only versus
   pooled compatible statistics versus a bounded router, equal total tokens and
   wall/CPU budget, held-out users and unchanged old-task retention.
4. Only if that comparison passes, increase cells or users and measure marginal
   gain, communication, stale versions, admission and evaluation cost together.

These checks are identified remaining work, not silently counted as closed by
this package regression. HIA tooling and current research-branch experiments
need their own source pins and are reviewed separately from this patch.
