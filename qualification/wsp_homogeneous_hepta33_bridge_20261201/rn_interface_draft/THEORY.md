# Source-shaped RN64 interface and the remaining homogeneous bridge

Status: source-only DRAFT. The three Rust files here are not imported by the existing public two-control crate. They have not been compiled or executed; no private source, H, head, graph or DP has been evaluated.

## 1. Exact targets are separate

The reviewed exact map library interprets each stored finite F64 word as an exact real constant. The new literal64 module instead returns the single binary64 word obtained by a specified RN-even scalar operation. It uses integer arithmetic only. Neither source body proves that a particular installed NumPy or native compiler executes that operation order.

The source-shaped interface covers the original full-charge recipe, finite33 mass transition, due-slot emission, observation normalization, compressed teacher posterior, and the learned9-column forecast bank. It omits the43 public-feature arithmetic and the learned85-to48 encoder/readout. It does not construct a Bellman graph or an optimal policy.

A FilterReturn borrows the immutable LawCapsule33 from which it was obtained. Its mass and law fields cannot be constructed or changed by a caller. Forecast consumers obtain the law from that return rather than accepting another same-tick law. This prevents accidental cross-law reuse within the reference API. Original byte authentication and real state reachability still belong to an external future admission protocol.

## 2. Scalar RN-even reference

For each finite word, decode x = sign*n*2^e, n<=2^53-1. Addition and multiplication are first exact signed dyadic operations using the unchanged5b84 wide core. Their canonical magnitude needs at most2099bits for addition and106bits for multiplication; canonical exact exponents stay within[-2148,2046] (for example, the exact product of2^1023 with itself normalizes to1*2^2046). The local4096bit/4096exponent limits therefore cover these finite-operand exact intermediates. Arithmetic limits and refusal counters remain explicit.

For a nonzero exact dyadic, let L=floor(log2|x|), qexp=max(L-52,-1074). Extract its integer part in units2^qexp and retain the next guard bit and every lower sticky bit. Increment iff guard&&(sticky||odd). The sign is independent. A rounded subnormal is directly encoded; a carry of2^53 shifts the significand once and raises qexp. A resulting exponent above1023 is a refusal. L<-1075 returns signedzero; L=-1075 still examines guard/sticky and correctly distinguishes exact half-minsubnormal from values above it.

Exact zero cancellation returns+0. ADD(-0,-0) returns-0; SUBTRACT(-0,+0) returns-0; a zero product/quotient uses the XOR of operand signs. NaNs and infinities are rejected. Division by either signedzero is rejected. Overflow is never saturated.

Division is not represented as an unbounded general Fraction. For nonzero finite operands, write x/y=(n/d)*2^e. Determine t=floor(log2(n/d)) by integer bit lengths and one exact shifted comparison. After the same exponent gates, scale the numerator or denominator to the target quantum. For normals, qexp=e+t-52; the scaled numerator has at most bits(d)+53<=106bits. In the subnormal branch with L>=-1075, the scaled numerator is no larger; a negatively shifted denominator has at most54bits. Hence both integers fit106bits and twice the remainder fits107bits. The source independently checks these bounds before exact u128 quotient/remainder and tie-even selection. No host floating-point division or host floating arithmetic is used; the implementation explicitly uses exact u128 integer quotient and remainder.

The new Work preserves the attempted operation, operands, phase, returned word or error and underlying wide counts. It bounds total operation attempts, bit visits and exact-limb work. It does not retain every internal primitive value or claim that these counters equal CPU instructions. The higher interface retains returned vectors and scalars, and the partial current output/accumulator on an error. No later success marker is written by this pure library.

## 3. Full source charge recipe

Pinned joint_task.successor applies an optional READ or REPAIR charge, advances tick and elapsed, and then charges the latency product. The edge evaluator subtracts the old cumulative charge. The new literal_fee derives its recipe from the capsule's actual legal continuation plan and evaluates:

    temp = old if no extra, otherwise RN(old+extra)
    elapsed_after = RN(old_elapsed+duration)
    latency_product = RN(latency_price*duration)
    charges_after = RN(temp+latency_product)
    edge_fee = RN(charges_after-old)

The returned five trace words are preserved in this exact sequence. READ and REPAIR use five scalar operations; WAIT uses four. The full old charge word is mandatory. The counterexample old=1, extra=2^-60, latency=0 gives source edge_fee0 although the exact-real fee is2^-60.

These fees are independent of m and b once the complete controller and public schedule are fixed. They can consequently become exact dyadic branch coefficients, charged as edge_fee*b_prime, in a new hybrid circuit definition. This alone does not make the original filter homogeneous or prove original total-value equivalence.

The original Oracle._state zeroes sunk charges and reconstructs elapsed from the public schedule before cached Bellman calls. The full value_graph state and deployment encoder retain actual charges. The new reference never substitutes the zero-charge Oracle state for the full-state recipe. A future compiler must name which target it implements and include the relevant charge word in any function-cache key.

## 4. Prior, coordinate order and reductions

