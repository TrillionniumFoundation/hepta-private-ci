# A safe-action Q weight compiler, matched gradients, and complete head ablations

On the true trained fit53 checkpoint, one constrained parameter compiler changed
**79 of 147 allowed Q words**, preserved the encoder and Belief, and improved the
uniform mean over the **64 original TRAIN schedules** while preserving all
**29,215 enumerated States** under the fixed linear reference objective. The
same candidate also passed one complete Rust Runtime artifact → quality guard →
inverse-artifact roundtrip over all 64 schedules. No live model or controller
was changed.

This is a finite training-domain qualification. It is not a new holdout result,
an authenticated market result, a proof of minimum edit cardinality, or a
general NDU certificate. In fact, the separately evaluated clipped cost-only
NDU objective **rejects this same candidate** despite its positive mean.

## What changed and why

Requiring this frozen representation to reproduce an entire optimal action map
was too restrictive; the earlier [TRAIN64 representation certificate](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8025)
established concrete infeasibility for a specified map and parameter domain.
This experiment uses a weaker sufficient condition. For the true-trained
baseline policy, it computes one-step policy advantages from the complete
reference graph. The old action is safe by identity, and another action enters
the certified safe set only if its advantage lower bound is nonnegative.

The LP places every uncertified action below the old policy's new score, while
allowing certified actions to reorder. A single root target with strictly
positive advantage is selected by the frozen rule before solving. Finite-DAG
policy improvement then supplies the intended all-state guarantee. The exact
serialized margin check and actual native qualification remain mandatory; an
LP success status alone is insufficient. See [the theorem](compiler/THEOREM.md)
and the [detailed report](REPORT.zh.md).

The allowed 147 coordinates are the three existing 48-weight Q rows and their
biases. The other **4,177 words**, including all 85→48 encoder parameters and the
Belief output, stay byte-identical. The domain is displacement L∞≤16 and L1≤128;
the final margin is 2^-20 with a separately bounded native score error. A fixed
2× internal solver margin protects the serialized final margin. The compiler
fits parameters to known TRAIN constraints; it is not described as “no
learning.” The solver's minimum-L1 proposal is not an exact global L1 or L0
optimality certificate.

## Direct compilation and matched gradient controls

All rows below use the same original trained checkpoint **608e**, reference
packet **776d**, 64 TRAIN schedules and frozen encoder/Belief. Reported bands
are numerical enclosures for this finite cohort, not statistical confidence
intervals. [Complete gradient evidence](gradient/RESULT.md) explains the common
information, different secondary objectives and preserved control failures.

| Method | Changed Q words | Parameter-setting time | Strict margin violations | Mean root gain, approximately | Negative / unresolved States | Positive / negative roots |
|---|---:|---|---:|---:|---:|---:|
| Direct safe-action compiler | 79 | 1.719 s LP; 26.254 s complete construction/solve/check | 0 | +0.010424404782 | 0 / 0 | 20 / 0 |
| Projected FISTA | 147 | 50,000 steps; 84.803 s training | 58 | +0.000884514124 | 101 / 15 | 15 / 5 |
| Projected Adam | 147 | 50,000 steps; 80.511 s training | 74 | −0.003211849482 | 125 / 11 | 16 / 4 |

The direct candidate's complete owner interval is
**[0.010424404781147182, 0.010424404782317773]**. It changes 1,131 actions,
with 20 strictly positive roots and 44 exactly unchanged roots. Its L1
displacement is 6.575149498243271 and L∞ is 0.3018120513029026.

The gradient controls started at the original zero displacement and never read
the LP candidate, solution or dual. They used the same 31,040 action halfspaces
and domain, but minimized mean squared hinge violation rather than minimizing
L1 under hard constraints. Both final iterates were evaluated, including their
failures; no earlier iterate was chosen by utility. Their small average losses
did not establish a uniform margin. This post hoc, fixed-budget comparison does
not show that gradient methods generally cannot find a safe edit.

The 17.975 s baseline/constraint construction and qualified feature extraction
are shared upstream costs. Actual native qualification added 17.671 s for the
direct candidate and 18.990 s for both gradient candidates together. The
direct candidate's separate complete owner roundtrip added 8.553 s. These are
single observed runs, without timing replicates or a universal speedup claim.

## Six fixed head ablations

The full edit changes WAIT 40 words, READ 29 and REPAIR 10. Each ablation keeps
exactly the corresponding original full-edit words and restores all other
words to the true trained baseline. No parameters were refitted. Every subset
was evaluated on all 64 TRAIN schedules and all 29,215 States.

| Retained head edits | Words | Mean root gain, approximately | Negative / unresolved States | Positive / negative roots |
|---|---:|---:|---:|---:|
| WAIT | 40 | −0.007934311720 | 574 / 118 | 16 / 24 |
| READ | 29 | −0.020377926016 | 457 / 104 | 13 / 12 |
| REPAIR | 10 | +0.000116923059 | 28 / 0 | 3 / 0 |
| READ + REPAIR | 39 | −0.020324801016 | 484 / 101 | 14 / 12 |
| WAIT + REPAIR | 50 | −0.007932377996 | 531 / 113 | 17 / 24 |
| WAIT + READ | 69 | +0.010307481722 | 47 / 5 | 18 / 0 |
| WAIT + READ + REPAIR | 79 | +0.010424404782 | 0 / 0 | 20 / 0 |

All six proper nonempty subsets fail complete-state retention. Positive average
gain for REPAIR or WAIT+READ does not remove their negative states. This proves
the observed qualification of the full edit depends on the combined heads
within this exact six-subset comparison; it does not establish globally
minimum L0, neuron-level causal uniqueness, or necessity of every changed word.

