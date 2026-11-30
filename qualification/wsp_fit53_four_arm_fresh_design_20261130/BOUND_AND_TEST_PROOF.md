# Source-bounded four-arm utility differences and fixed mixture tests

This proof is conditional on the frozen source and the finite binary64 round-to-nearest, gradual-underflow evaluation contract. It does not execute a graph or a model. It applies to every legal deterministic policy, and therefore to all four fixed heads regardless of their prediction errors.

## 1. The finite-path charge bound

Source: `def96748960a30eaf917bd43a368cfddddfd547f`, `tools/hcsn/wsp_20261122_next/semantic/joint_task.py`, SHA256 `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5`.

`initial` gives tick0, budget3, broken=False, pending=None and charges0. READ is legal only with positive budget, not broken and no pending request. It decrements budget exactly once. Every continuation advances the tick by exactly1; terminal actions neither advance nor charge. Therefore a path has at most3 READs and6 continuations.

The invariant `broken => pending is None` holds initially. A pending completion clears pending before a failure sets broken. A READ cannot start while broken. REPAIR is legal only while broken, and clears broken. At a legal REPAIR there is thus no simultaneous pending completion that could break it again. Match each REPAIR injectively to the most recent as-yet-unrepaired failed READ. Consequently REPAIR<=READ<=3. A hypothetical initial broken state or a random failure of REPAIR would invalidate this count; neither is the fixed source.

Let r, c, l, t be the exact dyadic real values of the **represented F64** maximum read price, repair price, latency price and duration for the fixed domain. The exact unrounded nominal path charge is at most

`C0 = 3*r + 3*c + 6*l*t`.

Do not replace these inputs by equal-looking decimal rationals. `design_math.py` uses `Fraction(the_literal_float)`; the nominal decimal displays.525 and1.05 are only explanatory. The exact represented bounds are recorded in the result.

During a path, there are at most6 latency products, at most12 additions into charges, and6 subtractions recording edge fees. Every charge-related exact intermediate has magnitude below2: the source maxima give C0<1.051 even after the errors below. On this range each RN operation has absolute error at most `epsilon=2^-52`, conservatively including subnormals. The stored charges therefore differ from nominal summed charges by at most18epsilon. Exact telescoping of the numerical `after.charges-before.charges` over a path leaves at most another6epsilon from the recorded fee subtractions. Thus

`sum_path stored_fee <= C = C0 + 24*2^-52`.

All fees are nonnegative under the source/graph contract. Elapsed time can exceed2; it is not used in this charge error count. The exact fee sum bound does not rely on a later floating sum being exact.

## 2. Nonunit stored edges

The independent exact graph validator allows nonnegative dyadic edges with outgoing sum within `1/50,000,000,000` of1, at most3 outcomes, and one tick per edge. Set `a=1+1/50,000,000,000`. The actual evaluation retains these edges without renormalizing.

For the proof only, divide every edge weight by a. The resulting outgoing sums are at most1 and define a substochastic process, completed with a zero-reward absorbing cemetery for missing mass. A prefix of depth j has original weight `a^j` times this process's prefix probability. Each path has at most6 edges and nonnegative total cost at most C. Therefore

`original weighted expense = sum_j a^j E_subprob[fee_j] <= a^6*C`.

This remains valid with early termination, killed mass, merges, and zero edges. It is a proof of a bound, not a replacement of the stored weights. Similarly total original terminal mass is at most a^6. The stored terminal reward is in[-1,1]: the original value-graph builder first checks the posterior in[0,1] and then forms STOP0 and the two monotone F64 transforms1−2p /2p−1. Hence every exact stored-DAG utility lies in

`[-a^6*(1+C), a^6]`.

Its range is `a^6*(2+C)`, not `2*a^6*(1+C)`; only the lower endpoint pays the maximal expense. The bound is uniform over legal policies and the domain's entire public support.

## 3. Ordered F64 evaluation

Source `vendor/value_graph.py`, SHA256 `a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118`, evaluates each nonzero-probability edge as subtraction, multiplication, then accumulator addition, in original stored order, with at most3 edges. Thus each node has at most9 RN operations. Terminal values are stored F64 words and are not recomputed here.

