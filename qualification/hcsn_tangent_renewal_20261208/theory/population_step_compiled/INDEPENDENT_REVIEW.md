# Independent review of the complete population step C implementation

## Decision and scope

The reviewed forward and reverse chains implement the existing, full density–refractory-age–boundary-coordinate discretization. I found no remaining equation, matrix-direction, batch-reduction, cache-layout, or returned-partial-state blocker within the validated Python bridge contract. Two memory-safety defects identified during review were repaired before the owner's first numerical execution. A separate compiler-exception evidence defect was then repaired without changing that execution's scientific source identity or results.

This is a source review and independent identity/evidence check. The reviewer did **not** execute a new fit, native model call, numerical timing sample, or cloud job. Numerical measurements below belong to the owner's preserved synthetic validation, not to an independent second performance run. This review does not establish a globally safe raw C API, a continuum PDE theorem, production daemon adoption, or real-audio quality for this new fusion.

## Exact source and result identities

| Role | SHA-256 |
| --- | --- |
| Original synthetic protocol, `PROTOCOL.json` | `4ffd9e06e96b5431bcb83fd6001d8f386f10f6b4d3f9d9b488ceb7e147c50199` |
| Unchanged full-step C, `step_kernels.c` | `6e7eb2e9077ca10b8d5a262e21a96e828af24d8075948b185f723d8569067498` |
| Included three-helper C, `../population_acceleration/kernels.c` | `fef5889214346d214bee6f0dbc910f05dc56d1dfe756686a01ebccfb4c041295` |
| Bridge used by the first successful numerical execution | `d40a64e0a29d8ce5b5ebcfd0e21c3064502d0036280f555fa93dc706ed6e4e77` |
| Numerical verifier, `verify_fused.py` | `f690cca2f7c8db533bb2349ec7f0c68aa10669ec14b9a4c7bd92402ef3d81da3` |
| Original numerical result, `RESULTS.json` | `67fad08df84f456eccc9017a6963022f29d65a1f9c5f9f442622e07302722b94` |
| Current bridge, with compiler evidence repair only | `6b36653b3024065c73fad4c4d7b2a531f495972e5c73da70c98c7df298eccea3` |
| Compiler revision protocol | `cf1199ad5a6f11509a4ebc63683db89bc7f85dd042690fe0d4cdf83187c6031c` |
| Compiler-only verifier | `cfdf28633ba4f1d4b0755674fefcb8e67ac28a1a3792fa084ba220a5918b3d63` |
| Compiler-only result | `ac2d3d6ca497ac10bc307f3bec953f0e94ce1d5783c77f60bad4ffd61da51ca7` |

The exact four producer files of the first numerical execution are retained under `validation_v1_sources/`, bound by its `IDENTITY.json`. Their preservation does not imply that relocating those files by itself makes a runnable alternative source tree: the original relative imports and C include paths still refer to their original layout. The ordinary files retain that layout. The current bridge's changes are confined to `compile_library`; an independent AST comparison of the entire module after removing that one function is equal. All numerical bridge methods retain their original source text and AST.

## Findings repaired during review

### 1. Reverse dimensions could write beyond parameter buffers

The initial bridge obtained `units` from `cache.old.coordinate`, but allocated parameter and parameter-cotangent buffers using `p.units`. It did not validate their equality before entering C. A four-unit cache and internally valid three-unit parameter object therefore allowed C to clear and fill four-element and sixteen-element arrays whose allocated lengths were three and nine. This was a concrete out-of-bounds write/read path, not a numerical tolerance issue.

The bridge now calls `grid.validate()` and `p.validate()`, requires `p.units == units`, and then checks exact shapes of old state, new state, cotangent state, every cache field, parameter arrays, and optional emitted cotangents before constructing the native call. A cell-count, age-count, batch-count, or units mismatch cannot pass those shape checks. The fixed synthetic failure gate reports rejection of the four-unit/three-unit case before C access.

### 2. C-contiguous storage did not ensure double alignment

`np.ascontiguousarray` can return an already C-contiguous `float64` view whose byte offset is one, so its data pointer need not satisfy C's alignment requirement for `double`. The bridge now uses `np.require(array, requirements=['C', 'A'])` after exact dtype and shape validation. The offset-one failure/ABI gate verifies that such a view is copied to aligned storage with its values preserved before C dereference. Newly allocated output and cache arrays are NumPy-owned, aligned `float64` buffers.

### 3. Compiler exceptions lost subphase evidence

