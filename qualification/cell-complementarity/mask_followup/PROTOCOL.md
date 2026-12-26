# Followup protocol: supplied observation invariances

## Question and limits

Can an explicit representation prior repair the previously observed switching and
delay-generalization failures? This is a separate study, motivated by the original
frozen result. Original sources, confirmation and negative findings stay unchanged.
`DERIVATION.md` precedes the development pilot and explains both interventions and
their action-driven counterexample. This is not autonomous hypothesis discovery,
seven-role capability, production migration, biological equivalence, or RSI.

The unchanged upstream pin is b98332e42a15986c576b7adbdaf6bd53a10c4d65. Original
`task.py`, `models.py` and all51 upstream source hashes are verified. MEM remains
a learned4-to2 semantic decoder with explicitly retained logits. PRED remains
the original410-parameter GRU trained by factual-action BPTT/Adam. No analytic
mode or unchosen-action label is passed to a learned model. Evaluator truth is
named fields in the trusted process, not separately secured credentials/storage.

## Paired representations

The generator and four classes are unchanged: constant_mode, observed_switch,
hidden_goal and hidden_mode. Actions without feedback never change the hidden
mode. There is no time-driven mode drift, later feedback, or more than one flip.
These declared assumptions justify the priors and limit any resulting claims.

| Profile | Transformation of visible history |
| --- | --- |
| raw | Original action,outcome,availability,flip at every event. |
| masked | Action is multiplied by availability; the other fields are unchanged. |
| event | Masked first calibration event in slot0; optional visible flip in slot1; zero padding to eight slots. |

The event profile rejects histories with later feedback, multiple flips, an initial
flip, or a nonzero unavailable outcome. It deliberately discards nuisance-action
values, elapsed idle duration and flip position. This is task-specific event
canonicalization, not a learned no-op gate. It does not calculate the hidden mode
or substitute a Bayesian filter for learned prediction. All raw histories remain
in evidence. Each encoder, normalizer and observed-state semantic profile is bound
to its distinct source-hashed compatibility bundle. Profile changes are not
represented as valid raw-parent local kernel-only updates or owner adoption.

Within each seed/class, all profiles share the exact MEM head, initial PRED
parameters,256 training episodes of length8,128 MEM steps at.2, and256 PRED Adam
updates at.02 with norm cap5. Every profile executes eight training recurrent
steps per episode. Two independently fitted flat controls repeat the masked and
event optimization without Cell wrappers and own separate parameter arrays.
They are exact-computation controls, not separately optimized dense architectures.

The study trains one shared MEM, three PRED candidates, and two flat controls per
condition. All fitting, including controls, is counted in wall/CPU costs. Comparison
arms have matched examples, updates and training recurrent steps; this does not
claim measured FLOP, energy, compiler or serving-cost equality. At length16, raw
and masked execute16 recurrent steps while event executes8 after preprocessing.
No cloud allocation is assumed; report the actual executed environment.

## Evaluation, controls and fresh partition

New seeds:37003,37013,37019,37021,37039,37049,37057,37061,37087,37097,37117,37123.
Training phase301; confirmation phase302. The task generator's independent named
random streams remain unchanged. Twelve initialization seeds are reused across
four synthetic task classes:48 fitted conditions, not48 independent outer RSI
lineages or real-world sources. All training artifacts are frozen before any new
confirmation episodes. Each condition then has4096 new rows at length8 and4096
at length16:96 evaluations and393216 unique held-out episode rows. Paired profile
outputs and nuisance interventions do not multiply that independent row count.

Report all three profiles, both flat controls, given-physics filter, erased MEM
and reset event-PRED. The filter has the original explicitly supplied transition
and sensor prior and is not a learned or same-prior comparator. Report factual
outcome NLL, Brier score and mean predictive confidence, especially in hidden_mode.
Uniform prediction gives NLL ln2 and Brier.25; accuracy near.5 alone cannot certify
calibration. No class, failed seed or longer-horizon result may be excluded.

Mechanism checks negate every missing-feedback historical action, and separately
insert an idle event between each pair of observed events. Masked/event predictions
must be exactly invariant to the former; event predictions must be exactly
invariant to the latter. These checks retain identical labels and add no training.
Flat predictions and physical-action reordering are also checked on every row.

## Fixed statistical and finite-panel criteria

For each of96 evaluations, three paired accuracy contrasts are masked-minus-raw,
event-minus-raw and event-minus-masked. Two additional bounds concern masked and
event absolute accuracy. Across all480 one-sided bounds, total alpha=.05. For
n=4096 the paired Hoeffding radius is sqrt(2*ln(480/.05)/n); the absolute radius
is sqrt(ln(480/.05)/(2*n)). A paired practical gain requires its lower bound>.05.
Absolute accuracy passes when its lower bound>.90. All bounds concern episodes
conditional on the fitted model and this generator, not unseen task distributions.
Pooled means and calibration summaries are descriptive, not independent replications.

A profile's finite-panel qualification requires every observable constant/switch
seed at both lengths to pass the absolute accuracy floor, every hidden_mode
condition to have empirical NLL<=.75, exact flat equivalence, and zero action-order
or nuisance-invariance errors. Event additionally requires idle-invariance error0.
The calibration threshold is empirical, not a separate confidence bound. Relative
gain counts are reported separately: an already strong raw baseline need not
show a positive gain. No automatic adoption or broad blocker closure follows.

## Development and publication discipline

One development pilot reuses the previously seen seed901001, phases90/91,512
evaluation rows per class/length. It preserves all three profiles, two independently
trained flat controls, full source snapshots, data, models, costs and failures.
No confirmation seed may be used for debugging or tuning. Development results
will be recorded before final source/protocol publication. Training and confirmation
run only after the exact followup source/protocol is published; confirmation also
requires the complete model freeze. Any subsequent change needs a new study.
