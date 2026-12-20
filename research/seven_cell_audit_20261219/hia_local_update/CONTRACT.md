# Bounded native local learning: diagonal projected LMS

## Scope

This new HIA primitive computes the local squared-loss gradient and the weight
update. Python supplies quantized observations, packs buffers and owns candidate
publication; it does not compute the submitted gradient. This is diagonal scalar
regression in parallel, not a trained GRU, a dense semantic head, or seven-lineage
learning. Runtime/owner admission and task-generalization evidence remain separate.

The program targets the existing `hepta.hia.program.v9` borrowed-buffer ABI and
the pinned direct HIA B3 compiler at `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`.
The hosted service's v8 catalog does not qualify this v9 program. The generated
`.hepta`, compiler/object/library identities and actual calls are build artifacts.

## Operator and ABI

Let Q=4096, S=Q²=16777216, 1≤d≤1024, 0≤k≤12 and D=Q²·2^k.
Weights W are signed int32 in [-S,S]. Inputs X and targets Y are signed int16 in
[-Q,Q]. For each coordinate independently:

    N = W·(D-X²) + S·X·Y
    W_next = clip[-S,S](floor((N+D/2)/D)).

Half ties round toward positive infinity. This equals rounding, to a Q24 grid,
the exact projected SGD step for f(w)=½(wx-y)², w=W/S, x=X/Q, y=Y/Q and η=2^-k.
Projection and rounding commute because the endpoints are integer grid points.
No hidden optimizer state or stochastic source exists; the original weight,
sample and k fully determine the transition. The owner retains its step cursor.

`f0(readbuf source, mutbuf output, mutbuf workspace)->u32` uses:

| Buffer | Exact layout | Maximum bytes |
|---|---|---:|
| source | d little-endian signed int32 old weights | 4096 |
| output | d little-endian signed int32 new weights | 4096 |
| workspace | u64 k, u64 d, d int16 X, d int16 Y | 4112 |

All header, size and coordinate checks precede every output store. Rejection
returns 2^32-1 and leaves all buffers unchanged; success returns 4d. Source and
workspace remain unchanged. The host supplies stable, pairwise-disjoint valid
address ranges and publishes output only after success. An aliasing test cannot
establish that host precondition. This routine provides no I/O or state journal.

## Arithmetic proof

Since X²≤Q²≤D, D-X² is nonnegative. The two magnitude terms are bounded by
S·D≤2^60 and S·|XY|≤2^48. The implementation accumulates signed terms around
O=2^62 using unsigned checked operations. Every eagerly evaluated add/subtract
is strictly between 0 and 2^63. Adding D/2≤2^35 is also in range. O is divisible
by D, so unsigned shift by 24+k implements signed mathematical floor exactly
after subtracting the integer center O/D. The clipped center±S fits this range
because O/D≥2^26. Encoding modulo 2^32 yields the required signed int32 bytes.
Width validation precedes length/index multiplication and every buffer read.

## Numeric learning guarantee and limits

For the same quantized sample, the real projected map is
T_t(w)=clip[-1,1]((1-η_t x_t²)w+η_t x_t y_t). Its Lipschitz coefficient is
α_t=1-η_t x_t² in [0,1]. Therefore Q24 vs exact-real trajectories satisfy

    e_(t+1) ≤ α_t e_t + 1/(2S).

Unrolling gives e_T≤e_0 Π_t α_t + (1/(2S)) Σ_s Π_(t>s) α_t. A uniform
α_t≤ρ<1 yields e_T≤ρ^T e_0+(1-ρ^T)/(2S(1-ρ)). No strict contraction follows
when inputs vanish. Original real-input quantization is outside this comparison.

The loss gradient has magnitude at most 2 on the box, so rounding adds at most
1/S to one-sample loss. Projection optimality and x²-smoothness give, with
δ=T_t(w)-w:

    f_t(W_next/S) ≤ f_t(w) - (1/η_t-x_t²/2)·δ² + 1/S.

The allowance is per coordinate (or their mean); summing d losses requires d/S.
This is an additive numeric descent allowance, not exact monotonicity of every
quantized step, expected test-loss improvement, or absence of forgetting. A task
switch can improve the new teacher while forgetting the old one. Those outcomes
must be measured separately. Independent coordinates do not model interference
among general dense representations or prove a structural differentiation gain.

## Frozen functional qualification

The checker runs actual f0 against independently written exact Fraction SGD,
including both signed ties, projection saturation, all k, late invalid values,
maximum width and deterministic sampled rows. It checks the numeric descent
allowance; then learns a fixed teacher, reverses it with the same observations,
and reports each held-out loss. A separate process resumes from serialized
weights and must match an uninterrupted suffix. These are functional controls,
not independent statistical task seeds or product recovery/adoption evidence.

Build and check use new output directories and record every native call. A failed
run remains a failed original run; neither published summaries nor later fixes
erase it. No performance-superiority or RSI claim follows from this qualification.
