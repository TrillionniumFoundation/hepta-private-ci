# Independent mathematical review of the Reset scalar envelope

Reviewer: `/root/weight_space_research`. Review completed before the producer run
was reported successful; this written record was saved on 2026-12-04 at about
04:03 America/New_York (09:03 UTC). No extra producer run or model experiment was
performed by this reviewer.

## Sources read in full

- `THEOREM.md`, SHA-256
  `ea19377c1f9b92a5189f2772f00e63eebca141c151ae4094826ef60b50a50505`.
- `generate.py`, SHA-256
  `c01739ea6449af4d739afb135c9447047ba8325d17667a0257160b07ec638303`.
- Prospective `PLAN.json` identity was subsequently checked as
  `2657240accc553bf3a6964078a47b8c86ce3a5db5ce68e0eafb5b5f9b328ab53`.

No blocking mathematical defect was found for the declared fixture and compact
scalar domain. The review does not authenticate a real trading law or confer
production admission.

## Independent derivation checks

1. **Reset-cost timing.** With a cost at each hit, including the first hit from x,
   the strong-Markov equation is `V_r(x)=v(x)+H(x)[V_r(r)-c(r)]`. Solving the r
   equation gives `V_r(r)-c(r)=[v(r)-c(r)]/[1-H(r)]`. The numerator in J is therefore
   `v-c`, not `v-Hc`; the latter belongs to V(r) itself. The implementation's K/J
   comparison correctly represents all discounted recurring reset costs. A
   separate immediate edit fee is not multiplied by the first-hit discount.

2. **Linear killed resolvent.** For `L=a*d/dx+(sigma^2/2)*d²/dx²`,
   `v=x/q+a*(1-H)/q²` satisfies `(q-L)v=x` and `v(0)=0`. The prescribed growth
   condition selects the killed-resolvent solution. At `a=-1/2,sigma=q=1`, theta
   is exactly 1 and `v=x-1/2+exp(-x)/2`. Consequently `J=K-1/2`, and K differences
   equal J differences. Nonnegative killed rewards admit the stated discounted
   first-moment bound. The fixed positive reset height prevents explosion of the
   renewal sequence; the geometric discounted event count is finite.

3. **Exponential enclosure.** The positive Taylor remainder starts with the
   N+1 term. All subsequent term ratios are at most `x/(N+2)`, which is strictly
   below one for N=32 and the entire [0,3] argument domain. Thus the geometric
   upper tail is valid. Taking reciprocals of positive bounds reverses their
   order exactly as implemented. Fraction arithmetic does not use a floating exp
   or an empirical error padding.

4. **Quadratic extrema and derivative pruning.** The numerator has derivative
   `1-r/2` and is concave. Its minimum over a closed interval is at an endpoint;
   the maximum also checks the vertex r=2. The derivative of K has the sign of
   `n'(1-exp(-r))-n*exp(-r)` because its denominator is strictly positive. Interval
   multiplication and subtraction safely over-enclose the shared-r dependence.
   A nonnegative lower derivative bound allows the right-endpoint upper value;
   a nonpositive upper derivative bound allows the left-endpoint upper value.

5. **Global coverage.** Every heap removal is replaced by both exact rational
   children. Monotone intervals remain as leaves with endpoint-derived upper
   bounds; they are not silently removed from the final partition. Therefore
   the loop's largest leaf upper bound controls the original complete domain.
   An independent verifier must still recompute all leaves and check contiguous
   coverage rather than trusting this construction or the supplied bounds.

6. **Actual serialized parameter.** A proposed rational midpoint is converted
   to a four-byte F32 word, unpacked, and converted back to its exact rational
   value before K is bounded. Possible intermediate binary64-to-F32 double
   rounding affects which candidate is proposed, not the validity of the final
   certificate, because the certified candidate is the actual word and the full
   real domain remains covered. This certifies exact real evaluation at an F32
   parameter, not an arbitrary F32 implementation of the stochastic kernel.

7. **Gross versus net.** Uniform positive J improvement gives gross value
   improvement at every finite positive initial state because H(x)>0. A positive
   immediate fee rules out uniform net improvement on an unbounded initial-state
   domain: H(x) tends to zero. The two-point belief's exact exponential band is
   the correct multiplier for expected gain, and the constant fee is subtracted
   afterward. Comparing the separate no-edit option remains necessary in the
   general problem. The fixture's positive net gate performs that comparison for
   its declared fee and prior.

## What this work adds and what it does not

The November 10 HCSN audit already contained fixed-policy renewal/resolvent and
refractory-delay calculations. This review agrees with the theorem's attribution;
the renewal equation is not a new invention. The new narrow artifact is a global
gap certificate on a declared scalar reset-height domain, including costs, belief
weighting, and the actual serialized candidate. It is not a global optimum over
all neural weights, history-dependent policies, moving physical laws, or NDU.

`work_seconds` is checked at loop boundaries; a strict process wall limit still
depends on the outer supervisor. The producer's source/profile/plan bindings,
the exact partition, and its explicit non-admission flags should all be checked
by the independent consumer. Source hashes alone do not authenticate stochastic
semantics or actual compute/market cost units.

## Observed producer artifact, separate from this proof review

The parent subsequently reported producer job `1a2404814a5-e37d-89e1` succeeded.
The local certificate file was independently hashed as
`c1ceb52331b086d438691ebc7c02c70070424908a29819ae9b0fa5466c2b4a55`.
Reported observations were 108 leaves, 107 splits, actual F32 value
`12412727/8388608`, and global-gap upper display about `6.90163685e-9`.
Those producer observations are not relabeled as an independent recomputation
of the certificate here. The separate native Rust consumer is the intended
independent arithmetic qualification.
