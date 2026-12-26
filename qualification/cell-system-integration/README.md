# Actual producer, cohort and native-state integration

This bounded qualification connects the existing Python `CellOwner` at
`b98332e42a15986c576b7adbdaf6bd53a10c4d65` to reproduced complementary MEM/PRED
candidates, atomic joint adoption, and actual HIA native supervised feedback.
It is an integration experiment, not production activation or an RSI claim.

## Fixed inputs and decision

The selected model is fixed before confirmation: `constant_mode`, seed `27011`,
length `8` from the complementarity protocol at
`0882ee8621f386cc7ce9dad8c63872af956b6c46`. Its frozen model manifest SHA-256 is
`703533f3556f5cee992f180fd37ff6014ca3088ea248a6a2fda51c547c5a8ba1`.
No replacement seed, task or model is permitted if this candidate fails.

The actual reproduced candidate must agree with all retained confirmation
metrics. The runner independently recalculates both paired Hoeffding bounds:
joint accuracy at least 0.8; lower bound over MEM erasure and PRED state reset
strictly greater than 0.1; flat probability difference at most `1e-12`; no
candidate-order discrepancy. This reuses the candidate's published confirmation
for engineering adoption. It is not a second independent scientific sample.

## One original ownership path

1. Create a frozen seven-responsibility population with two plastic cells.
   PERC is a numeric identity head, MEM a goal classifier, PRED an
   action-conditioned GRU. CTRL is an actual probability dot product, VERIFY a
   finite rule checker, ACT a pure synthetic action emitter, and LEARN a
   candidate-only tool wrapper invoking the existing real producers.
2. Retain all 256 PERC and 256 MEM observations plus 2,048 PRED observations
   through original owner steps. The 256 temporal episodes occupy 32 partitions,
   eight episodes each, with explicit original resets between episodes. The
   original 1,024-intent/128-checkpoint per-partition caps remain unchanged.
3. Reconstruct every training input from applied, unconsumed SQLite intents,
   exact generation/cursor boundaries and the creation-bound teacher view.
   Compare reconstructed array digests with the fixed data; retain every row's
   original receipt reference. A missing-row backup must be refused.
4. Run the original MEM head producer and PRED GRU/BPTT/Adam producer again from
   those reconstructed inputs. Both complete identities must equal the frozen
   candidates. LEARN can propose artifacts; it cannot accept them.
5. Evaluate the complete candidate composition, bind the whole cohort and native
   credit semantics into a proposal, then adopt both models and explicitly reset
   the nonzero predecessor eligibility trace in one owner transaction.
6. Start fresh processes to consume the accepted cohort, generate pure synthetic
   actions and record HIA feedback. All dependent consumer stages require the
   same accepted snapshot. A model change between stages therefore prevents
   continuation with mixed versions. Exact old receipts remain observable.

The actual native-score identity, native-state identity, ordered five features,
probability convention and decay are part of the registered graph digest and
thus of its accepted snapshot. Each feedback request also binds the exact
original model/verification receipts and expected native state digest/cursor.

## HIA feedback means a specific supervised derivative

The first four coordinates are the retained numeric cue; the fifth is a constant
bias. For the two-class MEM head, `z = logit1 - logit0` and `p = sigmoid(z)`.
After the action has been chosen from actual inference receipts, the exogenous
synthetic teacher reveals goal label `y`. The raw local derivative is
`(y-p) * [cue0, cue1, cue2, cue3, 1]` for the log likelihood with respect to this
linear logit-difference parameterization.

Probability uses RNE Q24 clamped to `[1,Q-1]`, with its actual difference from
the floating probability recorded. This avoids the native kernel's unsupported
zero-probability outcome. It is supervised feedback, not a claim that the label
was sampled from this policy. The score kernel itself does not compute softmax.

The native state transition uses decay `1/4` and radius `4`. Projection can bias
a score; see the separate local-credit counterexample. This experiment persists
the resulting trace, but does not use it to train a new parameter version or
claim useful global delayed credit. See `STABILITY.md` for the conditional
stability derivation and its actual native expansion counterexample at decay
`3/4`.

## Frozen execution and recovery checks

The formal run requires all integration and direct dependency bytes to equal a
committed Git revision. All 16 serving episodes are generated at independent
phase `3`, after that freeze. They are engineering cases, not a statistical
extension of the confirmation study. Development uses phase `93`.

The first fresh process serves episodes 0–7. The next process replays episode 0
and serves 8–15. A third process replays all 16. Every receipt and final native
state must match, with zero new intents or native computations on the final
replay. Durable sequence inference must also match restored batched models to
`1e-12`. The separate joint-owner qualification retains abrupt exits and
concurrent-writer cases; these integration restarts are clean new processes.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  qualification/cell-system-integration/run.py \
  --source-root /path/to/b983/scripts \
  --confirmation-root /path/to/complementarity-confirmation-001 \
  --score-root /path/to/hia-local-credit-run-01 \
  --output /path/to/new/integration-run
```

Host callbacks, encoder code, SQLite storage and evaluator remain trusted. The
native kernels are finite arithmetic components inside a Python orchestration
path. No external business action is executed. Seven invoked responsibilities
do not mean seven learned competencies, biological optimality, an improved
learning algorithm, architecture superiority or general recursive improvement.
