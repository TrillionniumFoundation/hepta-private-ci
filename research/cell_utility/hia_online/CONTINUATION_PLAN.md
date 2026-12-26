# Native probability reconstruction after count edits

Implement D=3/4 and the six-level [interpolated predictor](../generation/discount/README.md)
as one HIA integer program. The input to a request is the five
observed context counts, masses and support widths for a target,
and the zero-order numerator count and total. The trusted caller owns
the index and chooses rows. Its source authorization, lexical identity,
sufficient statistics, empirical usefulness and provenance are not
certified by scoring a request. No raw contexts in published outputs.
Require exact lengths and a bounded profile. Reject malformed local
count summaries before writing any probability. Test negative cases
including the last field of the last row, minimal and maximal allowed
values and deterministic half rounding.

Represent one as 2^40 in u64. Round the base to nearest with upward
ties, then round each nonempty interpolated level to nearest with
upward ties. Bound zero-order counts by 257 per symbol, mass by
257 squared, and each other mass by 2^21. Prove absence of wrap for
valid counts and bound absolute error. If the result is zero count a
zero, never report a finite cost on a zero-probability true outcome.
For each previously used teacher panel and both SGD panels, check
every distinct true query against an independent integer evaluation,
measure absolute errors, number of rounded zeros, and loss differences.
Check complete alphabet sums for a fixed sample of observed histories.
Allow a finite precision discrepancy in sums and document why.
Report wall time for actual native calls separately from building the
bank and wire, compiler and isolated process timing. Require each word
to agree and error <=3/2^40 plus float64 measurement tolerance.
Use the same pinned native compiler and isolated worker as
[the sparse readout](SPARSE.md). No fallback, private data, credential
use, production deployment or operational conclusions.
