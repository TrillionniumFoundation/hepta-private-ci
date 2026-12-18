# New Cell structure comparison: pre-registration boundary

This is a **blocked pre-registration**, not a completed experiment registration or a training result. It pins the already qualified numerical selector at `e6325ee1040e3ada1a5424e502e4b840edb8b941` and states the missing inputs needed for a new study. No model, dataset wrapper, task environment or final holdout is executed by these files. The original successful 257 native controls remain in [#7820](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7820).

## The comparison must include the actual same nonlinear features

The current active structure computes `h = E(input)`, then `z = [h; ReLU(upstream(h).action_logits)]`, then an affine downstream head. The upstream is a frozen actual Cell artifact. For a fixed upstream and the same `z`, prior, ridge coefficient and numerical kernels, fitting the active edge and fitting a flat head are the same optimization problem.

A feature-matched flat comparator must therefore use the same columns and scale, the same zero extension of the parent prior, bias regularization, frozen uncertainty, original F64 solver checks, Q24 coefficient rounding and original integer head evaluation. It must also preserve the upstream's complete output/refusal semantics: an unused value or uncertainty output can still refuse the original upstream evaluation. Merely matching parameter counts does not establish this equivalence.

The protocol requires two flat controls. `flat_full` checks equality with the active candidate. `flat_mask_matched` evaluates the same Direct/active masks, selection objective and tie rule; its selected coefficients, predictions and refusal outcomes should match the selector. Quality superiority over this equivalent algorithm is not a coherent success claim. Any observed difference must first be explained by a numerical, data, cost or selection mismatch.

A full-basis flat fit without mask selection is a separate empirical baseline. A different generalization result against it would test feature selection/regularization, not a newly discovered function family. Direct is a useful diagnostic but has fewer trained parameters; it is not the equivalent nonlinear competitor. An ensemble remains unregistered until its experts, combiner, input features, parent histories, trained parameters and full search budget are specified.

## Freeze before a new cohort can be admitted

The per-fit limits remain 64 features, 256 rows and 16 action outputs. This new protocol additionally caps the union of distinct training rows used to build the parent, upstream and adaptation candidates at 256. Reuse of those rows across fits is allowed only with all physical work charged. Earlier upstream pretraining cannot be silently excluded: either the same existing artifact is available to every arm and its acquisition cost is separately disclosed, or that training is included.

The current objective sums task loss and edge cost over N rows but does not scale the ridge prior with N. Thus average-loss regularization is lambda/N. The new study must freeze the lambda-versus-N rule and duplicate/cluster weighting before observing candidate outcomes. It must also declare target units, normalization and the conversion from task loss to the operation proxy price. Those fields are deliberately unresolved; no price is selected to manufacture a winning edge.

Training, candidate selection, old-task retention and final groups must have separate source/task/episode/principal identities. Dataset preprocessing, normalization and any encoder centers use only training rows. Group membership and metric thresholds must be frozen before labels are exposed to candidate selection. Sample count, primary metric, retention constraints, uncertainty calculation and multiplicity correction remain explicit missing bindings, rather than invented measurements.

The whole earlier optical-digits corpus and its derivatives are excluded. `PROTOCOL.json` pins both known input hashes and the consumed final archive hash using metadata only. Its final-owner namespace and receipt digest are **UNKNOWN** and remain so. Changing row IDs or making a new copy cannot reopen those data. The original 61-regression rejection remains a rejection.

## Costs

Each successful original two-candidate selection performs two fits and two fresh training-score passes: 4N base encoder forwards per lambda setting. Selection, retention and final evaluation add further calls. Record all attempted fits, failed and unselected work, actual upstream and downstream evaluations, artifact decoding, normalization, copying, hashing and serialization.

Record process CPU, wall time and actual peak RSS separately from the analytical solver-payload bound and edge-operation proxy. Record cold construction/compilation separately from warm reuse. Whole-run and nested component times are not additive. If work is shared between arms, retain both the actual shared event and an explicit allocation; nonlinear features cannot be supplied to the flat arm for free. Report total acquisition/training cost separately from an incremental comparison, and freeze the inference horizon before claiming amortized savings.

## What the repositories currently provide

The qualified selector and original ridge evaluator provide bounded numerical fitting and descriptive held-out squared errors. The `SharedEncoderDriver` trait accepts a concrete backend but does not itself supply semantic language features. Hashing prompt bytes into numbers would not close that gap.

The native turn bridge at `9a80492efa038559d6817d8f428cb0039046f550` captures and replays a real authored Agentd/CLI/SSE fixture. Its fixed prompt and response do not constitute natural user tasks or correctness labels. Source verification and a Memory Replay grant do not establish teacher correctness, complete provider context or the right to reuse an unrelated person's data. This new protocol does not broaden that bridge.

The existing production evaluator has real preregistration, fenced final-holdout ownership and signed evidence composition. Its current metric sources are IPS, SNIPS and doubly robust estimates. Its temporal evaluator builds a training-only action-mean outcome model. It is not a generic Cell classification/CPU evaluator. A new task adapter must supply actual outcomes and appropriate statistical evidence; missing behavior propensities cannot be filled with invented ones. The ownership architecture is reusable, but its existing sealed receipts cannot be relabeled as a different metric.

The checked Hepta tree contains 12709 entries. The source inventory found trajectory/ledger/evaluation interfaces and authored fixtures, but no admitted new natural-user dataset for this comparison. This is a bounded source finding, not proof that no file or unreviewed branch anywhere could contain data. The independently reviewed Chain archive/COST readers also do not create semantic labels or data-reuse authority.

## Public metadata candidates, not admitted data

[SWE-Gym task metadata](https://huggingface.co/datasets/SWE-Gym/SWE-Gym/blob/bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb/README.md) declares 2438 tasks from 11 Python repositories, with base commits and pass/fail test lists, under an MIT dataset license. The project code separately uses [Apache-2.0](https://github.com/SWE-Gym/SWE-Gym). A future admission still needs exact task/environment revisions, image digests, applicable source notices and an actual task-to-evaluator binding.

[OpenHands-SFT metadata](https://huggingface.co/datasets/SWE-Gym/OpenHands-SFT-Trajectories/blob/4aaa5a4a4b5861f4799d2336908760c190ac3b17/README.md) declares 491 successful message traces and MIT licensing. Its listed schema contains messages only. This success-only collection is not a denominator for all attempted training or unsuccessful trajectories, nor does its schema alone provide a verified join to task outcomes.

[OpenHands-Sampled metadata](https://huggingface.co/datasets/SWE-Gym/OpenHands-Sampled-Trajectories/blob/main/README.md) lists 6055 traces with instance/run IDs, resolved status and test reports. The inspected card does not declare a license; reuse terms remain unresolved and are not inherited from the sibling SFT dataset. No raw rows were downloaded for this work.

These are public software tasks and model-generated traces, not observed natural user traffic through Hepta. [SWE-smith](https://github.com/SWE-bench/SWE-smith) is another external benchmark candidate with generated tasks; it is not a substitute for a natural-user claim. [UCI Dry Bean](https://www.archive.ics.uci.edu/dataset/602/dry%20bean%20dataset) provides measured physical features with a declared CC BY 4.0 license, but it is not an agent-trajectory task. None is admitted by this document.

## Smallest next executable boundary

First add a real native flat-equivalence control using the same actual upstream/feature bytes and the original ridge/head kernels, with both choices, cold serialization and refusal behavior covered. That closes a comparator implementation boundary only. Then bind a concrete new task dataset, feature adapter and evaluator, and freeze the remaining protocol fields before any scientific execution.

A metadata preflight may list missing bindings and refuse execution; it cannot authenticate a source owner, certify a license, fabricate a semantic encoder or issue a product qualification receipt. B12 remains open until independent natural-task/retention/total-cost evidence exists. No synthetic pass can substitute for it.
