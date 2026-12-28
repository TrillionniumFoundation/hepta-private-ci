# Native learned head, evaluated rule migration, and original consumer

This package connects the previously qualified five-parameter native HIA learner
to the original research population's explicit policy migration, joint model
adoption, and subsequent `SemanticComponent` consumption. It keeps the prior
research snapshot outside the main checkout and does not replace main's newer
Rust interfaces. All original dependencies are pinned to exact Git objects.

## Execution and evidence boundary

The runner reconstructs 256 MEM observations from the original owner journal,
reexecutes the unchanged 2,048-step native learner, and requires its entire
compressed training trace and final parameters to equal the frozen result.
Score, plasticity delta, and bounded parameter addition run in previously
qualified Linux x86-64 HIA machine artifacts. This is an engineering reproduction
of the existing task, not another independent learning experiment or fresh build.
The original PRED producer separately reproduces its 410-parameter candidate.

The native MEM candidate is first refused under the old learning rule. A separate
policy evaluator accepts its exact implementation/configuration contract. That
decision preserves model identities and does not adopt parameters. Another
full-cohort decision then adopts MEM and PRED together through the original
owner. Both transitions explicitly reset the snapshot-bound eligibility trace,
preserving its monotone cursor. Exact acknowledgment replay executes neither
transition hook again. Denied policy, missing model decision, and stale cohort
requests must leave the database logically unchanged.

Phase 151 retains the earlier goal-head qualification. The earlier complete
phase-2 joint panel is reused only to check the changed cohort's finite behavior.
The flat head in this engineering check uses copied native parameters; it is a
flat arithmetic comparison, not an independently fitted algorithm baseline.
No new confidence claim is made from either inspected panel.

After adoption, fixed phase 1701 supplies sixteen new consumer cases. An actual
child exits with code 74 after its first committed case and before an ordinary
reply. Later children reopen the same owner, read back the committed case,
continue serving, and finally replay every case with zero new intents and zero
native feedback calls. All observed correctness numbers are descriptive.

## The raw versus Q24 input boundary

The prior native head confirmation used represented inputs, while the original
semantic provider accepts binary64 cues. Its encoder is preserved. Let
`x_q = RNE(Q*x)/Q`, with exact bias 1 and `Q=2^24`. For the four cue coordinates,

`|theta·x - theta·x_q| <= sum_j |theta_j|/(2Q)`.

The real sigmoid is 1/4-Lipschitz, so its probability discrepancy is at most
one quarter of that bound. A represented logit margin strictly larger than the
logit bound preserves its binary decision. The runner records the analytic bound,
actual discrepancies, and all decisions on the retained head panel; ordinary
floating-point reduction is checked with a `1e-12` numerical allowance. This is
not a general floating-point proof. Original hosted serving is compared with the
restored hosted model's probabilities at every new case.

## Reproduce

Use a checkout of research commit
`f63b4febf734fef99fd8b29e337b3e0ca1fe74a0` and the 51 original Python source files
from `b98332e42a15986c576b7adbdaf6bd53a10c4d65` in an upstream root containing
`scripts/hepta_cells` and `scripts/hepta_pred1`. NumPy and Linux x86-64 are required.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B qualification/cell-native-policy-consumer/run.py \
  --research-root /absolute/f63b4feb-checkout \
  --upstream-source /absolute/b98332e-source \
  --source-commit <exact-published-40-character-commit> \
  --output /absolute/new-native-policy-consumer-result
```

The output directory must be new. The runner retains source snapshots, exact
input manifests, reconstructed observations, native training records, model and
policy receipts, child process logs, feedback records, and the original SQLite
database. Failures remain in their own output directory; a changed implementation
must use another directory.

Before publication, `--development` permits an uncommitted package snapshot and
uses phase 1700. Formal engineering execution requires every package byte to
equal the specified published commit and uses the separate fixed phase 1701.
The published status itself must be checked externally; local Git identity alone
does not attest remote availability. Neither phase is an efficacy experiment.

Policy ownership, SQLite transactions, evaluator callbacks, sigmoid calculation,
and original semantic/GRU inference remain hosted Python/NumPy. The evaluator and
callbacks share a trusted host; hashes bind consistency rather than independent
authority. Cell step charges do not represent a complete search/evaluation cost
ledger. No external action, main production activation, recurrent native training,
architecture superiority, independent multi-generation efficacy, or RSI follows
from this finite integration.
