# New rational RN-even binary32 head: definition, arithmetic proof and integration scope

## Result and evidence boundary

This package defines a new profile, **hepta.head-rational-rne-binary32.v1**. Its Rust implementation uses only u32/u64/i64 integer arithmetic to implement finite binary32 addition, multiplication and division with round-to-nearest, ties-to-even (RN), gradual underflow and signed zero. It has no hardware floating operation, fused multiply-add, transcendental library, MKL dependency or process floating-mode dependency.

This is a source-qualified reference backend and a fully executed pure-JS exact comparison. It is **not yet a compiled or executed Rust artifact**, an installed HIA operator, a model-training result or a qualification of any historical J1/J2/J4 MKL run. The old MKL uniform bridge remains OPEN.

Frozen definition: PROTOCOL.json, Git 8ab8836dc1824ebf52fd323d1664c7aaeebf2f1f. Rust source: 9130f005a04c4a9310514c0ed3fd37c7aa79f686. Independent source/math peer: 635303f932ebd487c52d74d1b2bba7a1bc4b41a4; independent small peer result e4263b0ac5414cd27462ca12cc6c19e2da696f0c. The peer did not execute Rust or the complete head fixtures.

The source owner executed 24,905 core checks (16428 ordered boundary primitive comparisons, 6144 deterministic primitive comparisons, activation and algebra/control checks) and 76,969 fixed-parameter checks. All four complete 3072-coordinate head responses match the independent exact oracle, totaling 12,288 compared output words. The large fixed-parameter check count also includes each original parameter's finite/range checks; it is not a count of trained models or proof obligations. Core result e70d5083afec9edc63d18765e1ea2f8c1a4ac94f; complete head result 72b7660de0c172c05fb4bf6326c55682768b3036.

## 1. Exact rational activation

Let a=9/8, t=x^2, D=27+9t and

r(x)=x(27+x^2)/(27+9x^2).

D is positive for every real x. Direct polynomial differentiation gives

r'(x)=9(t-9)^2/D^2 >= 0,

delta(x)=r'(x)-(1-r(x)^2)=t(t-9)^2/D^2 >= 0.

Furthermore,

9(t+3)^2-(t-9)^2 = 8t^2+72t >= 0

for t>=0, so delta(x)<=x^2/9. These exact polynomial identities are independently recomputed as coefficient arrays in core checker 03f16f186ae6cb544668066323227781b340ccf4.

For x>=0, y(x)=tanh(x), e=r-y satisfy

e' + (r+y)e = delta,   e(0)=0.

The integrating-factor representation proves e>=0. Since r+y>=0, its exponential kernel is at most one, hence

0 <= r(x)-tanh(x) <= integral_0^x s^2/9 ds = x^3/27.

At x=a this is 27/512, strictly below 3/32. Oddness of r and tanh gives the absolute-error bound on negative x. It does not assert that the *rounded* approximation is always an upper approximation.

The rational function is increasing, |r(x)|<=|x|, and r(a)=603/728<7/8. No floating approximation to exp or tanh is used in the verifier.

## 2. Six separately rounded binary32 operations

The profile is exactly:

t = RN(x*x)
p = RN(27+t)
n = RN(x*p)
q = RN(9*t)
d = RN(27+q)
out = RN(n/d)

All constants are exactly binary32: 9=0x41100000, 27=0x41d80000, a=0x3f900000.

Let d0=2^-18. On this domain all exact results and rounded intermediates are strictly smaller than 64 in magnitude. A deliberately loose absolute bound d0 covers each RN error, including subnormals. One can establish this before using any propagated error estimate: square<2, numerator factor<30, numerator<34, denominator term<19, denominator<47, quotient<2.

Relative to the unrounded rational expression, the respective absolute accumulated errors are:

- square: d0;
- numerator factor: 2d0;
- numerator: (1+(9/8)*2)d0 = 13d0/4;
- denominator term: 10d0;
- denominator: 11d0.

The actual rounded square is nonnegative. RN is monotone; 27 and zero are exactly representable. Therefore the actual denominator is at least 27. This lower bound follows from arithmetic semantics, not from the 11d0 absolute error estimate alone.

