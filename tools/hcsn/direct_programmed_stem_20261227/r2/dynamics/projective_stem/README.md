# Projective event stem

This stage accepts raw action/observation histories and updates belief inside the model. Event, prediction, cost and finite-policy weights are authored on the CPU without examples, fitting, backpropagation or optimization. GPU execution is forward evaluation only. The qualified scope is a supplied-law event estimator and finite budget controller; broader foundation-model capability remains unproved.

## Artifact and input contract

The retained research directory is `research/hcsn_direct_programmed_20261227/r2/dynamics/projective_stem/`. Its numeric artifact is `weights_v2/`, identity `671fec53f614a9bfbfe12b99e282b7208db0b7a36af0bbfc532fa1d8263982c4`. The physical identity is inherited from the frozen event skill: `d4d53c80750fde8bce43fdd0290d9fd72b771b3f3becd7d3e9700040c1db53a0`.

Each raw event contains six **signed int64 Q24** coordinates: action, observation, duration, power, resource and episode budget. The two indices are exactly zero or `2**24`. Actions are `hold, emit`; observations are `quiet, active`. The accepted duration/power/resource triples are:

| Action | Duration Q24 | Power Q24 | Resource Q24 |
| --- | ---: | ---: | ---: |
| hold | 6710886 | 0 | 0 |
| emit | 13421773 | 83886080 | 50667192 |

The physical law uses its existing nominal action durations 0.4 and 0.8. The raw Q24 duration verifies the fixed cost-coordinate profile. Arbitrary physical rates or durations are not inferred.

Budgets lie in `[0,8]`, batch size in `[1,64]`, and each stream has at most 64 events. The planning horizon after an event is `min(3,64-event_count)`. `price_profile` selects the fixed coefficient set `[0,.05,.002,.1]` or `[0,.2,.1,.4]`, ordered as intercept/time/energy/resource. A `0→1→0` sequence applies the edit and exact price rollback while retaining physical belief and past cost. `profile_epoch` describes these local switches, separately from server publication generation.

Unknown profiles and mismatched observed duration/power/resource are rejected. The earlier v2 provider can retain some profile mismatches; this restricted runtime does not claim compatibility with that whole input domain.

## API

The research scripts use a dedicated process. Add this source directory to `PYTHONPATH`, then:

```python
from projective_model import load_model

model = load_model(weights_dir, "cuda", expected_identity=qualified_identity)
state = model.start([2**23], [8 * 2**24], scope="cell-episode")
raw = [[[0, 0, 6710886, 0, 0, 8 * 2**24]]]
result = model(raw, [[0]], state, scan="associative")
snapshot = model.snapshot(result["state"])
restored = model.restore(snapshot, scope="cell-episode")
```

Only the initial prior is supplied at stream creation. `forward` has no posterior or precomputed-feature input. Outputs include posterior, nine budget features, Q24 features, selected action (`0=stop,1=hold,2=emit`), exact spent ledger, feasibility, horizon, profile epoch and next state. `scan="sequential"` provides the independent evaluation order.

CPU state arrays have immutable bytes owners. Restore checks exact fields, finite normalized probabilities, numeric identity, scope and bounded counters. Scope identifies a caller-owned stream; server authentication, authorization and concurrent journal fencing are external responsibilities. A trusted inference process owns the Torch module; `verify_weight_identity()` checks its buffers against the immutable artifact.

`dense_adapter.py` composes the same raw-history core with a full original dense parent. Modes `compact`, `lane` and `full` isolate the core, input-projection/readout path, and complete original dense body. No external posterior is inserted by the evaluator.

## Construction and numerical scope

CPU construction writes `F[a,o]=T[a] diag(E[:,o])`. Runtime applies `z←zF` and normalizes. Positive 2×2 matrix products support an associative prefix scan. Finite conditional policies include stop; horizons 0..3 have 1, 3, 19 and 723 policies. Each policy has an alpha vector and exact maximum additional cost over observation branches.

All fixed action costs have exact dyadic denominators dividing `2**56`. Integer budget comparison is safe because `(64+3)*max_cost_units = 8535654362809944864 < 2**63-1`. These profile and length restrictions are part of the proof. An already overspent observed history selects stop as recovery without calling that history feasible.

The artifact has 11,616 FP64 and 17,362 int64 slots, including rectangular padding. Valid policy alpha rows contain 2,984 FP64 entries. These are explicitly programmed coefficients, not learned language knowledge.

## Reproduction and evidence

```bash
python compile_projective.py --provider-repo /matching/provider-checkout --output /new/weights
python make_cases.py --weights /new/weights --original-fixture /path/to/dense/fixture.json --output /new/cases.json
```

The provider source hashes must match the retained artifact provenance. The compiler imports no Torch. `run_campaign.py --help` lists all GPU/interpreter/native-reference/parent/readout paths. `LAUNCH_DECLARATION.json` and `campaign_v2/EXECUTION.json` retain the actual commands, bounded timeouts, return codes and logs. `qualify_compact.py` compares independent scalar Bayes, rational Bellman, sequential/associative scans, cold process continuation and actual HIA native feedback. `qualify_dense_projective.py` runs the same raw histories through all three original dense parents.

The native HIA binding is `8ab3564fba24848d5dbf55d065f997ab28c4d336a00538c247221a567aec65b6`. The earlier Safe Core lowering gap for `int.mul.checked` remains open; the complete budget module is not a native HIA program.

The initial collector completed all four children successfully but used display label `0.1B` as directory `0p1B`. The failed collector and receipt are retained under `repairs/`. The fixed collector uses an explicit mapping. `seal_results.py` verified completed protocols, sources, array hashes and zero exits, then wrote the aggregate without rerunning inference or changing weights.

`analyze_memory.py` reproduces the physical-belief reset baseline from retained GPU outputs. It preserves the cost ledger and reports conditional analytic losses on forced histories, not real-world closed-loop returns.

## Results and limitations

The compact GPU module passes 1,888 events; scalar posterior error is at most `4.44e-16`, policy-value error `1.11e-15`, and tested Q24 features/actions, budget feasibility and integer ledger have zero disagreements. Native HIA matches its independent integer oracle in all 1,888 updates. Its largest accumulated FP64 deviation is `3.2912019965e-7`; this finite test is not an all-history bound.

Each original dense size passes 1,120 raw-history events with zero tested action disagreements. The dense protected-lane construction mathematically gives the residual body zero task-semantic contribution. Removing the body preserves quality. Maximum dense reconstruction drift is 64, 104 and 124 Q24 units for 0.1B, 0.5B and 1B, so these are approximate numeric profiles rather than canonical Q24 identity.

The demonstrated benefit is persistent event estimation and bounded control from directly authored weights. Broad knowledge/language, unknown world-law acquisition, production Cell integration of this new module, useful dense-body coupling and scaling gains remain unclosed goals. See the Chinese report and complete machine-readable results for numerical evidence and scope.
