# Compute publisher allocations directly from decreases

Keep the exact [publisher intervention](../direct_flight_offer/PLAN.md),
same eight endpoints and root, same one purchase per buyer-day,
16 reassigned placements and original placement separate. No new
price labels or actions. Use only previously paid legs. The proposed
calculation requires complete local decreases, including suppressed
alternatives as in [the evidence audit](../direct_flight_evidence/PLAN.md).
Its input is not available from actual uploads alone.

Represent each incremental hit, charged upload and charged reply for
one slot at one publication as a count of nonempty intersections minus
an exclusion term. Allocate these indicators by exact integer arithmetic
with denominator 8!. Verify the contribution formula for all disjoint
ordered pairs of eight-bit sets with nonempty positive side. Include
same-price ties, a later cheaper offer, simultaneous replacements,
inactive recipients and root-only offers.

For each transport block split actual cost into six bytes per record
plus the residual of [the real packing rule](../direct_flight_carry/PROOF.md).
A block of zero to two records has zero residual. Test whether each
publication is guaranteed to be in that regime across **all** subsets,
not just the realized one. Where not guaranteed, enumerate only the
relevant participants needed to settle that publication's correction.
Keep a synthetic nonlinear case and report the failure of incorrectly
ignoring the correction.

Rebuild all 256 coalition costs separately and compare with the prior
frozen values and allocations. Time the direct method without that
reference loop, and time building the original indicator table for
the same inputs. Time the full Python method and HIA v9 and optimized
C variants on the same records. Restrict native claims to the actual
integer contribution calculation they execute. Verify all legal
pairs and invalid inputs before timing. Report build, framing,
steady-state calls and full calculation separately, both directions.
Do not conflate reducing the auditor's calculation with earning new
value or eliminating its information costs.
