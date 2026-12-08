# Frozen endpoint evaluation for sampled NDU training

This is a separate source snapshot. It preserves every file from the corrected
training source and adds the actual endpoint registry, execution, collection,
statistical analysis and gradient diagnostics required by the original pilot
plan. It does not change the 32 training runs, select an early checkpoint, or
turn development results into an automatic promotion decision.

## Identities and current verification scope

The evaluation `source/SOURCE_MANIFEST.json` SHA-256 is:

```
b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8
```

Its 95 declared files plus the manifest itself total 96 files. All 85 files
declared by the training manifest
`c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55`
are unchanged. That exact manifest is retained as
`TRAINING_SOURCE_MANIFEST.json`. Nine new Python modules provide this extension.
The original training protocol SHA-256 is
`511b5c1976fa0bd0eb1a992d970176028b39db74a79b9f3ef11d740c28eceefd`;
the additional evaluation declaration SHA-256 is
`2eaa5659b07ed284b37617eb522fac105e5cf6c0e7edbafb7d5444da3a454678`.

Before sealing, the nine files were run through Ruff and the repository's
`just fmt` in a fresh complete checkout. All formatter commands exited zero,
all nine Python ASTs remained unchanged, and no unrelated paths changed.
Local static checks verified the inherited file hashes, every Python AST and
the complete unique evaluation populations. These checks do not constitute
the actual 248-request runtime qualification. Its outcome belongs in a
separate same-source/runtime receipt, which every formal execution requires.

## Complete populations

| Stage | Population | Actual requests |
| --- | --- | ---: |
| Worker qualification | Four original imports; 49 fixed schedules; separate dispatch and gradient checks | 248 |
| SELECTION | 36 models × 8 sources × 2 draws × 49 fixed schedules | 28,224 |
| DEV | 36 models × 16 sources × 4 draws × 5 budgets × 4 policies | 46,080 |
| GRADIENT | 36 frozen snapshots × 16 batches × 5 budgets | 2,880 |

The 36 models are the original four sampled imports plus every final checkpoint
from the complete 32-update training population. The model registry rejects
missing, duplicate, failed, partial, differently sourced or differently bound
training endpoints. It verifies the complete update chain, exact checkpoint
bytes, tensors, optimizer identity, history and frozen critics before exporting
smaller model-only evaluation packets. Full training archives remain separate.

Evaluation uses the same CPU float64, single-thread runtime identity as its
qualified execution and training. Read-only collection and analysis can run in
a different environment; both identities are then recorded. Collection does
not execute a model or replace any request. All source files remain immutable.

## Independent runtime qualification

Run from the evaluation `source/` directory with the original verified ancestor
cache described in the training README:

```bash
python -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_evaluation_qualification_v3 \
  --checkpoint-manifest /absolute/ancestor-cache/CHECKPOINTS.json \
  --source-manifest /absolute/evaluation/source/SOURCE_MANIFEST.json \
  --source-sha256 b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8 \
  --output /absolute/new-evaluation-qualification
```

The entry first executes six statistical contract tests. Their synthetic data
check complete-population selection, failure retention, weighting, binding and
paired source bootstrap arithmetic; they are not model results. It then loads
all four real ancestors, exports and safely reloads model packets, and runs
196 actual fixed-schedule requests, 32 dispatch requests and 20 actual gradient
requests in a separate qualification namespace.

The same collectors used by formal work recheck the actual qualification
trajectories, audit-close settlements, four media files, sampled-core traces
and their SHA-256 identities. The gradient collector independently reconstructs
the core Gram matrices from the saved raw gradient tensors. Qualification does
not add draws to replace a failed request. It reports failure rather than
claiming a partial population passed.

## Freeze all training endpoints into a registry

Create a JSON collection descriptor with schema
`hepta.sampled-service-training-shard-collection.v3`, the exact training
qualification `RESULTS.json` byte hash, and a `shards` list. Each shard descriptor
contains `root`, `results_sha256` and `plan_sha256`. Order the list so its complete
runs concatenate to the original `all_runs()` order. Completion timestamps do
not determine this scientific order.

```json
{
  "schema": "hepta.sampled-service-training-shard-collection.v3",
  "qualification_sha256": "SHA256_OF_COMPLETE_TRAINING_QUALIFICATION_RESULTS",
  "shards": [
    {
      "root": "/absolute/first-complete-training-shard",
      "results_sha256": "SHA256_OF_SHARD_RESULTS",
      "plan_sha256": "SHA256_OF_SHARD_PLAN"
    }
  ]
}
```

This illustrative descriptor is incomplete until all 32 runs are present. Pin
the completed JSON bytes, then run:

```bash
python -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_registry_v3 \
  --checkpoint-manifest /absolute/ancestor-cache/CHECKPOINTS.json \
  --training-shards /absolute/TRAINING_COLLECTION.json \
  --training-shards-sha256 SHA256_OF_TRAINING_COLLECTION \
  --source-manifest /absolute/evaluation/source/SOURCE_MANIFEST.json \
  --source-sha256 b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8 \
  --output /absolute/new-model-registry
```

Freeze the returned `MODEL_REGISTRY.json` byte hash before consuming SELECTION
or DEV. Model packets are verified at every load. A qualification-only registry
of four initial models cannot be admitted as the formal 36-model registry.

## Actual SELECTION and DEV

The worker accepts a preassigned contiguous case interval `[start, stop)`.
Intervals must cover the complete role in order, without overlap or replacement.
Within each source/draw/budget block, model/policy execution order is a fixed
hash permutation. Runtime seeds omit model, policy and candidate, so comparisons
share base innovations while allowing different realized paths.

