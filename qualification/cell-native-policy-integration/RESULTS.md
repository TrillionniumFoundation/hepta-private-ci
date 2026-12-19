# Formal result: budgeted native learning reaches accepted Cell consumption

The first formal run passed under the pre-result source freeze at
`a31cbefac37dba06770f91c711c3745984497c2c`. An actual native-trained MEM candidate
was produced from the original owner's committed observations, admitted only
after a distinct learning-rule migration and model decision, and consumed by
fresh owner processes. This closes the scoped native-parameter-learning to
accepted-consumer integration gap. It does not demonstrate RSI or an update
rule superior to incumbent SGD.

## Fixed boundary and preserved resource authority

The formal source freeze was written, fsynced and read back at
2026-12-15 04:46:10 UTC, before phase 152 generation. Its SHA256 is
`abdb5033ad4aa632d0bf889bd46d7234828d2b84e3664d1c9b81ee471f97e3f4`.
It binds 24 source/proof dependencies verified against the published commit.
The original owner separately verifies all 51 pinned b983 Python source files
when its extension imports. Candidate artifacts were then frozen before the
separate confirmation process. See [the freeze](evidence/run_01/SOURCE_FREEZE.json)
and [execution record](evidence/run_01/EXECUTION.json).

The new rule is
`3ee887c75b833e5b27e366720678cd1545d4cd164c57576db633e2942bbe026e`.
It uses four passes over the fixed 256 rows, giving **1,024 single-row updates**
within the original `SemanticBudget.max_train_steps=1024`. The old eight-pass
`db601…` result remains a separate qualification and was not adopted here.
The original observation, input, array-estimate and owner limits were retained.

Five concrete invalid admissions were refused: the 2,048-update proposal,
1,025 original semantic steps, an oversized original batch, excessive input
bytes, and an exhausted original item counter. A separate SQLite backup with
one missing committed MEM observation exercised the actual LEARN owner call;
it remained pending, with zero native-constructor calls. No scientific failure
was converted into a committed success. See
[the refusal record](evidence/run_01/ADMISSION_REFUSALS.json).

## Actual native parameter work and numerical relation

| Native operation | Formal training calls |
| --- | ---: |
| Raw Q24 supervised score `(y-p_hat)x` | 1,024 |
| Native plasticity delta | 1,024 |
| Native scalar parameter addition and box projection | 5,120 |
| **Total native training calls** | **7,168** |

Every native score, delta and parameter vector matched the independent exact
Fraction oracle. The final Q24 logit-difference parameters were
`[10739082, 13962304, -29045825, 6716864, -835645]`. The exported checkpoint SHA256
is `6c60b38a5abda0ae7062e341c12d6a80fc56ff3bd40e4b6b03956841ce4b6e34`;
it equals the development checkpoint byte for byte. The original zero parent
remained unchanged. [Training evidence](evidence/run_01/TRAINING.json)
records each producer identity, original admission estimate and model lineage.
An [independent root recount](evidence/run_01/ROOT_RECOUNT.json) reconstructed all
1,024 updates from the original 256 rows and independently recomputed the
feature/label/probability chain and Fraction arithmetic with zero disagreement.
It also reproduced all 4,096 raw-cue probabilities and checked the durable
database counts and integrity. This was post-result verification of the same
records, with no additional scientific panel or candidate selection.

For the admitted feature domain, the ideal per-example logistic gradient map
with step 1/64 followed by coordinate projection is Euclidean nonexpansive.
This permits the previously derived finite accumulated rounding bound; it
does not imply contraction or convergence to an objective optimum.

| Numerical quantity | Formal value |
| --- | ---: |
| Maximum native/integer-reference discrepancy | 0 |
| Maximum parameter L2 error versus represented-input float path | 1.6962952e-6 |
| Maximum parameter L2 error versus original-input float path | 1.6964032e-6 |
| Final represented-input error bound | 7.6994517e-5 |
| Final original-input error bound | 1.1233341e-4 |
| Maximum hosted sigmoid discrepancy versus 80-digit arithmetic | 1.5619662e-16 |
| Training box-projected coordinates | 0 |