With N=x(27+x^2), D=27+9x^2, |N/D|<=9/8, the quotient perturbation before its last rounding is at most

[13/4+(9/8)*11]d0/27 = 125d0/216.

After the final rounding the bound is 341d0/216 < 2d0 = 2^-17. Thus

|out-tanh(x)| <= 27/512 + 2^-17 < 3/32.

Also |out| <= 603/728+2^-17 < 7/8 < 1. Both endpoint words and their signs are admitted; the next larger-magnitude binary32 word is rejected. Negative zero remains negative zero through this six-step activation.

## 3. Whole-ball sequential affine bound

The fixed original image head has W in R^(3072x16), a nonzero bias and shared whole-checkpoint radius ||theta-theta0||_2<=1/8. The certificate applies to the original whole theta ball, not to a larger independent ball per row.

The actual THETA0 extraction was verified against the whole original 3,308,492-byte object before slicing:

- original Git 3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4;
- original SHA256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8;
- exact byte interval [1176012,1384908), 208896 bytes;
- extracted head SHA256 1e7ae59747d0a083c46c889c2239e1ea3a63f2cddc14f44d2814dfe09bad115a.

The layout is 49152 little-endian W words followed by 3072 bias words. All 3072 bias coordinates are nonzero. Parameter checker 4bcef35ff97dcd9accee365f00f5655892568dae independently recovered

max_i ||W0_i||_1 = 977242829/2147483648,

||b0||_2 <= 1263/16777216.

For every cube input u in [-1,1]^16, Cauchy-Schwarz on the *augmented* row and the same full theta ball yields an edit contribution at most sqrt(17)/8 < 33/64. Hence

|b_i|+sum_j |W_ij u_j| <=
977242829/2147483648 + 1263/16777216 + 33/64
= S = 2084700749/2147483648 < 1.

The reference affine starts with bias, then performs exactly sixteen rounded products and sixteen rounded additions in index order. With u32round=2^-24 and eta=2^-150, the all-finite RN absolute/relative error model is

|RN(z)-z| <= u32round*|z|+eta.

The standard product expansion for at most 32 rounded operations gives

gamma32 = 32*u32round/(1-32*u32round) = 1/524287.

All 32 additive eta terms can conservatively be bounded by 2^-144, because their subsequent amplification is below two. Therefore

|affine_RN-(W_i u+b_i)| <= gamma32*S+2^-144 < 2^-18 < 1/32.

The same bound using partial absolute sums gives a non-overflow bootstrap: every partial sum is below S+2^-18<1, products below S, and all intermediate operations are finite. This is not an assumption that infinity is rounded back into a finite word.

The innovation words are independently RN-encoded exact (2j-15)/240, j=0..15; their maximum magnitude is 1/16. If |h_j|<=1, monotonic RN and the exactly representable endpoint 17/16 imply |RN(h_j+sigma*delta_j)|<=17/16<9/8. The inner rational activation maps these values into (-7/8,7/8). Sigma zero leaves the already validated cube input unchanged.

Consequently the outer head always receives a cube input, and its affine output lies in the activation domain. The final head deviation from tanh(Wu+b), for the *same admitted private cube input u*, is less than

1/32 + 3/32 = 1/8.

There is no need to approximate the entire preceding encoder or accumulate a hidden-state error: the previous whole-ball geometric statement allowed every cube input. However the caller must still establish that its actual input belongs to that cube.

The earlier real-head/codec geometry package fb883618db6c59411bf50783a8b96cd4b28fc2f7 can therefore use this new profile to instantiate its A/T sufficient conditions once the new executable is qualified and its parameter/codec/state contracts are bound. This does not retrospectively instantiate the missing A/T facts for old MKL. A new experiment still needs its registered codec, target, exact full-theta admission and execution identity. It does not obtain a quality improvement merely by making its arithmetic certifiable.

The same uniform argument permits any simultaneous allocation controller whose calls retain this identical head, whole theta ball and cube interface, including the formal J4 head conditions. Allocation weights do not appear in this all-cube bound. No conclusion is asserted for an architecture that bypasses the head, changes its parameter domain, or combines outputs through a different codec. Historical J4 execution is unchanged.

## 4. Integer implementation correctness argument