```bash
python -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_evaluation_v3 \
  --registry /absolute/model-registry/MODEL_REGISTRY.json \
  --registry-sha256 SHA256_OF_MODEL_REGISTRY \
  --source-manifest /absolute/evaluation/source/SOURCE_MANIFEST.json \
  --source-sha256 b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8 \
  --qualification /absolute/evaluation-qualification/RESULTS.json \
  --qualification-sha256 SHA256_OF_EVALUATION_QUALIFICATION_RESULTS \
  --role SELECTION --start 0 --stop 500 \
  --output /absolute/new-selection-shard
```

The example is one shard, not a completed role. The 49 static candidates all
execute at 190 credits. For each lower budget, SELECTION filters candidates by
their registered required credits, then chooses the smallest sample service
exponential moment; ties use the original candidate order. Candidate counts at
65/90/115/140/190 credits are 1/5/23/46/49. Every candidate statistic is retained,
including failures. This is a fixed-path lower-budget counterfactual selection;
DEV executes each selected schedule at its actual budget.

Make a collection descriptor containing ordered shard roots and the byte hash
of each `RESULTS.json`:

```json
{
  "schema": "hepta.sampled-service-evaluation-shard-collection.v3",
  "shards": [
    {"root": "/absolute/selection-shard", "results_sha256": "SHA256_OF_RESULTS"}
  ]
}
```

The collection must cover the whole role. Pin its bytes and invoke
`sampled_training_analysis_entry_v3` with `--collection`,
`--collection-sha256`, `--registry`, `--registry-sha256`, `--source-manifest`,
`--source-sha256`, `--role SELECTION` and a new `--output` directory. It writes
all `COLLECTED_ROWS.json`, the frozen `SELECTION.json` and an execution receipt.

DEV uses the same execution command with `--role DEV`, its assigned interval,
`--selection /absolute/selection-analysis/SELECTION.json` and
`--selection-sha256 SHA256_OF_SELECTION`. Its four policies are actual
categorical dynamic control, greedy control, that model's selected fixed
schedule and STOP. The same selected schedule is used for service and physical
net reporting. DEV cannot reselect the schedule using its own outcomes.

After all 46,080 requests, call the same analysis entry with `--role DEV`, the
complete DEV collection, and the pinned selection receipt. The primary CE takes
one logarithm of the equal-budget population exponential moment. It does not
average the five budget-specific CEs. Secondary reporting uses actual net return
including the audit-close cost on the identical population. Bootstrap intervals
use 2,000 shared resamples of the complete 16-source clusters; all draws, budgets,
models and policies within each source stay together. These are nominal
development intervals, with no multiplicity, training-seed or hardware-dependence
coverage claim and no automatic promotion.

## Actual frozen-snapshot gradient diagnostics

Run `sampled_training_gradient_v3` with the same registry, source and evaluation
qualification arguments, a new `--output`, and optional repeated `--model-id`
arguments assigning complete snapshots. Each formal snapshot always executes
all 16 five-budget batches. The supplied model IDs are filtered in the registry's
fixed order; the final collection must contain all 36 exactly once.

For each batch, the runtime first produces actual media and sealed trajectories.
Replay then reconstructs one complete differentiable graph. Three functional
backward passes produce risk-score, text-RB risk and the complete anchor
gradients. Full common-scalar gradients are obtained by adding 0.05 times the
anchor gradient. No clipping or optimizer step occurs. The snapshot's completed
training history mean is frozen for all diagnostic batches; it is never updated
using diagnostic outcomes. Initial imports use the original zero history.

The primary comparison concerns risk-only empirical gradient dispersion. The
full risk-plus-anchor scalar is a supplement. For actor-risk or anchor-only
trained snapshots, that supplement remains a diagnostic common scalar and is
not described as the snapshot's registered blockwise update field. Four groups
are reported: actor, core, emissions and other generator parameters. Missing
autograd gradients are zero only in that fixed vector space; unused parameter
names are retained. One failed batch makes the complete snapshot's dispersion
unavailable. No variance is computed from only successful batches.

Collect all gradient shard descriptors in registry order, using schema
`hepta.sampled-service-gradient-shard-collection.v3` and the same
`{root, results_sha256}` shape. Invoke
`sampled_training_gradient_collection_v3` with `--collection`,
`--collection-sha256`, `--registry`, `--registry-sha256`, `--source-manifest`,
`--source-sha256` and a new `--output`. It requires exactly 36 snapshots and
2,880 actual requests, checks the full media/trace/cost records, and independently
reconstructs core Gram matrices from saved raw tensors. Other parameter groups
retain source-bound complete Gram matrices; their full raw vectors were not
exported and are not claimed to have been reconstructed. Reported `ddof=1`
dispersion is empirical; it does not prove a population variance ordering or an
L2 theorem.

## Retention and publication limits

All actual outputs, receipts and failed attempts belong in the retained result
archive. A result bundle must never discard missing or failed cells to make a
denominator match. Returned episode failures remain in SELECTION/DEV utility
and cost statistics. Preflight/transport failures without a returned episode
produce an explicit incomplete population; their return is not invented.

These are small restoration experiments with a frozen external observer. A
successful qualification establishes execution, identity and gradient plumbing.
Only the complete held-out population can assess this pilot's task behavior.
Neither result qualifies a natural semantic observer, a foundation model,
unbounded horizon, physical-time risk gradient or global optimal policy.

## Recorded execution status

The [qualification and training evidence](../evidence/qualification_training_v1/README.md)
records the actual successful same-source/runtime qualifications and the complete
32-run training population. Scientific source bytes are unchanged. Held-out
SELECTION/DEV and complete gradient diagnostics are reported only when their
separate complete-population results are available.
