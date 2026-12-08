# Complete population step and reverse in C

This is a separate POSIX CPU implementation candidate for the **same complete population model**. It replaces the private batch module's `step` and `step_vjp` with one native call each. The active density, deterministic refractory age distribution, guarded boundary coordinate, all 26 public cache fields, analytic channel readout, and original training interfaces remain present. There is no finite-scalar closure, changed objective, shortened trajectory, ring buffer, or reduced tape in this candidate.

The first prospective synthetic execution passed the numerical, gradient, conservation, optimizer-prefix, and rejection gates. Its median complete forward-plus-reverse CPU time was **0.204817 s**, versus **0.238548 s** for the already validated three-helper C backend: **1.164690×**, or about **14.1% less CPU** for that measured operation. Both retained **190,626,336 bytes** of tape root buffers. This is a small local implementation result, with three samples per backend; it is not an observed improvement in real audio training, equal-quality convergence, or model accuracy. No additional real-data fit or evaluation was run for this candidate. See [RESULTS.json](RESULTS.json) for the original measurements and [PROTOCOL.json](PROTOCOL.json) for their frozen scope.

## Implementation and mathematical contract

`step_kernels.c` includes the unchanged `population_acceleration/kernels.c`, retaining its exact Bernoulli branches and derivatives, normalized reset source and boundary derivative, and positive-pivot tridiagonal solver. The new forward call computes the controller and guarded boundary, midpoint ALE geometry and velocity, diffusion/transport rates, implicit active-mass solve, emitted mass, and full refractory-age shift. The reverse call differentiates the same retained computations, including the transpose solve, age return, reset displacement, geometry, diffusion, controller time, baseline, both feedback matrices, forcing, and initial state.

For batch size B, units U, active cells N, refractory bins M, and time steps T, the retained full-age implementation has work `O(T B (U N + U M + U²))` for dense feedback. Its age shift still copies `O(B U M)` values per step. The stored state/cache tape scales as `O(T B U (N + M))`, apart from parameters and other model arrays. Fusion removes Python and foreign-function call overhead; it does not remove these state variables or their discretization cost. A subsequent ring/tape design would need its own identity and validation.

The bridge loads private copies of the frozen modules, substitutes only their two step functions, and connects the private audio module to that batch implementation. Imported reference bindings remain unchanged. It validates grid/parameter contracts and exact array shapes, and supplies aligned, contiguous `float64` storage. Strided or unaligned views are copied without changing their values. A reported native error raises before partially computed output is returned.

This is a managed research interface. Reverse requires the matching forward cache and unchanged parameter values; the wrapper validates its shape, but does not cryptographically bind the cache to those values. The raw C pointer API does not independently prove allocation lengths or integer-product safety. Neither this revision nor the original arithmetic adds an exhaustive output scan for all extreme finite inputs. Untrusted raw pointers, arbitrarily corrupted caches, or claims about every representable finite input lie outside the checked contract. These production-hardening boundaries are not numerical successes claimed by the synthetic gates.

The C arithmetic uses C11; the shared-library and `resource` bridge is explicitly **POSIX-specific and actually checked on Linux**. No Windows support is claimed. The existing compiler is used without installation:

```text
cc -O3 -std=c11 -fPIC -shared -fno-fast-math -ffp-contract=off step_kernels.c -lm -o <outside-source>/fused.so
```

The observed compiler was `cc (Debian 14.2.0-19) 14.2.0`. The 24,008-byte native output had SHA-256 `44861e8c26ebe6ae8ec3f8b8f2dedd058106f9dc0b4c3abef4a5e5b8084761e9`. Native outputs are retained outside the source tree; they are not portable scientific inputs or tracked repository blobs.

## What the first execution checked

The generic calculation used three examples, four units, 16 active cells, eight refractory bins, and 35 steps, covering 4.375 refractory periods. It used dense feedback, heterogeneous physical parameters, and cotangents at intermediate states as well as the final state. The complete audio-shaped calculation retained 120 steps, the learned encoder, moving-boundary population, analytic C/h readout, and head, but used only synthetic tensors and synthetic targets.

| Check | Observed result |
|---|---:|
| Largest scaled error over all 26 cache fields | 2.0715851 × 10⁻¹³ |
| Largest scaled intermediate-state error | 2.0134341 × 10⁻¹⁶ |
| Largest scaled initial-state cotangent error | 3.2089763 × 10⁻¹⁵ |
| Largest scaled physical-parameter cotangent error | 1.9704635 × 10⁻¹⁶ |
| Forcing cotangent scaled error | 3.2752907 × 10⁻¹⁶ |
| Joint initial-state/parameter/forcing finite-difference error, h = 10⁻⁴ | 5.2052251 × 10⁻¹² |
| Maximum mass drift over the generic trajectory | 1.9984014 × 10⁻¹⁵ |
| Minimum active/refractory mass in that trajectory | 0.0032152181 |
| Largest scaled complete encoder/population/channel/head error | 5.6665997 × 10⁻¹⁵ |
| Joint full-chain parameter/input/initial-state finite-difference error, h = 10⁻⁵ | 6.3492794 × 10⁻¹¹ |
| Largest parameter difference after two matched synthetic updates | 6.2463923 × 10⁻¹⁴ |

The receipt retains every registered finite-difference step, including the larger roundoff error at the smallest step. The optimizer check called the unchanged original fit helper with exactly two synthetic updates per backend and a deterministic **test-only admission clock**. Thirty-seven synthetic examples with batch size 32 exercised the wrapped second minibatch. Actual validation time was recorded separately; the artificial clock was not reported as a performance measurement.

