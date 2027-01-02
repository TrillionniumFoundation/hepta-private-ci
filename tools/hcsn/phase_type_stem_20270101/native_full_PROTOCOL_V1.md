# Full HIA phase step: qualification protocol v1

This protocol is fixed before the first compilation or execution of the new
candidate. It qualifies a finite numerical profile, not a daemon, owner,
deployment, learning method, performance advantage, or RSI system. Historical
scalar-kernel and 12,000-trajectory identities remain separate and unchanged.

## Source and parameter identity

- Compiler: Hepta `809f3523b585a33f2229db941de052cce9b35be8`.
- Backend implementation SHA256:
  `9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991`.
- Frozen binary64 reference SHA256:
  `84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae`.
- Existing phase_step.hepta SHA256:
  `ff8b0e022ae146dbf08920e39cf7c48ba4ebbc869c8f087525b2775b52277172`.
  All its function bodies are reused unchanged; only the program header and
  export declaration differ in the new assembled program.
- Two-sensor 17-F32 Rust fixture SHA256:
  `238dbd13f52faa94295f53cbb07bba3754614f5d297903badf8b01ee503ebf4a`.
- Independent seven-event SciPy fixture SHA256:
  `8f6083d0324426c19159dd2b4383b505a83bf6174fa2122b8a27f3391717ac44`.

## Numerical and byte contract

One borrowed C entry takes `(input_ptr,input_len,output_ptr,output_len)` and
returns a packed u64 status (ABI status in the high 32 bits, Core status in the
low 32 bits). Input is exactly 200 bytes, output exactly 72 bytes, maximum loan
extent is 256 bytes, and input/output must not overlap. Only live, allocated
ctypes buffers are used by the controls; pointer provenance is not proved.

The 25 little-endian input u64 words are: prior F64 bits (4), rate F32 bits (1),
sensor-major emission F32 bits (16: negative then positive, four phases each),
observation codes (2: 0 negative, 1 absent, 2 positive), elapsed microseconds,
and forecast horizon microseconds. F32 words must have zero upper 32 bits.
Output contains posterior F64 bits (4), evidence (1), forecast F64 bits (4).

Prior components are finite in [0,1], canonical positive zero only, and their
left-associated sum differs from 1 by at most 1e-12. Rate bounds are the actual
positive F32 bit patterns obtained from 1e-6 and 1e6, inclusively; no comparison
against an exact-decimal F64 lower bound is allowed. Emissions lie inclusively
between F32(2^-24) and F32(1-2^-24), are exact F64 complements per phase, and
obey the Rust profile's two phase-group symmetry. Elapsed/horizon are integers
in [0,2^53-1]. The owner is responsible for checked absolute time subtraction,
first-event anchoring, generation/source identity and event admission.

The native program consumes these actual F32 bits, converts microseconds,
constructs positive Poisson residues through order 32 at scaled a<=0.5,
normalizes, applies at most seven cyclic convolution squares, propagates the
four-state prior, applies two observations and normalizes by their joint
evidence, then computes a read-only forecast. All floating operations use the
frozen software binary64 helpers with round-to-nearest ties-to-even, no FMA.
At a>=40 the transition is uniform. A zero horizon returns the posterior.

The frozen division helper requires numerator<=denominator. Time conversion
therefore uses n=rate*micros; n>=40,000,000 selects the cutoff, otherwise
a=(n/64,000,000)*64 and a is checked against 40 again. In this domain the
power-of-two rescaling is exact and all nonzero quantities are normal F64.

Output is written only after all guards and numerical checks succeed. Every
rejected call must leave the output sentinel unchanged; every call leaves its
input unchanged. Python transports words and makes exactly one numerical FFI
call per step; no transition, observation, normalization or forecast loop is
hosted in the adapter.

## Fixed finite positive controls

1. Replay the existing independent seven-event fixture. It uses rate 1.25,
   actual F32 accuracies .62/.93, a high absolute anchor 2^63+17, one-microsecond
   gaps, missing and conflicting readings, cutoff boundaries and a 300,000-us
   horizon. Only its checked integer deltas enter the numerical ABI.
2. Rates are actual F32 values of [1e-6,.001,1,1.25,1e6]. For each rate use
   elapsed 0, 1, 2^53-1 and floor(a*1e6/r)+{-1,0,1} for
   a in [.5,1,2,4,8,16,32,40], discarding out-of-range and duplicate integers.
   Sort elapsed values. Use phase-0 basis prior, horizon=elapsed, and cycle
   lexicographically through the nine observation-code pairs by case index.
3. At rate 1.25, elapsed 400,001 and horizon 300,000, use uniform, phase-1 basis,
   and [.4,.1,.3,.2] priors with all nine observation pairs.
4. Use two identical extreme sensors with accuracy F32(1-2^-24), complement
   F32(2^-24), prior [.4,.1,.3,.2], elapsed 1 and 2^53-1, horizon 300,000, and all
   nine observation pairs.
5. The independent matrix oracle directly assembles a column generator and
   uses SciPy expm when a<=80. At a>80 it uses the analytic uniform limit with
   entry error <=.5*exp(-a)+.25*exp(-2a); these cases are explicitly counted.
   This avoids claiming reliable conservation from expm at enormous a.
6. A separate host F64 transcription of the frozen Rust operation order is a
   secondary comparison only. It is not an executed Rust-binary qualification.

Acceptance: maximum absolute error <=2e-11 for every posterior component,
evidence, and forecast component against the independent oracle. All results
must be finite and nonnegative and vector sums must differ from one by <=1e-12.
Report all bit differences against the host transcription; do not require or
claim cross-runtime bit equality. No timing or speed threshold is imposed.

## Fixed rejection and ABI controls

Exercise prior NaN, infinity, negative zero, negative component, component>1,
all zero and bad sum. Exercise rate values immediately outside each allowed
F32 bit boundary, NaN, negative and nonzero upper 32 bits. Exercise emissions
outside each bit boundary, invalid complement, and complement-preserving but
invalid phase grouping. Reject observation code 3 and elapsed/horizon 2^53.

Reject input lengths 0/199/201, output lengths 71/73, extent greater than 256,
and overlapping input/output. Include one valid disjoint input/output pair
inside a single allocation. All allocations are genuine, appropriately sized
objects. Check packed nonzero status and unchanged output/input on rejection.

## Evidence retention

Freeze protocol, adapter, generator/fragments, generated HIA, Core and fixture
hashes. Retain every failed build or execution attempt in its own directory.
Record compiler/build/ELF identity, environment, every control, physical FFI
call count, numerical maxima, source/runtime identity and explicit claims.
Successful code emission alone is not runtime evidence. This new finite suite
does not inherit old 12k scalar-kernel results, Rust journal tests, production
admission, GPU qualification or an RSI completion claim.
