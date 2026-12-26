# Can overlapping groups preserve useful mixtures in one tree pass?

Retrospective experiment on the [same 48 endpoints](../projection/README.md).
Keep all92, the 32 reachable coordinates, pinned archives, disjoint task
partitions, local models, public tree schedule, validation moments, ridge
1/256, score metrics and tie rule. Freeze all predictions before opening
the scoring panel. Do not tune projections or pick seeds by validation
or scoring labels. No new users, task identities or prospective holdout.

## Overlapping memberships and constraints

Give each member a public binary feature vector z of r bits plus an
intercept. Use the previous folded Gaussian projection (primary), plain
hyperplanes and independent uniform random patterns, seeds 2412290 to
2412321 inclusive. Reproduce the first three Gaussian rows and offsets
as before and continue with the remaining rows and offsets. The primary
setting is r=4 with six-bit probability quantization. Also run r=6 with
four bits to trade precision for dimension.

One upward reduction adds a histogram of bit patterns and sums of the
quantized priors for every set bit and the intercept. Return counts and
rounded per-column means in one broadcast. Encode the histogram as a
weak composition of the public subtree size. Use fixed-length binary
frames with 19-byte headers. Pad both settings to exactly 14,850 bytes
in total per draw, as in the hard-bucket experiment. Verify every frame,
including padding and real 48-process POSIX pipe delivery for at least
the primary and independent uniform controls. Separately count fixture
I/O. Prior-only packets reveal individual contributions on some links.
Pattern histograms can reveal more membership detail than earlier
buckets. Do not upload individual validation moments or raw identities.

Exclude self, restrict peer coefficients to a linear combination of
the overlapping membership columns. Recover their squared norm and
total mass exactly from the histogram. Solve a strictly concave reduced
problem, certifying nonnegativity on every occupied pattern, sum at most
one and a dual gap at most 1e-9 up to 1e-10 feasibility tolerance. Clip
the final probability prior if rounding pushes it outside [0,1]. Audit
clipping. Compare with the signed unconstrained readout from exactly
the same messages, tracking negative mass, total mass violations and
clipping. Never credit signed mixtures as convex combinations.

## Attribution and decision

Compare to equal-byte hard buckets and independent uniform overlapping
features, plus the existing full, no-communication and central controls.
Compute offline unrounded overlapping moments as an unpaid diagnostic
and separate validation losses from subspace restriction, quantization,
and relaxing the constraints. Check the reduced objective against direct
expansion on individual priors. Report rank, optimization error,
conditioning and seed dispersion, including failures.

Primary success requires that the averaged folded r=4 convex result have
Brier increase at most 0.001 and hit loss at most 0.005 versus direct
full in every domain. Report separately whether it beats direct full,
the matched random and the hard folded control in Brier using negative
upper endpoints of paired 95% whole-task intervals (4,000 draws, seed
2412267) with no lower point hit rate. Preserve results of all arms,
never ensemble seed predictions, and describe limitations.
