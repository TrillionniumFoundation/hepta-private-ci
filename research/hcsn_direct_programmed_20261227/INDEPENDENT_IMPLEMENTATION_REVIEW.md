# Direct-programmed HCSN implementation review

Reviewed on 2026-12-27 by a separate implementation reviewer. Scope: `compile_weights.py`, `compile_campaign.py`, `evaluate.py`, `rules.py`, `edit_rules.py`, and the actual upstream `rsi_stem_20261227/{config,model}.py` implementation. No source mutation, GPU action, remote job or model training was performed by this review.

## Verdict

The CPU construction and three-output discount edit are mathematically consistent with the declared, deliberately limited experiment. The dense tensors genuinely participate in the HCSN forward pass. The twelve output rules are protected affine computations, so their correctness **does not establish a benefit from the HCSN nonlinear branch**, nor general foundation-model capability. The implementation records these distinctions explicitly.

Two evaluator integrity gaps were reported immediately and fixed by the parent before large-model qualification: ambiguous/broadcastable tensor inventories, and insufficient patch semantic/source binding. The updated evaluator was reread to confirm the corresponding guards. These were validation issues, not failures of the authored weight formulas. CPU construction sources and the existing generated tensor identities did not need to change.

## Construction and accounting

For width D, layers L, 32 input coordinates, 12 outputs and all linear biases, the independent count is:

`4 L (D² + D) + 45 D + 12`.

| Preset | L | D | Actual scalar count | FP32 tensor payload bytes | Largest matrix payload bytes |
|---|---:|---:|---:|---:|---:|
| tiny | 3 | 64 | 52,812 | 211,248 | 16,384 |
| 0.1B | 24 | 1,024 | 100,807,692 | 403,230,768 | 4,194,304 |
| 0.5B | 30 | 2,048 | 503,654,412 | 2,014,617,648 | 16,777,216 |
| 1B | 38 | 2,560 | 996,651,532 | 3,986,606,128 | 26,214,400 |

The independent formula agrees with `parameter_manifest` for every preset. Individual NPY files also contain small headers, so payload bytes are not total disk usage. The largest matrix is below the repository's 64 MiB shard boundary.

These counts are allocated, explicitly filled scalar parameters. They are not a count of independent authored facts or learned degrees of freedom: the rule matrix has rank 12 and only 36 nonzero coefficients; the protected input lane has dimension 32; the DCT, projectors, permutations and gains are compact deterministic programs. The manifest correctly reports `learned_parameters = 0`, `training_examples = 0`, and `dense_scalars_are_independent_learned_knowledge = false`.

For orthonormal E, the compiler installs `x E.T`, block residual maps proportional to `P = I - E E.T`, and head `B E.T`. Thus `E.T P = 0`, all block updates remain orthogonal to E, and the head computes Bx in exact arithmetic irrespective of recurrent state. HCSN layer normalization, channel nonlinearities and gates do not invalidate this argument because projection occurs after those transformations. Biases at the input and residual-output sites are zero.

Independent stored-FP32 numerical checks:

| Preset | max abs(E.T E − I) | max abs(E.T P) |
|---|---:|---:|
| tiny | 7.588e-8 | 1.416e-8 |
| 0.1B | 6.098e-9 | 3.607e-9 |
| 0.5B | 3.423e-8 | 2.064e-9 |
| 1B | 1.344e-8 | 1.863e-9 |

These are construction checks; accumulated full-forward error is a separate evaluator result. The independent review does not claim to have executed the GPU model.

## Rule and constrained-edit checks

The independent scalar evaluator and matrix expression agree on the 256 deterministic fixture rows to **1.7763568394002505e-15**. Twelve invalid-domain families were rejected: negative risk, NaN, infinity, excessive magnitude, fractional counts, probability above one, fractional selectors, acknowledgments exceeding sent count, two selected constants, boolean arrays, object arrays, and empty batches.

All three shared-gamma outputs use the same convention:

- continuation: reward + gamma × next_value;
- chosen NDU demonstration objective: the same continuation minus the declared risk/resource/uncertainty penalties;
- Bellman residual: reward + gamma × next_value − current_value.