Nine rejection/ABI cases covered nonfinite active mass, negative refractory mass, both old guard endpoints, a newly crossed guard, nonfinite forcing, a nonpositive reverse pivot, a mismatch between cache and parameter unit counts, and a C-contiguous but unaligned view. A fused guard rejection also passed through the original fit failure handler, retained the exact initial parameter state, and admitted zero updates.

Before this first execution, independent review identified and corrected two ABI defects: reverse did not reject a `U=4` cache paired with `U=3` parameters; and C-contiguity alone did not guarantee an aligned `double*`. Both fixes were present in the first successful producer and its nine-case validation. They are not numerical successes attributed to an earlier unsafe implementation.

## First-execution costs and uncertainty

All six registered complete-chain timing samples are retained. Each includes the learned encoder, full population forward, C/h readout, head, full reverse, and tape release at `B=32, U=12, N=32, M=60, T=120`. Optimizer updates, imports, compilation, and validation are outside each sample and included separately in the utility accounting.

| Sequence | Backend | CPU seconds | Wall seconds |
|---:|---|---:|---:|
| 1 | Three-helper C | 0.243195 | 0.250642 |
| 2 | Complete-step C | 0.195469 | 0.195638 |
| 3 | Complete-step C | 0.245375 | 0.245371 |
| 4 | Three-helper C | 0.238548 | 0.239185 |
| 5 | Three-helper C | 0.227445 | 0.227442 |
| 6 | Complete-step C | 0.204817 | 0.204829 |

The sample variation is visible, including one fused sample slower than either neighboring comparator sample. The median ratio is descriptive; this small check does not provide a stable throughput confidence interval. It must not replace the separately observed stage-two three-seed training outcomes or be multiplied into a promised training speedup.

The original utility used **7.957109 parent CPU seconds + 0.346895 compiler/other child CPU seconds = 8.304004 total CPU seconds**, with **6.879281 wall seconds**. This includes imports after its first clocks, frozen-source validation, one fresh compilation and loading, all numerical and rejection checks, four total synthetic optimizer updates, model construction, and all six timed calls. It excludes source authoring/review, interpreter startup before those clocks, and final receipt serialization. Imported numerical libraries can use CPU before thread limits take effect; aggregate CPU need not equal wall time. Constructing the three seeded models and their fixed initial law/channel centers cost 0.014291 CPU seconds; native/private-module loading cost 0.005614 CPU seconds.

The tape-root count is neither a measurement of process RSS nor a new memory reduction. Density, age, and every original cache field are still retained. This candidate leaves the observed feature conditioning and statistical quality limitations of the real audio experiment unresolved.

## Source revisions and compiler failure evidence

The original `RESULTS.json` is immutable, SHA-256 `67fad08df84f456eccc9017a6963022f29d65a1f9c5f9f442622e07302722b94`. Its exact four producer files are preserved under `validation_v1_sources/`, with their identities in [validation_v1_sources/IDENTITY.json](validation_v1_sources/IDENTITY.json). They are archival source bytes, with the original dependency roles resolved from this qualification tree; the nested copies are not a second standalone runnable package.

After that execution, review identified a compiler-observability gap: a compiler timeout or a failing `cc --version` query could raise before the per-compiler receipt was saved. Only `compile_library()` was revised. [COMPILER_RECEIPT_REVISION_RESULTS.json](COMPILER_RECEIPT_REVISION_RESULTS.json) binds the new bridge to its exact protocol and records:

- Identical source segments and ASTs for all 13 non-compiler functions/methods, and an identical whole-module AST after excluding `compile_library`.
- Identical C bytes, included helper C bytes, flags, and compiler-command assignment AST.
- Four simulated subprocess failures: compiler timeout, compiler nonzero exit, version-query nonzero exit, and version-query timeout. Each preserved the original exception, four stdout/stderr files and hashes, actual accounting fields, and a clearly unsuccessful partial native output.
- Exactly one fresh actual compilation, producing the **same native binary SHA** as the first execution. No native library was loaded and no model was called.

The targeted revision utility cost **1.157048 parent CPU + 0.368683 child CPU = 1.525731 total CPU seconds**, with **0.612225 wall seconds**, through its final checks before JSON serialization. These are additional compiler-evidence development costs. They are not another model timing sample and do not supersede the original performance result.

The revised compiler function retains subprocess output in `finally`, reports failure phase/type and parent/child costs, and does not return a successful library record after an error. If evidence storage itself fails, it preserves the original exception and attaches the evidence-write exception type. Unwritable storage and preflight failures before a compiler attempt cannot promise a successfully written receipt.

## Reproduction and next decision

The already recorded model measurements are sufficient for this candidate's current decision. The following compiler-only command is available from the qualification root, with a fresh work directory outside the source tree:

```bash
python -B theory/population_step_compiled/verify_compiler_receipts.py \
  --work /tmp/hcsn-fullstep-compiler-check \
  --output /tmp/hcsn-fullstep-compiler-check.json
```

The current `verify_fused.py` is the original verifier, but it imports the revised bridge when run from this directory. Such a run would be a **new** complete validation with a new producer identity; it would not recreate the original receipt's bridge identity. To reproduce the v1 producer, restore the four archival files to their original relative roles in a separate checkout, retaining all frozen dependency hashes. No new complete model validation or real-audio fit was performed after the compiler-only revision.

The next model experiment, if separately authorized, requires its own frozen scientific protocol and full accounting. This directory establishes a correct candidate within its stated contract and a limited measured complete-chain improvement; it does not close the remaining accuracy, conditioning, training-time, or continuum-convergence questions.
