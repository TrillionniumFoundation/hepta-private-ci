# Signed-wide exact arithmetic and bounded 33-coordinate materialization

Status: source DRAFT; no compiler, control, private array, forward, DP, optimizer or provider execution.

This extends the source bridge at bea2983b945557dc05bbde9396e096ea5e786ed8. The original capsule extractor and controller adapter are unchanged. It adds a checked signed dyadic implementation and actual exact-real map, terminal-functional and pullback operations. It does not implement a complete optimal-policy compiler.

## 1. Exactly which arithmetic is represented

The new scalar is sign × odd nonnegative integer × 2^exponent, with canonical real zero. It represents every finite binary64 input exactly, including subnormal values and their products far below binary64's range. Original signed-zero words remain in the retained capsule; exact-real zero intentionally has one representation.

There is no floating arithmetic, division, general-rational cross multiplication, FMA or native rounding oracle in these modules. They do not prove the old NumPy or Runtime numerical path.

A nonnegative magnitude uses little-endian u32 limbs. Addition and subtraction have checked carry/borrow. The schoolbook product's u64 accumulator is safe because (2^32−1)^2+2(2^32−1)=2^64−1. Decoding, exponent alignment, multiplication, normalization and comparison refuse before an inadmissible result can be returned. There is no truncation, saturation, epsilon, fallback or retry.

The scalar cap is 65,536 canonical magnitude bits and absolute exponent at most 65,536. Addition may hold one extra carry limb transiently before normalization. An operation/limb budget records attempts separately from successful returns/admitted iterations; refusal retains the current counters. These counters are not a substitute for an ordinary owner's actual CPU, wall, memory, output and cleanup accounting.

## 2. Derived map and terminal equations

The original table is row-major T[source,destination]; the forward mass map uses T^T. The implementation derives the branch from LawCapsule33.continuation_plan(action), not a caller-supplied BranchPlan.

For z=(m,b), where b is independent and the initial chart requires b>0:

- no completion: M z=(T^T m,b);
- failed completion: M z=(f T^T m,f b);
- successful symbol y: M z=((1−f)D_y T^T m,(1−f)1^T D_y T^T m).

The current-at-due reliability is the transition slot's reliability, equal to the admitted completion tick minus one. E=(noise(r) C)[coordinate>0] follows the pinned OwnTableLaw expression. Exact materialization is explicitly different from separately rounded checked_mm emission arithmetic.

At tick t, g=T_t ... T_5 1_{coordinate>0}. Terminal coefficient vectors are STOP=(0,0), SUBMIT_0=(−2g,+1), SUBMIT_1=(+2g,−1). terminal_after uses the derived successor tick. Reusing the parent's forecast after already applying T would apply a table twice; the separate entry point prevents that mistake in the proposed control.

Each map retains all branches, including exact zero branches. It never replaces b by sum(m), normalizes T, prunes from a guessed probability, or identifies REPAIR with a physical reset. A zero-b/nonzero-m state is not accepted as an initial normalized chart. Zero derived branches are retained without division.

The branch pullback is M^T(alpha−fee e_b), so the cost is charged with the branch's b'. Moving the cost outside the branch sum would be wrong when the stored own tables do not preserve total mass.

## 3. The charge-prefix numerical gap stays open

exact_fee consumes the complete old charge/elapsed words, optional action fee, latency price and duration. It retains old, after-extra, latency product, new charge, their difference and new elapsed values. These operations currently use exact-real algebra.

The old source instead rounds old+extra, latency×duration, their addition, and new−old separately. For example, old=1, extra=2^-60 and latency=0 gives exact edge fee 2^-60, while binary64 RN-even old+extra equals 1 and the source edge fee is zero. Thus merely cancelling old charges algebraically does NOT close the original F64 edge-fee interface.

The new map/fee objects expose source_f64_equivalence_certified=false and quality_authority=false. Fee objects have private fields and must match the same branch's complete word recipe before pullback. That binds the algebraic recipe, not the old F64 numerical result. Before any original-source policy assertion, a separately authenticated stored fee or a source-bound literal-RN fee trace is still required. No such original computation is authorized here.

## 4. A conservative bit bound for well-formed six-tick expressions