The complete eight-coalition analysis includes the unchanged baseline as the
empty coalition. Exact rational coefficient collection finds a large positive
WAIT×READ mean interaction, about **+0.038619719459**. WAIT×REPAIR is about
−0.000114989334, READ×REPAIR about −0.000063798060, and the three-head dividend
about +0.000178787394. Three-player Shapley contributions are approximately
WAIT **+0.011377649140**, READ **−0.001040369519**, and REPAIR
**+0.000087125160**, summing symbolically to the full gain before interval
evaluation. Negative READ attribution does not mean removing READ is safe;
its interaction with WAIT is central. Per-world unresolved interactions and
all-state qualification are retained separately in the independent
[coalition analysis](head_interactions/THEOREM.md).

## Preserved failure and reuse history

The primary head-ablation run stopped after two successful native calls because
the audit incorrectly treated a schedule ordinal as a cached pair-file index.
The first two response files were complete, exit 0 and reaped; a strict graph
identity check rejected the wrong cached full-edit comparator before accepting
the subsequent analysis. The original source, plan, failure and receipts remain
under `head_primary_failed/`.

The independently reviewed successor fixes only that binding and reuses those
two responses after checking compressed/raw hashes, exact reconstructed request
bytes, source/model/reference pins, exit status and child cleanup. It then
performs the remaining 190 calls. The completed evidence therefore contains
**2 reused + 190 new = 192 unique method/pair evaluations**, not 192 new calls.
All six candidates, targets, graphs and quality gates were unchanged.
The review that preceded the primary run did not catch this indexing error;
that limitation is preserved rather than rewriting the review history.

The owner harness also received a pre-execution timeout-only correction so that
a slow quality proof would not kill a longer allowed compensation readback.
Its 30 s mathematical budget did not change. The complete successful owner
call checks 158 conditions and produces an exact 419,464-byte inverse artifact.
It does not test live-pointer activation or a process crash in this candidate
run. Parent gradient synthetic-control failures and readback-only transport
failures are retained in their own receipts.

## Objective and deployment boundaries

The environment is a separately supplied, exactly row-normalized historical
benchmark T plus a fixed TRAIN-fitted decoder C. Each policy retains its own
unchanged checkpoint feature encoder. This is not authentication of the
original population decoder, actual market law, or continuous CTMC exactness.
Action fees are included; the extra research edit fee is zero and has not been
independently calibrated. Since 44 roots have exactly zero gross gain, positive
edit cost cannot support an all-root net-nondegradation claim.

The separately executed cost-only NDU test uses clipped realized terminal
outcomes, unit discount and Q32-rounded nonnegative fees. On the same TRAIN64,
the direct candidate has positive mean about +0.006857843119 but **27 strictly
negative augmented states among 199,931**, including **8 negative C=0 States**
and four affected worlds. It is rejected by that objective. The small
`ndu_scope/` pointer preserves the actual result identity; its fullowner
qualification is a separate task. Linear preservation must not be transferred
to NDU by relabeling the result.

All fitting and candidate selection in this package use TRAIN64. The older
fresh64 negative result was already known when this follow-up was designed and
is not reused as a holdout. None of these runs reads new blind256 quality.
Future generalization evaluation and any joint-objective compiler are separate
frozen experiments and do not retroactively change these results.

## Evidence and offline reproduction

| Directory | Content |
|---|---|
| `compiler/` | Frozen theorem, controls, safe-set/target seal, one LP, exact serialization result |
| `native/` | Complete 32-call / 64-world qualification, independent graph checks, actual receipts |
| `owner/` | Complete 64-world Runtime call, inverse artifact, source identity, timeout correction |
| `readback/` | Exact 79-word patch, artifact manifests, 288-file retained snapshot |
| `gradient/`, `gradient_readback/` | Both controls, full per-world results, exact 147-word patches and 293-file snapshot |
| `head_primary_failed/`, `head_successor/` | Immutable primary failure and narrowly repaired successor sources/plans/receipts |
| `head_readback/` | Losslessly compressed complete result, six patches, 794-file snapshot |
| `head_interactions/` | Independent, zero-forward exact coalition attribution |
| `independent_review/` | Independent compact owner review with its narrower scope stated |

Run `python3 verify_bundle.py` to verify local file identities, exact patch
norms and domains, all saved per-world aggregates, inverse patch identities,
the preserved failed/reused chain and compact scope flags. It is a
standard-library verifier; it does not silently rerun a neural model or claim
to reread the large remote graphs. The three retained raw snapshots contain
288 / 293 / 794 files respectively; their whole-file inventories are in this
bundle, while the original streams remain at their pinned ROG paths.

With the separately retained exact original trained JSON, reconstruct a fixed
candidate without model execution:

```sh
python3 reconstruct_patch.py ORIGINAL_MODEL.json readback/EXACT_PARAMETER_PATCH.json safe79.json
python3 reconstruct_patch.py ORIGINAL_MODEL.json gradient_readback/FISTA_EXACT_PATCH.json fista.json
python3 reconstruct_patch.py ORIGINAL_MODEL.json head_readback/EXACT_PATCHES.json wait_only.json --method wait_only
```

All nine exact patches were locally reconstructed against the complete 608e
source and matched their complete candidate JSON hashes. The reconstructor
writes a new file exclusively and checks all old words, all protected words,
finite values, exact norms and final bytes. See
`RECONSTRUCTION_VERIFICATION.json` and `MANIFEST.json`.

## Publication format update

The original experiment records are reconstructed exactly from smaller semantic files; see [PUBLICATION_FORMAT_V2.md](PUBLICATION_FORMAT_V2.md). The first CI failures and original manifest are retained in `publication_history/`. Scientific plans, weights, outcomes and their original SHA256 digests are unchanged.