Consequently gamma 0.95 → 0.975 requires **+0.025**, not a negative coefficient change, on the `next_value` coordinate in all three rows. This is the implemented patch and the evaluator's expected result.

On the existing local tiny artifact, the actual stored-FP32 semantic coefficient changes were 0.02499999610947936, 0.024999992847297023, and 0.02499998922939509 respectively. The maximum deviation from the complete target delta was **1.3192022472671705e-8**. Every untargeted output row remained bitwise identical. The original full-rank anchor test correctly rejected the inconsistent nonzero edit.

The patch is a CPU solution to a fixed finite-dimensional linear constraint. It is not a demonstration that the new policy is better. Repeated/continued edits require a new explicit source-gamma contract; this version intentionally only accepts the literal original parent.

## Integrity findings and resolution

1. **Fixed: duplicate names and broadcastable payload shapes.** The original evaluator collapsed the tensor list into a dictionary and compared names only. A malformed row tensor could pass its own declared shape check and then be broadcast by `copy_` into a square parameter. The revised evaluator rejects duplicate names and checks actual loaded shape, element count and dtype against the model parameter before copying.

2. **Fixed: patch semantic binding.** The original patch loader checked parent identity and parent head hash but did not require the recorded gamma to match its delta, expected three output names, semantic basis hash, or patch compiler source hashes. The revised loader checks all of those fields and exact head shape. Reidentified metadata can no longer silently relabel the same evaluated coefficient change as another gamma.

3. **Fixed during review: preset and rule contract consistency.** The loader now binds layer/width to the named preset, checks 32 inputs and the exact twelve-output head, and requires the current literal rule contract. The compiler already emits the consistent values.

Hashes provide content identity and detect corruption; they are not an authorization signature or a substitute for the repository's runtime admission/owner checks. That is consistent with the artifact's advisory scope and `production_adoption = false`.

## Evaluation interpretation and remaining limits

The evaluation source creates a meta module, loads CPU-authored tensors, disables parameter gradients, enters inference mode, and invokes no optimizer or backward pass. Loading an existing CPU-authored patch onto GPU is inference setup, not GPU training. The CPU compiler/campaign imports did not load `torch` in the independent process.

The call hooks establish that every registered linear site executed once in the baseline pass. They do not establish that all parameters independently improve the task. The alternate-state experiment establishes nontrivial hidden-state dynamics only; rule outputs are deliberately invariant to that dynamics. The direct-affine and no-HCSN ablations are essential controls and the report retains `known_rules_require_hcsn = false` and `nonlinear_dynamic_task_advantage_proved = false`.

The numeric fixture is an implementation qualification set, not independently observed RSI data or an out-of-distribution generalization benchmark. The current state-range check observes returned terminal states for those fixtures. It is not an exhaustive trajectory/state-space theorem. The scalar output domain can exceed legacy Q24 [-8,8]; a future runtime adapter must admit or reject explicitly, never silently clip.

The direct CPU affine baseline and GPU dense-forward wall times involve different devices and workloads. Their raw measurements are useful for the cost of this implementation but should not be described as an architecture speedup benchmark. This review found no false speedup claim in the current report fields.

The remaining foundation blockers are real: source-authenticated encoders; semantically useful learned or otherwise established dynamic features; independently evaluated role heads; memory and context scope; HIA effect-safe runtime binding; and autonomous improvement evidence. Increasing dense materialized width alone does not close those blockers.

## Review evidence identity

Bounded NumPy checks were recorded separately in the working scratch artifact `independent_direct_implementation_checks.json`; no broad training run or new test framework was added. The reviewed construction sources were:

- `compile_weights.py`: `48c68aa1a41d9d38347081a9731798f501ede7cb12121493ee7254c3446a14f8`
- `compile_campaign.py`: `366e419c89b8dd804130cce7aca89e91d361b0c30c98055054028667ec2126ed`
- `rules.py`: `5b9cd15cdb56654cf511734cdc4832c42a3582cb26010c2873260ad29ee498ce`
- `edit_rules.py`: `a14b5e8f558359e7fdae94ae1b75f442fc1466f25ca2714c076be481678b19a8`

The evaluator is intentionally being hardened by the parent during this review. The final campaign should pin its final source digest alongside its results.
