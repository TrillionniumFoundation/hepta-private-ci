# Retention after the invariance experiment: research and contract implications

This note is outside the frozen followup protocol. The sources were checked on
14 December 2026 while publication was pending, after the development pilot. No
model, seed, update budget, criterion or confirmation procedure was changed.

## Relevant current primary research

[Gated DeltaNet, ICLR 2025](https://arxiv.org/abs/2412.06464v3) combines adaptive
forgetting with targeted delta-rule memory updates. That separates global decay
from association-specific editing. Its retrieval and length results concern its
own models and benchmarks; Hepta's cells have not reproduced those results.
The current arXiv version is dated 6 March 2025.

[Kimi Linear, 1 November 2025](https://arxiv.org/html/2510.26692v2) gives the useful
recurrence `S_t=(I-beta*k*k^T)Diag(alpha)S_(t-1)+beta*k*v^T` and extends forgetting
from one scalar per head to channel-wise rates. It combines recurrent attention
with full attention. Its scale and efficiency measurements do not transfer to
this 410-parameter experiment. The explicit recurrence makes the persistence
condition easier to inspect than an unspecified biological analogy.

[Gated DeltaNet-2, 6 November 2026 revision](https://arxiv.org/html/2605.22791v2)
separates channel-wise erasure from channel-wise writing while retaining decay.
The [arXiv record](https://arxiv.org/abs/2605.22791v2) identifies it as accepted
at NeurIPS 2026. Its update has separate factors for prior-state decay, key-side
erase and value-side write. Those are concrete mechanisms to compare in a future
MEM/PRED implementation, instead of assuming that a larger generic GRU solves
retention. Reported benchmark gains are the authors' results, not replicated here.

## Our inference from those equations

For the KDA recurrence, alpha=1 and beta=0 give exact recurrent-memory identity.
For the decoupled update, identity decay and zero erase/write gates do likewise.
These are algebraic sufficient conditions. Ordinary sigmoid parameterizations
do not guarantee them on input zero; in particular, sigmoid(0)=.5. Adopting a
newer gate architecture therefore does not prove an idle-input no-op property.

The present GRU has `h'=h+z*(n-h)`. Its zero-input transition can move state through
biases and recurrent matrices. A retained post-pilot diagnostic demonstrates that
behavior in the fitted model: eight added idle events to the already-seen length8
switch episodes reduce masked accuracy from .98828125 to .22265625, with mean
state displacement 1.711425. This diagnosis reuses the same 512 rows and weights;
it is not fresh confirmation. Event canonicalization removes those extra neural
steps and stays identical under the declared synthetic task assumptions.

A future comparison should distinguish learned approximate retention, an explicit
no-op invariant and supplied event compression. It should include time-driven
latent changes and action-driven hidden changes as negative transfer tasks. In
those worlds, ignoring an unobserved action or elapsed interval can destroy the
sufficient statistic. A hard no-op needs a causal contract, not missing feedback
alone; the present action-driven counterexample demonstrates that boundary.

## Consequence for the Hepta state contract

Skipping a recurrent memory update cannot silently skip the observation ledger.
An owner still needs to record the raw event, source frontier, cost and accepted
input profile. A production adapter may need distinct source and kernel cursors,
or an explicit state-preserving observation operation that advances the source
cursor. These are proposed contracts, not implemented features of this study.
TemporalKernel's current validation requires ordered observation cursors; bypassing
it would invalidate replay/readback evidence.

Changing encoder semantics, update scheduling or state interpretation needs a
versioned profile/state transition and a fresh evaluator. The present local-update
rule freezes those bundle fields and permits only neural kernel/head changes.
The followup gives each representation a distinct initial profile. It does not
mislabel a profile migration as a local learned-weight successor. Neither the
papers nor these finite synthetic observations establish RSI or a Cell accuracy
advantage over an equivalent flat computation.
