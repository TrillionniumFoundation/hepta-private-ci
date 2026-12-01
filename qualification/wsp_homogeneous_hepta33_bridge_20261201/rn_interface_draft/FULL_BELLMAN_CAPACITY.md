# Complete six-tick function-tree capacity — source-only design

This is a new capacity argument and implementation contract. No complete compiler, six-tick evaluator, original input, graph, head or dynamic program has been run. The two completed public controls at 4a7420585efa3af39dd226718d7d7d209e59b3e9 qualify only their exact-map fixtures.

## Target and mandatory initial-controller gate

The first complete compiler should target the stored-coefficient, exact-real weighted law, with STOP/WAIT/READ/REPAIR/SUBMIT_0/SUBMIT_1 retaining IDs 0..5. It must start from the original initial controller: tick0, budget3, unbroken, no pending request, empty history, last_symbol0, last_reliability1/2, elapsed+0, charges+0, nonterminal and no submitted action. A general locally well-formed controller is not automatically reachable and is outside this structural proof unless separately admitted.

The mass chart has 33 nonnegative finite-word coordinates and an independent positive finite-word b. Original-prior identity is an additional source gate. No replacement b=sum(m), no implicit transition normalization and no interpretation of sensor REPAIR as physical reset is permitted. A root with b>0 compares action functionals F_a directly because division by the same positive b preserves ordering. No relative guarantee as b tends to zero is implied.

There are two distinct possible fee definitions:
- the exact-real full charge recipe already implemented by exact_maps;
- a later explicit hybrid using the exact value of each finite word returned by literal_fee at that complete controller.

The latter closes only charge arithmetic, not original filter normalization. They require different source/method identities. The capacity bound below allows the higher exact-fee degree2; a single frozen RN fee word has degree1.

## Structural bound from already retained evidence

The original source is private-ci@def96748960a30eaf917bd43a368cfddddfd547f, tools/hcsn/wsp_20261122_next/semantic/joint_task.py (12845/51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5). Every nonterminal continuation advances one tick. READ consumes one of three units; a due request produces failure and two separate successes. REPAIR can only clear a broken sensor after a failure, and broken implies no pending request. The three terminal choices create values at the current decision node.

The already completed arithmetic record at 6a9ceeef327bc1deb50cb0d7424607e45a235317, qualification/wsp_fit53_four_arm_fresh_design_20261130/CAPACITY_ARITHMETIC.json, contains all64 delay-vector rows. Reading those saved rows gives componentwise maxima [1,4,14,48,140,348,762], at most555 internal decisions,762 tick6 leaves,1317 total decisions and1316 continuation branches. This draft did not rerun the recurrence or the old controls.

A single deterministic strategy has at most three random completion events, hence at most27 terminal path leaves and at most162 path-fee terms when counted conservatively as six per leaf. Those strategy bounds do not count all action alternatives. The compiler must retain the full action tree, which has the separate1317 bound.

## Circuit representation

Avoid a Cartesian product of alpha-vector sets. Store immutable per-tick transition/observation coefficients and a compositional function tree:
1. terminal functionals use the remaining-horizon vector g_t and independent b;
2. a continuation applies its fixed linear branch map, calls the child function at the resulting chart and subtracts fee*b_child;
3. sum the branches of that one action;
4. take max over its legal action values, with the lowest action ID on equality.

The function can be reused, but a computed activation cannot be reused for a different chart. A conservative implementation can unroll every controller/action/outcome path and avoid function memoization altogether. g_t can be shared because it is a law constant. T^T*m can be reused only among alternatives in the same actual activation. Max selects a candidate; it never sums values from different alternative actions.

Controller metadata must retain the complete charge/elapsed prefix and due/source tick/history. In the hybrid route, compute each future full RN charge word at compilation time and bind it into the node; do not derive a zero-charge Oracle cache key. The accepted-law core remains distinct from the old Oracle which resets sunk charges in _state.

## Tighter forward integer-width bound

Let B=2^1024 and D=2^1074. Every finite nonnegative F64 coefficient is <B and is an integer multiple of D^-1. The capsule admits f in[0,1], r in[1/2,1], duration<=2, but does not currently certify confusion entries<=1 or full row stochasticity.