Finite binary32 values are decoded as (-1)^s*m*2^e. For normals 2^23<=m<2^24 and -149<=e<=104; for subnormals 0<=m<2^23 and e=-149. NaN and infinity are rejected before arithmetic.

### Encoding

For a nonzero exact integer magnitude n*2^e, highest-bit position k determines its real binade k+e. Normal values round n to 24 significant bits. A carry of 2^24 increments the binade; values that round beyond the greatest finite binary32 are explicitly rejected. Values in the largest finite binade which round to its last finite word remain accepted.

For subnormals, the only target spacing is 2^-149. right_even uses exact quotient, remainder and half-unit comparison. A right shift of 64 compares against 2^63; a larger right shift rounds every u64 magnitude to zero. Shifts of zero are handled separately. A rounded subnormal mantissa of 2^23 is the smallest normal encoding. Underflowed zero retains the sign.

### Addition

If the decoded exponent gap is at most 32, exact alignment needs at most 56 bits per aligned mantissa; the signed sum has magnitude below 2^57, safely inside i64. Only one output encoding rounds the exact result.

If the gap exceeds 32, the smaller magnitude is below 2^-9 times the larger normal's upward ulp. Even at a power-of-two boundary, the nearest backward midpoint is one quarter of that upward ulp. Adding or subtracting the smaller operand therefore cannot change RN of the already representable larger operand. The larger operand cannot be subnormal in this branch because no smaller exponent below -149 exists.

Exact nonzero cancellation yields positive zero. Two negative zeros yield negative zero; other zero sums obey RN signed-zero semantics.

### Multiplication

A product of two at-most-24-bit mantissas is below 2^48 and exact in u64. Exponents are added and the encoder performs the only rounding. Zero sign is XOR, including underflow.

### Division

For nonzero magnitudes, first determine k=floor(log2(ma/mb)) by bit lengths plus one exact comparison. It lies in [-24,23]. For a normal result, scaling ma by 2^(23-k) produces a numerator below mb*2^24<2^48. Exact integer quotient and remainder determine nearest-even; comparing remainder with denominator-remainder avoids doubling overflow. A rounding carry is packed exactly by encode, without a second lossy rounding.

For a subnormal result, round ma*2^(ea-eb+149)/mb to an integer. The branch condition bounds any nonnegative left shift to at most 47 and the shifted numerator below 2^47. If its exponent is negative by more than 24, ma<2^24 proves the quotient is strictly less than one half, so signed zero is exact RN. Otherwise denominator shifting is at most 24, below 2^48. This includes exact half-min-subnormal ties and a carry to the smallest normal.

Division by either signed zero is explicitly rejected; numerator zero retains XOR sign. Integer denominators used internally are nonzero.

### Scope of this proof

This is an all-input case argument tied to the complete Rust source, supported by an independent source peer and exact finite comparisons. It is not a proof-assistant-checked compiler refinement theorem. Native compiler, integer machine semantics and test execution still require ROOT qualification. No property of a hardware floating kernel is assumed.

## 5. Exact oracle and meaningful discriminators

The independent oracle 73f1a54100fbd54d31e521007cb88a7853704537 decodes binary32 into normalized arbitrary-precision rational numbers. Its rounding is a binary search over the ordered finite binary32 words, followed by an exact midpoint comparison and even-word choice. It does not use the implementation's mantissa-alignment, quotient-scaling or rounding routines. It also does not use Math.fround, native float multiplication/division for the model, exp or tanh.

The production-algorithm JS mirror e785e79d5cad7de821195383bd75362a0a4eb749 explicitly checks u64/shift/i64 bounds. The independent comparisons are functional evidence, not exhaustive enumeration of all 2^64 operand pairs. The algebraic identities and constants are checked exactly.

Two small controls distinguish this profile from tempting substitutes:

1. Bias zero and terms (1/4,2^-26,-1/4), remaining terms zero, with unit inputs. Sequential RN is +0. Exact or widened accumulation followed by one rounding is 2^-26, word 32800000.
2. a=1/4+2^-25, b=1-2^-23, bias=-1/4. A rounded product followed by rounded addition yields +0. One fused rounding of the exact product+bias yields -2^-48, word a7800000.

