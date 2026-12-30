# Parameter-field inverse design: joint transport and bounded stale updates

This increment studies a constructive question: given a readable base model,
declared observations and a finite edit field, which target behaviors can be
reached while controlling preservation error and complete execution cost?
Endpoint observations alone do not uniquely identify an arbitrary model, but
that does not prevent selecting a useful constrained solution.

## Delivered components

| Component | Evidence | Scope |
|---|---|---|
| Paired old/new-feature readout repair | [Module contract](../../tools/parameter_field/TRANSPORTED_READOUT.md), 8 tests | Minimum-change untied head, explicit range inconsistency and storage replay |
| Rebased local quadratic summaries | [Module contract](../../tools/parameter_field/BOUNDED_QUADRATIC.md), 7 tests | Shared edit coordinates, finite error allowances, disjoint-owner merging |
| Mathematical derivations | [Theory and proofs](THEORY_ZH.md), [36 independent checks](theory_checks_results.json) | Joint drift, second-order protection, stale residual transport, posterior bounds and tail envelopes |
| Independent implementation review | [8 configurations](bounded_quadratic_review.json) | Exact current quadratics and nonlinear losses, including conservative denials |
| HCSN representation experiment | [Full interpretation](HCSN_INTERPRETATION_ZH.md), [fixed protocol](PROTOCOL.json), [all results](hcsn_transport_results.json) | Original two-state law, 3 random small stems, 6 fixed candidates, 397 held-out examples |
| Native HIA sufficient-decrease decision | [Build and arithmetic contract](hia/README.md), [local/cloud observations](hia/public_results.json) | Complete native scalar expression; 4,108 valid cases and 25 rejected-input controls |
| Original Torch HCSN parity | [56 checks](hia/hcsn_parity_results.json) | 8 same-parameter CPU configurations, sequential/parallel and F64/F32 |
| Current primary-source audit | [20 sources](source_audit.md), [additional compilation audit](wsp_compilation_source_audit.md) | Distinguishes author reports, reproduction, mathematical inference and engineering scope |
| Pinned pruning counterexample | [Reproduction](compilation_counterexample/README.md) | One upstream threshold/contract mismatch, not a general compiler failure |
| WeightCode SCAN reproduction | [Protocol and full evidence](weightcode/README.md) | Exact official replay, 9 frozen controls, coordinate-program reuse and complete measured attempt costs |
| Final main delta audit | [Pinned source review](LATEST_MAIN_AUDIT_ZH.md) | Finite CTMC, real Laya interface, prospective records and fixed-weight LoopedWSP; no rerun of those studies |

The complete parameter-field directory suite has **35 passing tests**, including
20 prior observable/mergeable tests. Cloud execution independently ran the 15 new
module tests and 36 theory checks. [VALIDATION.json](VALIDATION.json) records the
scope and the unavailable local `just fmt` command. These are research changes;
they do not activate a model or claim a whole-repository test pass.

## Findings that govern interpretation

1. The PFT manuscript's state contains parameters, optimizer memory and training
   context. A prompt is not that state’s parameter initialization, and generated
   text is not its terminal training utility. FBSDE state solvability for specified
   coefficients does not identify unknown coefficients from endpoints.
2. If a backbone changes, old-feature nullspaces no longer express protection.
   Recomputed paired features yield an exact range test and a minimum-change
   repair. Feasibility alone does not bound conditioning or unseen-input changes.
3. A stale residual must first be rebased to the common parameter point. Even a
   constant Jacobian can otherwise yield the wrong update sign. Compression,
   staleness and solve error are charged in the final conditional descent bound.
4. The small HCSN experiment retains a substantive failure: exact 16/32-anchor
   repair does not preserve the held-out behavior. The 400-anchor projection is
   more stable but still worsens mean and tail NLL in all three seeds.
5. Native HIA executes the scalar bound on represented inputs. The caller must
   establish its input error bounds; the whole model’s loss, a global NDU gain and
   full HIA training are not inferred from scalar arithmetic correctness.
6. The official SCAN program changes 257 of 803,975 parameters and reproduces
   2,563/2,568 new commands with 996/1,000 retained commands. All nine frozen
   controls completed. Under a known residual-coordinate permutation, rerunning
   the program exactly matches the correctly transported edit; blindly copying
   the original numerical delta yields only 86 new and 35 old correct commands.
   This is one model and a known coordinate change, not unknown alignment across
   independently trained models or an endpoint-only inversion experiment.

![HCSN fixed-candidate observations](hcsn_transport.svg)

## Audit snapshots and concurrent work

Scientific source qualification began on hepta-private-ci
`036e737ce7c5ba3c811ff5eaef6444c1569acd3a`. A final audit refreshed main to
`62a978739b5d64685309c4c3f2dfed6d117d64a9` and retained its concurrent HCSN
contraction, WSP and finite NDU work in this branch. Its 806 changed paths were
disjoint from this increment's first 32 paths; the composed tree was independently
checked with `git merge-tree`. This merge is not a rerun of those other studies.

Hepta was pinned to `632c7a928a762b2de842fed56f4d658ad07ff675`; hepta-runtime to
`28bcc3cf2a51cd0614c21a414a2e81b784299f82`; Trillionnium-Chain to
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. The current PFT manuscript and R17
branch were separately checked through the connected private paper repository.
The organization inventory covered 37 accessible repositories, while semantic
review focused on the related PFT, neuron/cell, runtime and integration paths.
This is not a claim of line-by-line review of every file or every branch.

The prior R17 tail-risk candidate remains a failed independent-quality result.
New finite NDU declared-cost gains and HCSN contraction margins should be read
under their own contracts, rather than being promoted to a general foundation
model or decentralized training completion claim.

## Reproduction and source identity

Run the module suite from the repository root:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest discover -s tools/parameter_field -t . -v
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python research/pft_joint_transport_20261229_9712/theory_checks.py
```

The HCSN and HIA pages give their separate commands, dependencies, pinned source
identities and actual runtime limits. HCSN tail reporting uses the worst
`ceil(.2*n)` examples, here 80/397, not fractional-mass empirical CVaR20.
The supervised head-refit control uses more label information and is itself
closed-form ridge; it is not a BP comparison or matched-cost speed benchmark.

Cloud records retain the actual executed hashes. Delivered documentation changes
and removal of unused future annotations are separately checked in
[delivery_source_equivalence.json](hia/delivery_source_equivalence.json); original
cloud hashes were not relabelled. Private provider receipts and raw runtime
identifiers are retained separately from this public research directory.
