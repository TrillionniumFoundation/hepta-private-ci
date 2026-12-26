# Recover all eight exact permutation marginals from 127 complementary pairs

For the [supplier cube](../direct_flight_cooperate/PLAN.md) compare the
ordinary 1024-edge sum with a direct linear transformation using
127 complementary differences, the full-minus-empty utility and
integer efficiency. Domain is 256 signed 32-bit scores per game,
represented as little-endian unsigned words shifted by 2^31.
Return eight exact signed numerators with common denominator
8 times 8 factorial. This is arithmetic on already evaluated
counterfactuals. It neither produces missing subset scores nor
reduces the needed online information.

Implement the complement kernel in pinned HIA v9 and optimized C.
Retain a compiled C direct-edge reference. Verify all 256 basis
vectors, signed extremes, malformed lengths, and all 272 games
(34 placements, two policies, four accounting metrics) against
the original integer marginal formula. Report assembly, native
build, loading, pack, call, decode and repeated native loop
costs separately. Reverse order. No changes to the economic
definitions, new evaluations or grants.