The original successful bridge wrote compiler stdout, stderr, and `COMPILATION.json` only after both the compilation subprocess and the compiler-version subprocess completed. A compile timeout or compiler-version exception skipped that evidence. The outer verifier could preserve an overall failure, but could not recover the missing compiler subphase receipt.

The current bridge records compilation and version clocks in `finally` blocks, retains all four captured streams as exact bytes, records a partial native output separately, and rethrows the original exception. A partial file is never described with the success-only `library_sha256`/`library_bytes` fields. If evidence writing also fails, the original exception is retained with an added note. Filesystem/preflight failures cannot promise a writable receipt; that limitation is explicit in the revision protocol.

The owner performed four targeted simulations: compile timeout, compile nonzero exit, version nonzero exit, and version timeout. Each retained the expected exception, streams, partial bytes, hashes, phase, and costs. One actual fresh compile produced the same 24,008-byte library SHA `44861e8c26ebe6ae8ec3f8b8f2dedd058106f9dc0b4c3abef4a5e5b8084761e9` as the first successful compile. The compiler-only verifier prohibits `ctypes.CDLL` through a rejecting mock and records zero native loads and zero model calls. These checks are not replacement numerical or timing samples.

### Pre-execution source lineage

| Bridge stage | SHA-256 | Disposition |
| --- | --- | --- |
| Initial, both ABI defects present | `2d254d5401ba421c8481dcdcc6a41c7636ed6aab50d9200b037c2163ac8f65a0` | Exact 9,641-byte original preserved outside the public scientific source tree |
| Units mismatch repaired | `d9a6a102669304bb020fad7ceaf71e09283909640fb905dfe96f0d4f0382d08b` | Intermediate bridge identity |
| Alignment also repaired | `d40a64e0a29d8ce5b5ebcfd0e21c3064502d0036280f555fa93dc706ed6e4e77` | First successful numerical producer, preserved exactly |
| Compiler evidence repaired | `6b36653b3024065c73fad4c4d7b2a531f495972e5c73da70c98c7df298eccea3` | Current bridge; numerical methods unchanged |

The reviewer inspected the dangerous source and independently verified its preserved hash. The owner explicitly reported that neither dangerous bridge version was compiled or called, and that the two ABI patches were the only edits before the first successful numerical run. This historical nonexecution statement is attributed to the owner; the source diff and retained hashes independently establish the code lineage, not an exhaustive operating-system execution history.

## Forward-chain audit

The reference is `../population_operator/batched_finite_volume.py`, particularly `step` and `step_vjp`, together with the scalar `Grid`, `Parameters`, boundary transform, and reset law in `finite_volume.py`.

The C controller uses receiver-row/source-column weights:

\[
g_i=b_{0,i}+\sum_j W_{ij}J_j+\sum_j B_{ij}b_j+f_i-b_i,
\qquad q_i^{n+1}=q_i^n+\Delta t\,g_i/\tau_i.
\]

Both old and new guarded boundaries are checked. Midpoint boundary, physical boundary velocity, the ALE gap, transformed diffusivity, face velocities, Bernoulli branches, and Scharfetter–Gummel rate directions match the reference. The matrix retains the reference's right-then-left-then-exit addition order. The source from the final refractory bin enters the **right-hand side before** the implicit solve, as required by this discrete model.

The tridiagonal solution can use the same buffer for RHS and result: its forward elimination reads each RHS element before overwriting that element, and backward substitution no longer reads the RHS. The local Bernoulli input/output alias for the negative-Peclet branch is likewise safe because each scalar input is copied before its output is written. Positive finite pivots are checked in the included Thomas helper.

The emitted mass is `dt * exit_mid * new.active[...,0]`; it enters age bin zero, while the other age bins shift by one. No density truncation, mass renormalization, clipping, reduced scalar state, or delay ring was introduced. The old-time flux used in the controller remains distinct from this implicit-step emitted mass, preserving the reference interface rather than silently identifying the two.

## Reverse-chain audit

I independently differentiated the discrete update and matched each path:

