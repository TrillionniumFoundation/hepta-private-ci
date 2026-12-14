# Exact equivalence of the cached norm prefilter

## Subject

The subject is norm_gate.py around the pinned R17 Engine A witness. It changes no ridge state, candidate solve or original fallback source. Inherited Q24 bounds are d in1..128, outputs in2..64, ridge lambda in1..1000000, |Q_ij|<=8*2^24 and binary integer queries. Q, residual R=GQ-DT, zero_rhs and version belong to the original immutable witness. The opposite residual sign has identical column and difference squared norms. Non-Q24 or conditional-BLAS profiles retain the original witness. Unsupported private-array mutation or forged witness objects are outside this local numerical contract.

## Pair and complete-Decision implication

Set u_j=sum_i R_ij², h=sum_i x_i², m=s_a-s_b and delta_ab=sum_i(R_ia-R_ib)². Coordinatewise (v-w)²<=2(v²+w²), because the difference is (v+w)²>=0. Consequently delta_ab<=2(u_a+u_b). A positive gap satisfying lambda²m²>2h(u_a+u_b) therefore satisfies the frozen original positive-gap certificate lambda²m²>h*delta_ab. Equality never passes the coarse inequality.

Both methods call the same exact scores method and first-index argmax on the same validated row, so proposal a is unchanged. zero_rhs delegates to the original method before norm construction or gate application. Its action0 override, proposal and reason are retained.

For nonzero RHS, the new wrapper emits Decision(a,a,"residual_certified") only if every competitor passes the positive-gap coarse condition. The implication above proves the original method returns exactly this Decision. Any failed competitor sends the entire row to the unchanged original decide method, and its complete Decision is retained. This includes all ties, common-mode residuals for which the coarse bound is loose, and unresolved original rows.

The original per-row mathematical predicate depends only on Q/R/lambda and that row. Its winner-keyed norm cache stores mathematical constants; a group's shared bound selects an equivalent bounded arithmetic branch. A subset of rows can alter branch/cache cost but not decisions. The fallback preserves original row order. Self competitors are ignored by both methods. An h=0 binary row has tied zero scores and falls back; empty batches also delegate. Invalid rows use the original validator or method, preserving rejection behavior. Thus the complete action/proposal/reason list, all refusals, and the enclosing RLS fallback semantics remain identical.

## Exact cache construction and version binding

Let M=max_abs(R). If d*M²<=i64MAX, every squared entry and every nonnegative partial column sum is bounded by that quantity, so int64 products and sums are exact. Otherwise Python mathematical integers construct the norms. Any later int64 cast is allowed only if max_j u_j<=i64MAX; nonnegativity then proves all entries fit. No float square or epsilon is used.

The readonly norm vector is built from this base witness's actual immutable residual array and stored in its wrapper. It is never keyed by version alone or reused across different witnesses. State updates construct different witnesses; an old retained wrapper continues to reference old Q/R/version. This is local binding, not authentication of a remote cell's claimed norms.

## Bounded vector arithmetic

Each admitted score magnitude is at most d*8*2^24<=2^34, so each score difference is at most2^35 in magnitude and safely subtracts in int64. h is a binary sum in[0,128].

Compute H=max(1,max_rows h), U=max_j u_j, and B=4HU in Python integers. The vector path is allowed only when B<=i64MAX. Thus u_a+u_b<=2U and 2h(u_a+u_b)<=B. The separate factor2h is at most256, so the actual multiply order is safe even when U=0.

Let t=floor(isqrt(B)/lambda). For positive integer m>t, m*lambda>isqrt(B), so (m*lambda)²>B and the pair passes without multiplying the large gap. For remaining positive m<=t, m*lambda<=isqrt(B)<=3037000499. Its int64 product and square are exact. The program compares that square strictly to the exact pair bound. Nonpositive gaps do not pass the coarse gate.

If B exceeds i64MAX, the identical condition is evaluated with Python integers, followed by the same row fallback. There is no truncation or clipping. These arguments cover the full inherited ridge and Q24 score range, not only the separate HIA kernel's ridge16/m<=2^28 profile.

## Validation and limitations

The frozen qualification checks512 seeded synthetic witnesses and targeted boundaries, the inherited108-system Fraction oracle, and four complete historical streams. Every live issue also compares every Decision field to the original witness at the identical snapshot. All three final arrays must match pinned historical arrays. Synthetic residual tests do not claim fitted-state authenticity; Fraction systems independently verify accepted actions using exact rational solves. Historical data remain a development panel.

Norm construction, cache storage, gate arithmetic and repeated fallback scores are real new costs. Shadow baseline evaluation is extra qualification work, explicitly counted and unsuitable as a timing arm. High coarse coverage need not yield a net speedup. No hardware-wide proof, cross-cell authentication, learning-utility, circuit-emergence or foundation-model claim follows.