Let B=2^1024 and D=2^1074. Every finite binary64 scalar x satisfies |x|<B and can be expressed as n/D with integer |n|<2^2098. This proof treats the fixed stored words as constants; it does not claim their original mathematical generator was exact.

The capsule admits r in [1/2,1], f in [0,1], nonnegative finite T and C. For a simple deliberately loose bound, every exact emission coordinate is <2B^2 and has polynomial degree at most 2 in the stored scalars. A successful mass coefficient is <4B^4 and degree at most 4. A success b-row entry is a sum of 33 such entries, hence <132B^4. Both induced absolute matrix norms are then <8192B^4=2^4109, since even 34×132<8192. No-due/failure maps fit this same bound.

The terminal forecast uses at most six T matrices. Since 33<64, a safe terminal coefficient bound is |alpha_terminal|∞<2^6182, and its denominator divides D^6. A complete exact-real charge recipe and its edge difference have absolute value <4B^2 and degree at most 2; this is also smaller than the terminal coefficient bound.

For one fixed conditional policy of depth at most 6 and at most 3 completion branches per step:

- terminal leaves are at most 3^6=729;
- edge-cost terms are at most 3+...+3^6=1092;
- all terms together are at most 1821<2^11.

Each term is transported through at most six maps. Therefore

|alpha|∞ < 2^(6182+6×4109+11) = 2^30847.

Every coefficient has a common power-of-two denominator dividing D^30: at most six degree-4 maps plus a degree-6 terminal forecast. The exact integer numerator on this denominator is <2^(30847+32220)=2^63067, so its bit_length is at most 63067.

A point evaluation uses 34 independently supplied finite binary64 chart coordinates. Since 34<2^6,

|alpha·z| < 2^(30847+1024+6) = 2^31877,

with denominator dividing D^31=2^33294. Its common-denominator numerator has bit_length at most 65171. Comparing two such point values by subtraction adds at most one bit, hence 65172<65536.

The normalized dyadic implementation aligns to a common power-of-two denominator and removes powers of two. It does not multiply general rational denominators. Partial sums are bounded by the same absolute term sum when their well-formed expression uses this same path/term budget. Every intermediate product must remain within cumulative degree 30 for coefficients or 31 for point evaluation. Calling pullback repeatedly outside the six-tick grammar does not inherit this theorem and may legitimately refuse.

This is a conditional expression bound. No private table values were read to derive it. The message-level peer check confirmed the final exponent chain only; it did not independently certify all source premises.

## 5. What the bit bound does not bound

It does not bound the number of policies, alpha vectors, feasible regions or ReLU activations needed by a full compiler. Even the loose recurrence N_0=3, N_d=3+3N_(d−1)^3 grows too rapidly to promise a complete six-tick expansion under the old small prototype budget. The actual controller reduces that count, but it must be proved from a frozen structural instance.

For one dense map, 34×34=1156 coefficients have at most 9,469,952 bytes of magnitude payload at the absolute bit cap. The retained prefix plus returned map may duplicate that payload. Vec/object/allocator overhead and simultaneous scratch magnitudes are additional; this is not a claim of whole-process memory admission.

The new map functions materialize only one declared branch at a time, return exact per-row/per-coefficient prefixes, and do not perform policy enumeration, DP, H extraction, head computation, entropy collection, or a private evaluation. Typed coefficients are algebra objects, not authenticated Q* capabilities.

## 6. Source and qualification scope

source/wide_dyadic.rs: checked signed dyadics and counters.
source/exact_maps.rs: actual 33→34 map/terminal/pullback algebra with independent b and retained prefixes.
source/public_controls.rs: two proposed public controls, never run.
source/lib.rs: standalone module wiring, no external crates.

The original source/law_capsule.py and source/law_adapter.rs remain unchanged. The public tests construct a synthetic native capsule directly; they do not qualify Python JSON/gzip extraction, original checkpoint authenticity, the old source's row-sum check, state reachability, original F64 charges/filter/emission, the full optimal policy compiler, a lowered floating circuit, or Hepta/Fresh5 quality.

There is no workflow, executable profile, input request or execution authority in this revision. The ordinary owner and final source-bound resource profile must be reviewed and frozen separately.