A coarse backward bound with at most6 remaining fees below1/4 gives values and every subtraction/product/partial accumulator magnitude below4, with ample slack for the following errors. On this range absolute RN error per operation is at most2^-50. If E_k is the absolute error from exact stored-DAG utility at remaining depth k, then

`E_0=0, E_k <= a*E_(k-1)+9*2^-50`,

so `E_6 <= 9*2^-50*sum_{j=0}^5 a^j` (approximately4.7961634666e−14). Nonnegative edge weights are essential to this propagation. The graph's own-law values, masks and original action selection remain the actual evaluation authority; this is only a numerical error bound.

Finally, one RN subtraction stores each paired utility difference. Its magnitude is below4, so another conservative2^-50 covers its absolute rounding error. Uniformly,

`abs(D) <= a^6*(2+C) + 2*E_6 + 2^-50`.

Exact rational evaluation gives approximately2.5250000003031023 for IID and3.050000000366102 for OOD. The **predeclared exact rational bounds** B=1263/500 and3051/1000 are strictly larger, by approximately.000999999697 and.000999999634. No new schedule, policy, empirical range, variance or result is used to choose them. The actual runner still fails the entire cohort if the source/graph/numerical conditions or these ranges fail; it never clips values.

## 4. Mean mixture test and interval

Let independent identically distributed paired D_i have support[-B,B], and test `E[D]<=mu` with mu>−B. For any fixed rho in(0,1],

`X_rho(D,mu)=1+rho*(D-mu)/(B+mu)`

is nonnegative, since its minimum is1−rho. Its null expectation is at most1. Independence gives `E[prod_i X_rho]<=1`. For the fixed four rhos and nonnegative weights summing to1, `E[E_mix]<=1`. Markov gives `Pr(E_mix>160)<=1/160`. Neither asymptotic normality nor a variance assumption is used for validity.

The mu derivative of a factor is `-rho*(B+D)/(B+mu)^2<=0`. The complete nonnegative products and mixture are nonincreasing in mu. Inversion of the same exact rational decision yields a one-sided lower confidence bound with the same error budget. A dyadic bisection retains an exact passing/failing bracket; logs and rounded roots are display-only. Endpoint mu=−B is handled separately as the degenerate distribution. The practical null here is the exact represented1e−8, far from that endpoint.

The mixture's maximum-bet contribution has weight1/2. Its rejection is guaranteed whenever the usual maximum-bet product exceeds320. This explains the `log320` planning threshold and the log2 penalty. A lower bet can make the whole mixture pass when maximum betting is hurt by variable losses, but there is no universal power improvement.

## 5. Tail test and family control

The event is `D < Fraction.from_float(-.05)`; equality does not count. For fixed domain/contrast, its count K is Binomial(N,p) under the same IID premise. The lower-tail CDF at p0=.01 is decreasing in p; therefore `CDF_p0(K)<alpha` rejects p>=p0 with type-I error at mostalpha. The exact computation is

`160 * sum_{j=0}^K comb(4096,j)*99^(4096-j) < 100^4096`.

This passes at K=25 and fails at K=26. No floating approximation decides the test. A one-sided exact binomial upper confidence bracket can be obtained by monotone inversion; zero events gives `1-(1/160)^(1/4096)`. The primary eight-gate family has error at most8/160=.05 by the union bound. Requiring all gates to declare study-wide confirmation is stricter than merely reporting one isolated significant result.

Operational failure/collision leads to no confirmatory statement; hence a false reported event is a subset of the original false-test event. This does not authorize selective subsets, replacements, fresh redrawing, or conditional-IID claims after collision rejection.

## 6. Power is a planning assumption

The table in DESIGN uses `m_log ~= log(1+d/B) - sigma^2/[2*(B+d)^2] - log(1+delta/B)` and `s_log ~= sigma/(B+d)` in a normal approximation to the sum of logs. It assesses a sufficient mixture component, not the exact mixture distribution. No normality or bounded-variance premise is quietly added to the inferential proof. A distribution with the same mean and SD but a different rare-loss pattern can have different power.

The historical selected GEN mean is not used as an unbiased fresh effect estimate, and no data exist for the new damped-GD head's quality. The fixed.005/.02 scenario is a design target that can be wrong. The mean threshold remains1e−8, while the approximate detectable effect is much larger. Failure to reject is not evidence of equivalence, and a tail pass does not certify no harmful worlds.
