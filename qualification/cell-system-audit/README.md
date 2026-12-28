# Hepta Cell system: current source audit and research integration

Audit date: 2026-12-14, America/New_York.

## Fixed source and actual coverage

The baseline is main commit `7f467abbd6d64bf4c939010d2f0863499f3fd09c`,
tree `c1a92fcea5de36ea6e9cfb6a424f285c4981d42f`. The current research continuation
is reviewed separately at `f63b4febf734fef99fd8b29e337b3e0ca1fe74a0`.
New work in this directory is based on current main, preserving its more recent
runtime, shared-feature, bundle-compatibility and learning-iteration changes.

[INVENTORY.json](INVENTORY.json) records the complete baseline tree and every
registered module implementation map. Reproduce it with:

```sh
python3 qualification/cell-system-audit/inventory.py \
  --revision 7f467abbd6d64bf4c939010d2f0863499f3fd09c
```

| Checked object | Observed result |
| --- | ---: |
| Tracked paths | 12,578 |
| Direct `codex-rs/hepta-*` crates | 49 |
| Rust paths in those crates | 1,481 |
| Registered modules and implementation maps | 40 each |
| Cargo bindings | 51 |
| Mapped operations / distinct source paths | 376 / 205 |
| Missing mapped source paths, roots or Cargo manifests | 0 |

The complete-tree inventory is a structural check. Focused implementation review
covers cells, model binding, learning, evaluation, durable ownership and Agentd
composition; this is not a claim that every line or every historical branch has
been deeply reviewed or executed.

The development documentation verifier returned `PASS_HEPTA_DEVELOPMENT_DOCS_V8`
for this baseline. It reports 205 contracts, 58 protocols, 67 data domains and
91 work packages. These are documentation counts, not deployed-capability scores.
The three canonical registry projections agree. The implementation-map
production flag belongs to a separately reviewed execution claim, so its values
for `objective.compiler` and `cognitive.store` are not directly interchangeable
with the registry's product-composition field. The inventory checks each chain
independently and preserves the cross-chain differences. One stale
`cognitive.store` interpretation string has been corrected without changing any
production flag. [The status and CI review](STATUS_AND_CI_REVIEW.md) gives the
definitions, generator behavior and exact-source evidence.

The baseline's recorded GitHub CI contains 46 successful, 24 failed, 19 cancelled
and 6 skipped checks. Four scoped native shards passed, including the actual
cognitive-store product writer test; the overall Blocking CI and Postmerge CI
did not pass. These counts include aggregate/platform duplicates, not independent
experiments. Historical CI is not a new test of this research branch.
The [root-failure analysis](CI_FAILURE_ANALYSIS.md) follows five selected failed
checks and two cancelled Bazel shards into their logs and pinned source. It
distinguishes actual source/test diagnostics, an opt-in lint's nonblocking scope,
remote-fixture boundary errors, cache/budget evidence and unavailable root-cause
logs. None of those execution failures is marked fixed by reading its evidence.

## Three classifications and two source lines

The research execution responsibilities are PERC, MEM, PRED, CTRL, VERIFY, ACT
and LEARN. Main's `CellRoleV1` has eleven finer semantic roles. HNMF's seven
populations organize memory internally. Their counts are not interchangeable.

The research continuation already contains a 410-parameter action-conditioned
GRU experiment, Python-owner joint adoption, policy versions, actual successor
consumption and native HIA head learning. Some of its aggregate audit prose
predates those results. Conversely, current main has newer compatibility and
learning coordination types absent from that research branch. Integrating the
research mechanisms must preserve those main changes.

The source audit supports continuing a shared-stem, stateful, locally adaptable
Cell system. Neither seven role names, finite recovery tests nor the retained
synthetic learning results establish recursive self-improvement. Existing
same-kernel flat controls remain essential: they produced identical decisions
to the modular controls in the retained complementarity studies.

New research packages are independently scoped and must retain their exact
source, protocol, inputs, execution and failure evidence. Their result reports
distinguish new execution from historical evidence readback.

## Detailed audit and newly executed qualifications

- [Chinese audit and conclusions](AUDIT.zh-CN.md)
- [Source and integration review](CODE_REVIEW.zh-CN.md)
- [Neuroscience review](NEUROSCIENCE.zh-CN.md) and [primary sources](SOURCES.md)
- [Role-specific development dependencies](DEVELOPMENT_PLAN.zh-CN.md)
- [Mathematical assumptions and bounds](MATHEMATICAL_CONTRACTS.md)
- [Independent source and retained-evidence review](INDEPENDENT_REVIEW.md)
- [Historical archive integrity readback](HISTORICAL_EVIDENCE_READBACK.json)
- [Current compute-provider attempts](RUNTIME_ATTEMPTS.json)

| New execution | Observed result | Scope |
| --- | --- | --- |
| [Coupled-credit reference](../cell-coupled-credit/RESULTS.md) | 1,152 rows; 2,304 exact gradient coordinates; diagonal approximations cause 248/120 loss increases | Known-answer derivative qualification |
| [Fresh native HIA inference](../cell-hia-native-inference/RESULTS.md) | 397 numerical cases + 4,096 retained rows; 8,986 actual native calls | Bounded numerical semantics and old-data engineering regression |
| [Native learner and original consumer](../cell-native-policy-consumer/RESULTS.md) | 2,048 reproduced learning steps; separate rule/model decisions; 16 new consumer cases; actual postcommit exit and recovery | Trusted original research owner, hosted inference, no efficacy/RSI inference |
| [Native coupled recurrence](../cell-hia-coupled-credit/RESULTS.md) | 384 trajectories; 12,984 actual calls; all 38,016 coordinate errors inside the declared bound | State and full sensitivity arithmetic; smooth-reference derivative, no optimizer yet |
| [Explicit native execution migration](../cell-native-execution-migration/RESULTS.md) | 35 native calls; 7 unchanged-database refusals; real postcommit exit/recovery; zero native replay calls | Original research owner consumes actual HIA forward; fixed parameters, hosted sigmoid/PRED/transactions |

The native execution migration was independently reviewed, published at
`9cd9d7fb025ac89fd32208e0b8a2c021badc40ae`, and then passed its first formal
phase-1801 run. This joins the previously separate native-forward and
accepted-successor paths; it does not add a learning generation.

These increments were published as source/protocol freezes before the full runs.
They do not activate the main production runtime or merge the historical research
branch into main. The result packages retain development failures and identify
old reusable inputs rather than counting them as independent new observations.
