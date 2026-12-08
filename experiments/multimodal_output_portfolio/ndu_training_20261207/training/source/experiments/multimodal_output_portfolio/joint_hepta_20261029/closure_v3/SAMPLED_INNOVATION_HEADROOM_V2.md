# Sampled innovation headroom, revision 2: include the cost of choosing to draft

This revision adds whole-episode controls to the earlier conditional-branch
design. It is specified after the independent 160-request engineering
qualification and before opening any formal TRAIN, TRAIN_STATIC or CAL sample.
The earlier 15,360-request design, executed qualification source and evidence
remain unchanged. The executable formal runner still requires its own source
freeze and admission; the qualification worker intentionally refuses formal
TRAIN/CAL roles.

The question is still whether an observable realized sampled state helps select
the next computation. A positive conditional answer after buying `shared` does
not show that the prefix itself was worth buying. The new controls test that
distinction with actual outputs and full measured costs.

## Complete population and controls

| Role | Per-ancestor population | Ancestors | Actual requests |
| --- | --- | ---: | ---: |
| TRAIN conditional branches | 32 sources × 4 prefix draws × 4 future draws × 5 suffixes | 4 | 10,240 |
| TRAIN_STATIC schedule selection | 32 independent sources × 4 draws × 41 complete schedules | 4 | 20,992 |
| CAL conditional branches | 16 new sources × 4 prefix draws × 4 future draws × 5 suffixes | 4 | 5,120 |
| CAL whole-episode controls | Same CAL sources/draws × STOP0 and frozen strong fixed | 4 | 2,048 |
| **Total** | | | **38,400** |

Every successful request delivers and reopens four files; the upper bound is
153,600 successful media files. Every requested conditional branch executes and
charges its shared prefix once. The added whole-episode policies execute their
own complete schedules and pay their own actual costs. Nothing is charged by
subtracting one branch from another. Offline reconstruction, head fitting,
verification and seals additionally enter the whole-process receipt.

All four original ancestors remain: Hepta/ordinary × seeds 17/29, width 32, with
the explicit frozen mean-parameter-to-sampled-law transfer. No generator is
trained, and no ancestor is selected from qualification returns. Budget 140,
horizon 2, gamma 2 and `logical_zero` policy clock features remain fixed. Real
CPU and wall time remain measured and priced.

The complete open-loop candidate set has **41** schedules: the empty continuation
(STOP0), six one-action schedules, and 34 two-action schedules, followed by STOP.
It includes any ordering of shared/image/audio/video/text/verify that preserves
the completion reserve. shared→shared is unaffordable, and consecutive verify
on unchanged content is illegal. Schedules are listed explicitly in
`SAMPLED_INNOVATION_HEADROOM_PROTOCOL_V2.json`; the set is not shortened using
qualification or CAL outcomes. It includes schedules that omit `shared`.

For each ancestor, select exactly one global fixed schedule using the
TRAIN_STATIC mean of `exp(-2 * net_with_audit_close)`. Resolve ties in the listed
canonical order. Freeze those four choices before CAL. Independently freeze the
best of the five conditional suffixes on TRAIN. These are different baseline
definitions and retain different names in all tables.

## Public predictors and data separation

The conditional branch population and its seed allocation are inherited from
the original design. TRAIN_STATIC uses a separate task namespace and random
streams. CAL controls use the same public CAL contexts and corresponding named
prefix/future/emission seeds as the branches. For a control without a shared
prefix, the first-content stream is still the first-content stream; it does not
impose a `shared` action. STOP0 consumes neither core stream.

The innovation and input/history predictors use the matched 12,120-dimensional
public layouts qualified on the original width-32 models. Source IDs, role
namespaces, draw indices, raw noise, seed values, future states and private
targets are excluded from the feature coordinates. The input/history view hides
all sampled-state descendants, including feedback, and retains current logical
ledger/action-history metadata. The qualification showed identical input/history
features across different prefix draws, while innovation features differed.

Fit a five-output float64 linear ridge head for each view and ancestor using
TRAIN alone. Use coordinate population mean/standard deviation fitted on TRAIN,
replace zero standard deviations by one, use an unpenalized intercept, and fix
ridge at `1e-3` for the objective mean squared error plus ridge times squared
weight norm. Labels are four-future averages of `exp(-2 * net_with_audit_close)`.
There is no clipping or hyperparameter search. An affine predictor can produce
negative values; report their count/range and leave the declared ranking rule
unchanged. Predicted values are never logged to manufacture a CE. All reported
CEs are calculated from the actual retained returns.

Freeze feature-source identities, all coefficients and normalizers, all fixed
choices, seed allocations and execution order before CAL. The predictor routine
accepts only its frozen coefficients and explicitly selected public feature
vector. It does not accept the row's terminal label or audit source identifier.
CAL is mechanism development, not the later policy confirmation set.

All admitted failures remain in risk moments and denominators. A missing
predecision state cannot be replaced with a successful sibling's features. If
that prevents identifying a table-selected public-policy functional, do not
publish a conditional-success estimate; report the affected whole comparison
unavailable while retaining its complete population and failure statistics.

## Order and prespecified analysis

TRAIN and TRAIN_STATIC run before CAL. Within each source/draw block, interleave
ancestors and schedules using the frozen order seeds. CAL blocks contain four
ancestors × (five conditional branches + two complete global controls), shuffled
together for the same source/prefix/future tuple. This limits simple time-order
confounding; it does not prove that physical resource costs are independent.

Report every ancestor and every negative result. Primary conditional contrasts
are innovation versus input/history, and each versus its frozen conditional
fixed suffix. Whole-episode controls compare the same table-selected public
choices against actually executed STOP0 and the global strong fixed schedule.
Report utility, service charges, CPU/wall costs, audit-close overhead, the main
audit-close-inclusive CE, narrower delivery-meter CE and service-only CE.

Use 2,000 paired source-block bootstrap replicates, retaining all prefix/future
draws, choices and failures in each sampled block. The intervals are nominal
under the declared source-resampling convention. There is no familywise or
arbitrary physical-dependence coverage claim. Do not bootstrap individual
branches as though their common prefix or shared future noise were independent.

The private cross-future selector is retained only as a labeled diagnostic:
select on future draws 0/1 and evaluate on 2/3, then reverse. It is target-aware,
not deployable and not a proven upper bound. Never choose and evaluate its
action using the same future sample and call the result achievable control.

## What success would and would not justify

Useful prediction beyond the input/history view would identify an opportunity
created by observing the realized sampled state. Beating the five conditional
fixed suffixes alone would leave the prefix-purchase question unresolved.
STOP0/global-fixed controls expose that distinction on the same task and budget.

Even with these stronger controls, a public predictor evaluated by selecting
rows from a branch table does not perform its decision query inside each actual
request, and it need not reproduce the same physical history. This experiment
therefore reports **publicly predictable conditional branch headroom with actual
global controls**, not deployed all-cost improvement. A later actual-policy
runner must charge public feature/head queries and test fresh outputs.

If the opportunity is absent, retain that outcome and its limits. These weights
were trained under the older mean-forward law, so a negative result does not
prove the sampled architecture or NDU proposal impossible. It does reject a
claim of demonstrated headroom for these exact frozen imported models and this
finite task. Later training or task changes require new source/protocol
identities and a fresh final DEV population, with all four ancestors retained.
