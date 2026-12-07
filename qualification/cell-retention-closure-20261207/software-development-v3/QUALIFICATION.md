# Real software retention v3: reuse before differentiation

The protocol was frozen as `a0ea7a8c5`; the executed and formatted source is
`e8de56efbece338026cbee82ecf799319ae34880`. The same original 60 TRAIN and
60 DEVELOPMENT programs are used. The confirmation file remains unopened.
This is another developmental comparison on the same data, not new independent
evidence. The process completed in 5.778 seconds with the same explicit one-thread
BLAS/OpenMP/MKL limits as the earlier runs.

## The missing control changes the structural conclusion

A frozen shared-basis readout now competes with a fully plastic shared update
and a private split. Its gradient was independently checked by finite
differences. The projected TRAIN trace supplies the appropriate linear descent
bound. All shared first-factor bytes, old coefficients, biases and step counters
are checked after fitting; checkpoint-resumed training matches uninterrupted
parameters, state and charged arithmetic.

The adaptive selector chooses a split for sequence, then **reuses the shared
basis for text**. Its final parameter count is 2,054 rather than the 3,078 of
fully private factored heads. Both old functions are unchanged. The ordinary
selector independently trains the same three candidates and returns exactly
the same selected model, predictions, structural decisions, parameters and cost.

Therefore the previous observation of two splits was partly contingent on an
incomplete candidate set. It did not show that two new independent cell bases
were necessary. This version demonstrates an explicit reuse/split choice, with
an ordinary model-selection explanation that must remain visible.

## Actual development comparison

| Arm | Macro raw MSE | Error at 0.5 | Stored inference scalars | Charged dense MAC | Fit/checkpoint CPU, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared continuation | 0.4535077 | 0.6000 | 1,030 | 30,448,384 | 288.5 |
| Shared replay | 0.5217761 | 0.6000 | 1,030 | 21,325,884 | 166.2 |
| Fixed shared-basis readout | 0.1601001 | 0.2000 | 1,030 | 53,172,624 | 496.6 |
| Fixed private function heads | 0.1595300 | 0.2000 | 3,078 | 64,162,152 | 475.3 |
| Adaptive three-way selection | 0.1598739 | 0.2000 | 2,054 | 66,593,672 | 484.4 |
| Ordinary three-way selection | 0.1598739 | 0.2000 | 2,054 | 66,593,672 | 473.8 |
| Strong context-conditioned monolith | 0.1595300 | 0.2000 | 3,075 | 63,344,640 | 312.7 |
| Training-prevalence constant | 0.1600000 | 0.2000 | 3 | no feature model | separate diagnostic |

The fixed-reuse arm stores about one third as many parameter scalars as full private
heads and has zero old-function forgetting, but it still matches the failure
majority classifier. The adaptive model saves 1,024 stored scalars relative to
full private heads while paying for all three proposals. It does not beat the
strong monolith in prediction, measured arithmetic or this descriptive CPU run.
The factorized control remains slower despite fewer stored scalars. These are
single sequential timings, not a balanced latency comparison.

The text reuse/split DEVELOPMENT mean-MSE difference is only about 0.00000541.
It is a deterministic choice under the frozen rule, not a statistically
established benefit. Sequence's private proposal improves its context MSE from
0.1597354 for reuse to 0.1590568, also on only 20 dependent development candidates.
All these decisions require genuinely new data before any efficacy claim.

## State, costs and unchanged negative controls

All 21 iterative phase checkpoints restore model and optimizer state. Fixed
shared reuse accepts 768 of 768 update attempts without a retry. The six
readout-only fits across the fixed, adaptive and ordinary arms preserve the
basis and all old head bytes. Six of seven final models pass cold receipt
replay and fresh archived-feature inference; shared replay still refuses text
because no text update was accepted. It is not counted as a successful model.

The ordinary dual-ridge reference was not needlessly recomputed. Its v2 result,
input file hashes, eight-field encoder identity and complete evidence archive
are verified before reuse. `RETAINED_REFERENCE.json` explicitly records zero
new fits and preserves the 32,807,162 MAC already spent in its original run.
Its negative development result remains 0.3738173 MSE and 0.35 binary error.
This reuse is not counted as new observations or new cold executions.

The original Qwen model was not rerun. Cold serving consumes original committed
features through the experimental Python CellOwner, with zero backend calls
for receipt replay and three fresh feature-backend calls per admitted final
model. No native daemon adoption, calibrated action authority, software task
completion or recursive self-improvement claim follows.

The full evidence, including all failed proposals, phase checkpoints and original
process receipts, is preserved in `EVIDENCE.tar.gz`; `ARCHIVE.json` binds its
size and SHA to the original complete evidence manifest. Versions 1 and 2 remain
unchanged.