Sigmoid, inference softmax, the independent controls and orchestration remain
hosted. These call counts do not meter all host instructions, memory or FLOPs.
The standalone arithmetic qualification already exercised box saturation;
absence of saturation in this particular task is reported explicitly.

## Fresh phase 152: actual unchanged raw-cue inference

The primary head result invoked the original SharedSemanticPool and unchanged
numeric encoder on raw cues. It did not substitute quantized serving inputs.
The fixed 4,096-example confirmation passed all ten declared gates.

| Quantity | Formal phase-152 result |
| --- | ---: |
| Actual native-trained head accuracy | 4,096 / 4,096 |
| Original zero-parent head accuracy | 49.975586% |
| Head accuracy lower bound | 97.687176% |
| Paired improvement lower bound over zero parent | 45.398767 percentage points |
| Head log loss | 0.0182558112 |
| Whole MEM/PRED/CTRL cohort accuracy | 4,096 / 4,096 |
| Joint minus MEM-erased lower bound | 44.823729 percentage points |
| Joint minus PRED-reset lower bound | 43.334471 percentage points |

The bounds use the predeclared Hoeffding allocations: alpha/4 for the head
claims and the preserved original 192-contrast allocation for joint lesions.
They describe this fixed synthetic data distribution. The independent flat
implementation also obtained 100% accuracy, with zero prediction difference
and zero action-order discrepancies; this is evidence of equivalence on the
tested computation, not architectural advantage.

Raw-cue versus represented-cue probability difference was at most
`4.6124287e-9`; logit-difference error was at most `9.2928158e-8`. Both lie inside
the declared `4/Q` and `16/Q` real-arithmetic bounds plus the comparison
tolerance. There were no decision mismatches, and the minimum raw logit margin
was `2.244571685`. The largest probability gap to the corresponding float
control was `1.2433290e-7`. See
[the complete confirmation](evidence/run_01/CONFIRMATION.json).

## Distinct policy/model transitions and restarted consumption

Adopting the new model under the old update rule was refused without changing
owner rows or native trace. A separately qualified policy migration advanced
the rule version while preserving current models. Model acceptance then
consumed 256 original MEM and 2,048 original PRED observations. Both transitions
atomically zeroed and rebound HIA state to the accepted cohort, preserving its
monotone cursor. Exact acknowledgment replay repeated neither qualification
nor reset. [Decision receipts](evidence/run_01/DECISIONS.json) retain the precise
predecessors, accepted versions and transition contracts.

Fresh processes consumed 8 + 8 phase-153 episodes, replayed the committed
prefix after restart, then replayed all 16 episodes. All actions were correct.
Full replay produced zero additional intents, score calls or trace calls.
The complete run used 18 native feedback-score calls and 18 native trace
calls, including the two pre-cutover traces, and ended at trace cursor 18.
There were 80 committed consumers, one policy migration, one separate joint
model adoption and two explicit trace resets. The accepted LEARN identity
remained the new producer; the unused legacy LEARN object constructed by the
reused serving helper was never consumed. [The formal report](evidence/run_01/REPORT.json)
records these counts and the 23.223-second observed run duration, not a benchmark.

## Preserved attempts, storage interruption and limits

Development used already-seen phases 151/150 and passed in its first executed
attempt. The formal source freeze was initially blocked by ENOSPC, leaving a
zero-byte freeze file before any formal training or confirmation started.
The complete replacement freeze was published-source backed; the first actual
formal run passed without a changed seed, condition or learning rate.
The two development SQLite files were later removed only after byte-for-byte
archive verification to reclaim space. Both remain in the untouched archived
evidence. [The raw manifest](evidence/run_01/MANIFEST.json) describes both complete
archives and the restoration records.

PRED training is still the original hosted producer. PERC, CTRL, VERIFY and
ACT retain their declared fixed computations; ACT has no external business
effect. The experiment uses one trusted Python owner/evaluator and does not
establish independent evaluation credentials, native agentd ownership,
general seven-cell credit assignment, a better learning algorithm under a
matched outer budget, self-generated research objectives, or RSI.
