# Paired decision, independent verifier and exact gate

For an observation q write F₀(q), F₁(q) for the two sets of allowed
itineraries, partitioned by having one or two legs. A feasible same-day
two-leg route has exactly one allowed intermediate airport. In a
forward inventory join its first leg is in the outbound list for the
origin and its second leg is in the inbound list for the destination.
The common intermediate airport, EST order, layover, seat, status,
date and loop tests are necessary and sufficient under the declared
task. A feasible one-leg route is simply a qualifying direct record.
The verifier joins these lists without calling either search tool.
Check sorted tuples of total fare and flight numbers including
multiplicities. Only then compare the two minima. An unavailable
minimum never receives credit. Equal finite minima both receive credit.

Let Y₀ and Y₁ indicate minimum-fare success, g be a deterministic
pre-search choice of transfer and c the fee per public call. Then

    U(g) = Y₀ + g (Y₁ − Y₀) − c.

Both outcomes here are actually executed on identical synthetic
requests in the same unchanged mock inventory. The joint sample need
not assume that archived prompts or label draws are exchangeable.
The two-call upper reference has utility max(Y₀,Y₁) − 2c. Its gain
over g is the probability of a missed attainable minimum minus c.
This formula is exact for the finite set under the declared fee and
says nothing about how equal the internal work is.

The inputs x include a leading one and one active feature in each
of four disjoint blocks. Set Z = Y₁ − Y₀. The fitted linear gate
minimizes

    ‖X b − Z‖² + 4 ‖b[1:]‖².

For any nonzero vector u either the slope penalty is positive or
the constant term contributes n u[0]² > 0. Thus the integer normal
matrix is positive definite and every leading principal minor is
positive. Fraction-free elimination can use these pivots directly.
Back-substitute with rational arithmetic and verify A n = d XᵀZ
for the common positive denominator d of b = n/d. This equality
alone and positive definiteness certify the unique solution. Test
routing with the integer sum of the five active numerators. A zero
means direct even if a floating-point solve would perturb its sign.
The augmented floating-point least-squares check is independent of
the elimination. All labels and sufficient statistics for fitting
are training-only. The held inventory remains a shared public network,
so disjoint endpoint pairs can still share individual legs, dates
and airport identities. Inference beyond this simulator needs a new
test.