These are profile discriminators, not retrospective failures of another profile. Existing task_head_native.rs at de86c6716dc495f257f16b3f17fea66d13f7b232 explicitly accumulates f32 inputs in f64 under f32-io-f64-accum-gelu-erf-v1. Its behavior is therefore not substituted as qualification for this sequential RN profile.

## 6. Fixed-byte interface, rejection and native candidate

The safe Rust entry run_bytes(parameters,request,response) takes:

- parameter extent 208896, fixed W then b layout;
- request extent 72: ASCII HRF1, signed sigma i32 little-endian, 16 little-endian binary32 words;
- response extent 12292: ASCII HRO1 then 3072 little-endian binary32 words.

Sigma is restricted to -1,0,1; each h is finite and in [-1,1]; every parameter is finite and has magnitude<=4. These local shape/range checks do **not** replace the mandatory checkpoint digest and original full theta-ball admission.

All result coordinates are computed into a private array before the first response write. Every returned Error therefore leaves response bytes unchanged, including an error on the last bias/output. The Rust interface uses safe slices and explicit little-endian conversion; it is not an extern raw-pointer ABI.

Five standalone, dependency-free Rust test methods have been prepared in 2c565897c55031298b7f36e31b0866a619720ef4:

- 2580 exact primitive fixture rows;
- 583 activation/domain fixture rows;
- the two operation-order/FMA discriminators;
- four complete original-head response fixtures;
- extent, magic, sigma, nonfinite/range and late-failure response-preservation checks.

No test method, rustc invocation or formatter was executed here. ROOT owns the bounded native carrier, compiler identity, resource enforcement, full logs and actual formatter workflow. This package provides every source/fixture byte and expected output; it does not fabricate an H process request or job result.

## 7. Actual Hepta/HIA capability and the remaining port

Capability sources were read at fixed Hepta 722e00d07d10ecc9546f5f2ec8a0de9733781fb5 and runtime 8c6d6868ac682a50ccdadefa6ea1dcbd0ef0bee0. They are copied as immutable private evidence. This is a fresh scoped capability study; it is not added to the fixed-22e9 full-repository semantic coverage ledger.

Current primitive Core schemas have integer/bool/unit and resource types, not general f32/f64/u128 scalar operations. Their native x86-64 emitter supports u64 checked division/remainder, checked shift counts, integer arithmetic/bit operations, loops by branch/jump, internal calls and byte buffers. This makes the present u64 arithmetic **expressible as a new Core implementation** without adding a floating primitive. Leading-zero count can be replaced by a maximum-64-iteration integer bit-length loop. A checked shift checks the shift count; the no-discarded-high-bit bounds must still come from this algorithm's arithmetic argument.

The existing borrowed-byte native profile is hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1. It permits readbuf/mutbuf and one u32 result, expands each loan to pointer+u64 length, bounds extent at 1 MiB and supports at most eight ranges. Our three extents fit. A future Core entry can have (readbuf parameters,readbuf request,mutbuf response)->u32, explicit status returns, a temporary owned output buffer and one final copy. Four byte loads/stores can implement every 32-bit little-endian word without over-reading a final four-byte word using the u64 memory operation.

The actual direct emitter's imported native symbols are closed to abort/calloc/malloc/free/memset/memcpy/memmove. Therefore this existing exported-byte facility does **not** let a Core program import the new Rust head arbitrarily. Either a qualified Core port must be emitted through the existing admission path, or a separately reviewed host tool/ABI integration must call the Rust slice adapter. The proposed interface document does neither silently.

The module-interface source explicitly reports MCP_available=false and backend_refinement_proved=false. The runtime catalog contract validates bounded tool schemas; its own header says it is not a HIA semantic verifier. Runtime documentation selects a development compiler revision d5e29598, distinct from the inspected Hepta main. No claim of installed compiler identity, successful hia_emit, host dispatch or native termination quota follows from this source study.

HIA is useful here as a typed, bounded-interface control/implementation language with explicit integer semantics, ownership and provenance. This package does not supply full tensor AD, GPU training, a registered numerical primitive, an accepted HIA Core head, or a large-model quality result. A source-qualified Rust reference is now available to serve as the exact target for that next implementation and native comparison.
