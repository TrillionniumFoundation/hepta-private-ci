# One blind 256-world comparison after TRAIN64 qualification

Freeze three existing checkpoints before reading entropy: safe-action Q79,
projected FISTA-50k and projected Adam-50k. All are compared with the original
608e model and fixed 776d reference law. No parameters, thresholds, target,
sample count or model selection will be changed using this batch. A negative
candidate is evaluated on the full batch. There is no conditional expansion,
redraw, new fit or test-driven successor in this protocol.

Draw exactly 128 IID and 128 OOD public schedules, uniformly without
replacement from the original declared marginal menus after known-history
exclusion. Reuse the qualified mixed-radix mapping and semantic 13-field hash.
Use a new namespace. Each 32-byte system-entropy word is fsynced before its
rank is computed; reject the modulo-bias tail, known historical schedules and
within-batch duplicates. The entropy budget is 4096 words. Exclude the known
17,076-hash union and all 64 previously exposed fresh schedules. The documented
512 lost historical schedules remain a limitation: report a conservative
conditional collision bound, not proof that all history was excluded.

Before entropy, bind source, protocol, exclusions, all model/reference bytes,
both qualified reader binaries and their complete compiled source manifests.
The sampler sees metadata, never invokes a policy or computes a value. The
draw is one exclusive-create operation; preserve a partial failure and do
not redraw. All later computation uses exactly the sealed SCHEDULES bytes.

Evaluation order is IID then OOD, ordinal pairs 0/1 through 126/127. For each
pair first obtain the original checkpoint's bit-checked feature trace using
the existing qualified feature reader, then evaluate safe Q79, FISTA and
Adam in that frozen order. Thus exactly 128 feature requests plus 384 policy
requests are allowed. These feature traces are audit inputs only and never
enter a fit. For every world independently reconstruct baseline and candidate
values using the qualified Fraction graph algebra and coupled difference
recursion. Check the actual Q score fold and native action by bits; preserve
all negative/unresolved states and all root intervals. Root-interval nesting
is a sufficient verification gate for this run, not a general theorem about
interval implementations. Integrity/resource failure makes the partial batch
incomplete; it never permits reporting full-population statistics.

Report five fixed paired contrasts in each domain: each of the three edits
versus original, and direct Q79 versus each gradient edit. The ten intervals
together use familywise alpha=0.05. The finite root-return bound is
[-1-C,1], with C=0.616 IID and 1.201 OOD. These conservatively cover at most
three read fees, six repair fees and six maximal latency charges, including
binary64 slack. Thus a paired difference is in [-D,D], D=2+C. The two-sided
Hoeffding bound for a uniform sample without replacement uses radius
2D*sqrt(log(400)/(2*128)). A positive-term exponential series proves
log(400)<6; the fixed rational 153093109/10^9 is strictly greater than
sqrt(6/256). Use the latter outward bound, plus exact numerical root bands.
These intervals may be wide; do not replace them with unregistered bootstrap
or significance claims. All-state preservation is a separate per-world gate.

Each child: 1 GiB address space, 35 CPU seconds, 40 wall seconds, 16 MiB per
stream, independent session and reaping. Parent: 2 GiB address space, 420 CPU
seconds, 480 wall seconds, one CPU, nice 19. Complete compressed evidence cap
512 MiB; require at least 1 GiB free before entropy and before evaluation,
and retain 64 MiB output/result reserve per request. Check the actual final
directory size plus the fully serialized RESULT against the evidence cap.
The caller pins the draw RESULT SHA before the first forward; a separate
pre-forward binding pins the complete draw RESULT, ENTROPY and SCHEDULES,
and all three are checked again at completion. A 510-second supervisor
backstop is separate from the 480-second scientific wall guard. No new GPU
allocation is justified for this bounded native CPU audit. Shared ROG space
is coordinated with the NDU and head-ablation tasks.

This is a new blind test of already selected TRAIN candidates. It does not
establish multiple-fit generalization, unknown decoder-law correctness,
continuous-process accuracy, priced NDU net value or trading profitability.

Revision history: the first metadata-only preparation succeeded with zero
entropy and zero model calls (plan 4342dfb0...0255eff). Before any draw, peer
review identified a reserve smaller than two maximum child streams plus
temporary compression and a missing final entropy/result recheck. This v2
preserves that preparation, fixes those two contracts and pins the existing
qualified charge-bound proof and its source. Candidate choices, sampling,
budgets, score verification and population statistics are unchanged.