Let M=||m||_1. Each exact emission is a convex combination r*C0+(1-r)*C1, so it is <B even without C<=1. Each transition row sum is <33B<2^1030. Set K=2^1030. Per path:
- no-due M'<=K*M and b'=b;
- failure M'<=K*M and b'<=b;
- success M'<=B*K*M and b'=M'.

Initially M<33B<2^1030 and b<B. There are at most six transitions and at most three successes. Forecasting from tick t to the terminal target uses only the remaining6-t transitions, not six additional transitions. Thus every forward mass, independent b and terminal positive-mass forecast is <2^10282, from 1030+6*1030+3*1024.

A terminal functional is 0 or b-2p or2p-b, so its absolute value is <2^10284. An exact edge fee is extra+latency*duration<=3B<2^1026. A single strategy has <=27 leaves and <=162 fee terms. The absolute sum of all its reward and fee terms, and every ordered partial sum of those same terms, is conservatively <2^11320. This also covers the selected max values. It does not cover summing all alternative strategies or arbitrary products between complete values.

For denominator degree, after t transitions, F failure completions and S successful completions, a chart coordinate has degree at most1+t+F+3S: each T contributes1, failure f adds1, success (1-f)*emission adds3. Since F+S<=3, the maximum is16. Remaining terminal forecasting adds6-t, still giving at most16. Multiplication of a branch b by an exact fee adds at most2, hence every value term has degree<=18.

Aligning to D^18 gives an integer magnitude <2^(11320+19332)=2^30652. Comparing two values by exact subtraction requires at most30653 bits. A32768-bit signed-dyadic cap covers this forward evaluation, including aligned partial sums; normalized exponents of values and their individual terms remain in[-19332,11319]. The difference of two values can have absolute magnitude <2^11321, so its canonical exponent can reach11320; the conservative inclusive interval[-19332,11320] covers comparisons too. A strict bound <2^k implies bit_length<=k, not strictly fewer than k bits.

This bound is deliberately not applied to an arbitrary general-Fraction implementation: numerator/denominator cross-products can exceed it before reduction. It also does not replace the older65536-bit reverse alpha/pullback bound. The implementation must preserve the tick-indexed remaining horizon and cumulative degree. Accidental repeated pullback or using g_0 at a later tick is outside this proof.

## Work and retention contract to close in code

The prospective source should expose compile attempts, returned controller nodes/actions/branches, constant preparation, chart activations, completed transition vectors, every legal action result, exact comparisons, selected action and all arithmetic refusal prefixes. It must refuse before exceeding1317 nodes/1316 branches, and must never turn an incomplete value into a complete program or policy.

A forward implementation sharing T^T*m within the same activation needs at most555 dense33x33 matrix-vector products for the tree, plus six reverse forecast preparations. The resulting bound on products/additions is finite. It is not yet a frozen operation census: zero construction, coefficient decoding, emission factors, charge preparation, comparisons, cloning, retention, serialization and every other implemented operation must be included when the actual module is reviewed.

The32768-bit scalar width alone does not prove a wall-time limit. Schoolbook limb multiplication can be expensive even with a bounded scalar count. A complete retained activation frame can also be much larger than the two public fixtures. A future executable needs an exact serializer/count bound, fixed arithmetic-operation and limb budgets, and measured public maximal-structure qualification before claiming a feasible original six-tick run. No private rehearsal or old DP replay is authorized here.

## Exact source/F64 gap

literal_filter computes separate RN operations and input-dependent normalization. Its discrete rounding cannot be eliminated by exact Bayes cancellation. The complete homogeneous compiler would therefore prove a new exact-real or explicitly hybrid semantic target. An original F64 policy/value conclusion requires a separate finite reachable-domain discrepancy certificate, or literal finite-word execution, plus the original all-table5e-11 gate, legal state/input source binding and complete fee/reward order.

The original0/5 or later numeric qualifications, old failed GD32, rejected inner/R0 tests, and incomplete/negative Fresh studies remain unchanged by this design.