- The emitted cotangent includes both the explicit emitted output and new refractory bin zero. Refractory shifts return their cotangents to the appropriate old bins, including the one-bin limiting case.
- The active adjoint solves the transposed tridiagonal system. The released-mass cotangent is the inner product of the adjoint with the reset distribution; the moving-source contribution uses the reset distribution's boundary derivative.
- For interface `j`, the right-rate cotangent is `dt * (adjoint[j+1]-adjoint[j]) * new.active[j]`; the left-rate cotangent uses the opposite adjoint difference and `new.active[j+1]`. The escape cotangent is `dt * new.active[0] * (emitted_bar-adjoint[0])`.
- Bernoulli, Peclet, velocity, gap, midpoint, and boundary-velocity chains retain the correct signs. Old/new boundary contributions have the required `1/2` and `-/+ 1/dt` factors. The controller includes old-coordinate identity and both guarded-boundary mobilities.
- `W` and `B` parameter cotangents are summed across all batch members as receiver cotangent times source flux/boundary. Input flux/boundary cotangents use `W^T` and `B^T`; the source/receiver direction is not transposed twice.
- Shared diffusion, controller-time, and baseline cotangents sum across the batch. The old escape-rate dependence on diffusion and boundary is retained in addition to the midpoint dependence.

These statements establish correspondence of the implemented discrete derivative. They do not assert differentiability of a hard-spike finite-particle process or replace the separate continuum/transient analysis.

## Packed cache and ABI audit

The Python `CACHE_FIELDS` tuple and C enum have the same 26 entries and order. Ten fields have `B*U*(N-1)` elements, three have `B*U*N`, and thirteen have `B*U`, so the packed allocation has `B*U*(13*N+3)` doubles. Its slices do not overlap. The NumPy views retain their common storage owner. Old/new state and forcing remain separate retained objects; source values and source derivatives remain separate cache fields.

The `ctypes` forward and reverse signatures match the C declarations in argument count, order, `size_t`, `double`, pointer, and pointer-table types. Parameter and state lists retain the arrays for the duration of each call. All result arrays are fresh allocations and cannot alias the caller's inputs through this bridge. Native error codes are checked before constructing or returning a new state or tangent. Thus partially filled native output arrays are discarded on a reported error, and cannot be returned as a successful state. The reverse temporary allocation is freed on both Thomas failure and success.

The raw C functions do not validate allocation lengths or checked dimension products themselves. Their safety depends on this bridge contract. A future Rust/public interface must validate bounds, lengths, multiplication overflow, alignment, aliasing, and the exact kernel ABI; matching only a cache-entry count is not a general versioning mechanism. The retained cache also assumes the same parameter/grid values used during its forward pass: same-shaped but stale or forged cache values are not authenticated by `StepCache`. Cache objects are an internal differentiation tape, not a portable model or untrusted state format.

Finite shape/domain checks and positive pivots are not a proof that every arbitrary finite floating-point magnitude remains representable. The inherited reset helper and reverse arithmetic do not provide a complete output-finiteness scan for all extreme inputs. The declared fixed-grid, bounded model validation passed; production admission should explicitly bound states/parameters and reject nonfinite outputs rather than generalizing that result to all possible finite arrays.

## Recorded synthetic evidence and limits

The original `RESULTS.json` reports all specified checks passed. It covers 4.375 refractory cycles for the generic case; all 26 cache arrays; full state, forcing, and shared-parameter cotangents; the complete synthetic encoder–population–C/h–head chain; and two optimizer updates with an identical wrapped minibatch prefix.

| Recorded check | Result |
| --- | --- |
| Largest scaled cache discrepancy | `2.0715851347311506e-13` |
| Generic maximum mass drift | `1.9984014443252818e-15` |
| Generic minimum active/age mass | `0.003215218087960005` |
| Largest scaled full-chain parameter-gradient discrepancy | `5.666599692654008e-15` |
| Full-chain joint theta/input/initial-state FD error, step `1e-5` | `6.349279435546862e-11` |
| Largest absolute difference after two synthetic optimizer updates | `6.246392292297287e-14` |
| Three-helper full-chain median CPU | `0.23854836599999985 s` |
| Fused full-chain median CPU | `0.20481710500000005 s` |
| Ratio, three-helper / fused | `1.1646896678868681` |
| Retained root-buffer bytes, all three implementations | `190626336` |

The report retains all finite-difference step sizes: the full-chain error is approximately `8.56e-11`, `6.35e-11`, and `1.82e-9` at steps `1e-4`, `1e-5`, and `1e-6`. The single listed step in the table is not a claim that every step yields the same error. The two-update admission clock is deterministic test machinery; its actual execution CPU/wall cost is separately recorded. It is not a new 30-CPU-second real-audio run.

There are only three alternating timing pairs at the fixed synthetic shape. The measured gain is an incremental implementation result on that CPU and shape, with **no retained-tape memory gain**. It is not evidence of end-to-end large-model training superiority, a speed guarantee on Colab, or an additional real-task result. The original numerical execution and the compiler-only revision remain separate evidence objects.