The actual source allows prior distances1/8,3/8,3/4. The third value is not7/8. The original33 coordinates are31 interior grid points(-15/16,...,15/16), followed by(-1,+1). prior_mass forms the interior grid and indexes its31 positions directly into the33-vector. The supports are respectively(17,13), (21,9), (27,3), in positive-distance then negative-distance order. Each receives RN(0+1/2).

require_original_grid verifies all33 words. This is a new narrower reference gate. The earlier public exact-map control intentionally uses a different synthetic coordinate pattern and is not reclassified as an original-grid qualification.

A transition computes each output column in increasing source-coordinate order with33 separate products and33 separate additions starting at+0. This is the explicit reference shape returned by checked_mm for its C(33,33) column reduction, and the retained Runtime row_times_matrix order. However, no general claim about an unspecified NumPy memory layout or dispatch follows.

The declared contiguous probability sum uses the NumPy235 <=33 eight-lane branch, balanced seven additions, tail and final+0 reduction identity. For33 entries this is33 additions; for the16 compressed positive-coordinate entries it is16. The retained native compatibility source omits the final+0; accepted positive denominators have the same numerical word, but this does not equate arbitrary signedzero reductions.

Emission uses two separate products plus one addition for each2x2 result, with separate source occurrences of1-r. It is exactly the declared retained native expression. Equivalence to the original optimize=False einsum and installed checked_mm remains a distinct evidence requirement. The source-shaped reference eagerly prepares all six emissions; it does not claim the original Python lazy/eager cost or call census.

## 5. History and normalization

For each completed tick, advance mass with the selected table. Apply a product and divide by the sum only when a successful observation occurs at that completion tick. Use the reliability at observation_tick-1. Failure and a still-pending read add no successful observation; no-due ticks do not normalize. Sensor REPAIR clears broken, while the same physical transition advances. It is not a physical reset or a first-passage memory operation.

The deployment mode computes one normalizer. The Oracle mode computes the guard sum and the second source sum before division; both returned scalars are retained. A nonpositive or nonfinite denominator is rejected before a returned normalized vector. This accepted-finite-domain reference is not an assertion that the original unguarded deployment code had the same exceptional prefix.

Rounding and division depend on the current mass. In general RN(T^T m), RN(m_i*E_i) and RN(v_i/sum(v)) are not linear homogeneous functions of(m,b). The exact algebraic cancellation of a real success probability against a real Bayes denominator does not cancel these discrete RN operations. A global exact alpha-vector equivalence to the original F64 filter therefore remains unproved.

Safe future alternatives are explicit:
1. Treat the real stored-coefficient homogeneous circuit as a distinct semantic model, and provide a bound from its actions/values to the literal original reference.
2. Compile the literal finite-word state machine with its actual rounding operations; that is no longer a linear/max homogeneous circuit.
3. Use authenticated pointwise or interval enclosures for the normalized filter on a prescribed reachable domain, including a positive lower normalizer bound. No uniform relative bound is claimed as a normalizer approacheszero.

## 6. Teacher event versus learned forecast bank

The teacher posterior forecasts to tick6, selects the16 coordinates strictly>0 and performs the contiguous sum. Its terminal actions remain IDs0,4,5: STOP0, SUBMIT0=RN(1-RN(2p)), SUBMIT1=RN(RN(2p)-1). The two written source multiplications are retained separately.

The learned bank instead uses thresholds-1/2,0,+1/2 and ordered33-term mask dot products at horizons min(t+1,6),min(t+2,6),6. Its forecast loop and repeated horizon copies follow NumpyPolicy.represent. The teacher's compressed sum and the bank's zero-masked33-term sum are not silently substituted for one another.

These values derive from the checkpoint's own stored transition/observation law. Their functions do not consult raw hidden truth. The old planning bootstrap nevertheless reads a truth asset at process startup. Function-level nondependence and process-level absence of truth exposure are different propositions. This new whitelist capsule route avoids that bootstrap but has not yet been qualified on original private inputs.

## 7. Missing admission and validation gates

The capsule carries six selected tables, not every stored checkpoint table. It proves neither the original OwnTableLaw all-table5e-11 row-sum check nor original source identity merely by carrying expected pins. Selected-law use can be specified as a separate narrow target; full-model admission needs complete authenticated original table evidence. Source native controls must not turn this outstanding gate into true.

The literal reference is still source-only. An independent integer RN oracle/necessary public controls, compiler closure, exact original input readback, original ndarray memory/reduction profile, all source finite/range checks, public43 feature arithmetic and full reachable-state/target binding are not supplied by the two wide/exact-map controls. No new execution, source retry, private input or original DP is authorized by this draft.

A conservative source-only count for one literal filter is:
- six eager emissions84 scalar operations;
- prior2;
- at most6*2178 transition operations;
- at most3 observations, each33 products +33 or66 sum additions +33 divisions.
Thus deployment<=13451 and Oracle<=13550 scalar attempts before any failure. Filter plus teacher forecast has at most six total transitions and at most13570 operations. Calling both learned bank and teacher after a shared filter conservatively needs<=27430 scalar operations, including at most four learned mask forecasts of198 operations each. These are source census bounds, not measured CPU or permission to run.

