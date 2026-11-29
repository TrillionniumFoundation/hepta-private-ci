# One frozen Q147 gradient baseline: complete original-GEN results

## Result and interpretation

All five parents completed the specified 128 updates and 129 objective/gradient calls.
Every final serialized candidate passed the original exact weight ball and CPU ceiling.
Every candidate failed the original worst-world loss limit of 0.05, so the prespecified
confirmation routing is KEEP for all five. There were no training-slice overruns.

This is a substantive tradeoff, not a claim that gradient training cannot help.
Raw BP improved the mean more than the small safe-Q edits on fits 11, 23 and 71,
but incurred much larger worst-world losses. Fits 37 and 53 also lost mean value.
The task-value soft objective improved on every fit, while the hard argmax tail gate failed.

| Fit | Raw BP mean change | Raw BP worst world | V3 safe-Q mean change | V3 worst world |
| --- | ---: | ---: | ---: | ---: |
| 11 | 0.033303680680154234 | -0.26229679902297226 | 0.0011916319495692898 | 0 |
| 23 | 0.03914949634576226 | -0.15881462618305978 | 0.001050272652491106 | 0 |
| 37 | -0.019717638917706164 | -0.27845541170174704 | 0.000034888859113405696 | 0 |
| 53 | -0.0042538620596698435 | -0.14554750941427383 | 0.001862919286893752 | 0 |
| 71 | 0.03416041142079605 | -0.19157425120120586 | 0.00015806893859549465 | 0 |

These are the same 32 previously used GEN worlds per parent. They are not a fresh test,
a statistical significance result or a claim about real trading profit.
V3 values are the separately sealed PR7412 result; no V3 model was rerun here.

## What was fixed before execution

The original soft-value Forest and projection code are pinned to def96748960a30eaf917bd43a368cfddddfd547f.
The masked wrapper, supervisor and child are pinned to cb03c28a8abfb1f4b5106456c36b46fb059044e7.
The protocol SHA is a75a6c6067d3f48cb2c62a84dafe954abafc4abd819455ba11e5ff98ec34a92f.

The procedure uses Q147 only, protects B49 and all other parent fields, temperature 0.1,
penalty 0.001, normalized projected ascent with step 0.25R/sqrt(1+t/16), and 128 updates.
The best completed soft objective is chosen using strict improvement greater than 1e-12.
There is one final hard-GEN evaluation per candidate and no repeated hard-gate selection.
The measured parent CPU ceilings are [1.75, 2.25, 1.75, 2.25, 2.25] seconds.
The first 75% is the training slice; source authentication, input loading, Forest construction,
serialization, original hard-GEN checks and represented-radius checks belong to the phase.

Independent static review found that spawn failures and truncated child evidence could
stop later parents. The pre-execution amendment catches those failures, preserves KEEP
and original failure details, and continues without retrying. No actual BP ran before
this correction. The final exact-source CI passed 11 controls before the sole real run.

## Initial soft objective is inferred from existing evidence

The core does not separately serialize the initial objective.
For every fit the saved step-1 candidate objective is strictly below step-1 best_objective.
At that point the only possible incumbent is the initial parent or step 1.
A successful replacement would set best_objective equal to the candidate objective.
Therefore the recorded best value must still be the initial parent's objective.
The initial update is zero, so its regularizer is zero and its soft utility is the same value.

The aggregate retains both observed step-1 numbers and the replacement rule.
Initial values and improvements are explicitly source-bound inferences.
No extra parent forward or gradient evaluation was used to obtain them.

## Cost and limitations

The five phases consumed 6.032619054 CPU seconds; their processes consumed 6.307979 CPU seconds.
The enclosing supervisor and descendants consumed 6.397846 CPU seconds, with 6.922957949 wall seconds.
All 645 objective calls used an analytic task-value gradient and count as training.
They processed 9,336,246 cached readout rows and 20,640 complete soft-policy DPs.
The final hard checks added 320 readout/DP calls and 144,748 cached rows.
There were 665 explicit exact-radius attempts plus five model-builder radius checks.
There were zero hidden/encoder forwards, new worlds, original-checkpoint writes or promotions.

Matched ceilings do not mean equal actual CPU, objective, safety constraints or update norm.
The BP candidates nearly exhausted the allowed weight radius; the safe-Q updates were much smaller.
This one prespecified baseline does not exclude other learning rates, objectives or constrained
gradient methods. Such alternatives cannot be substituted into the already frozen cohort.

Full original results, traces, models and process failures remain privately byte-bound.
The public aggregate is a new serialization and does not replace their original hashes.
Failed raw BP heads remain in the attempted-candidate inventory and may be evaluated only as
prespecified diagnostics; they cannot improve the routed BP arm by retrospective selection.
