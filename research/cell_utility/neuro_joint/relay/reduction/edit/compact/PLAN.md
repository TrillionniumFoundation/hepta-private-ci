# Can a smaller analytical correction make the whole pass faster?

Use the [same previously scored streams](../PLAN.md), three B-trained
models, original 8-bit star scales and exposed A feedback. Keep the same
raw clip/cast rule with five signed bytes per sender, replacing generic
bit-packing by a validated direct signed-byte copy. Cost each routine
separately, including local features, bytes, second moments or optimization
and solving. A complete pass publishes the current solution at the end
of each of the eight sources. Keep rank, penalty 4 and Brier residual
target fixed. Use the upper triangle symmetric BLAS update with float64
statistics, compare dense legacy scores and payload for the old 241
representation, and check removal against the independently assembled
survivors. No clipping or wire policy changes.

Primary narrow model retains 41 linear coordinates and only the five
matching-coordinate products for each of the same eight edges, for a
total of 81. Two diagnostic models use the same 81 coordinates but
independently permute local axes before pairing (seed 2412890), or use
only one shared symmetric degree-two basis over the five components of
the sum (1+5+15=21). Report exact dimensions and communication. Keep
the full 241 control and the unchanged star. Compare against the
earlier full-tree BP, plus one-pass Adam on the same 81-column objective.
Use the same source ordering and optimizer as before. For a fairer
matched CPU comparison use the same source-sized feature packing for
Adam as for direct solving and 512-row Adam minibatches with partial
tails as before. Measure direct, Adam and full BP on all three seeds,
with three independent timed repetitions per seed in order determined
by RNG 2412891. Report median CPU and wall, pairwise counts, extraction,
pure updates, ledger size and withdrawal. Report timing scope and any
excluded common operations. Wall timing is exploratory. Time pressure
does not change a trial count.

Freeze all programs and model digests before scoring. All three
historical stages use the same held-out original dialogue Brier and
hit, step-balanced accuracy and halves, paired by dialogue with 4,000
resamples (seed 2412892). Require the 81-column correction at full
version to gain at least .001 over unchanged 8-bit star, upper 95%
endpoint of Brier deterioration below .0005 against the old full direct
correction and matched Adam, and below .001 against full tree BP.
Require maximum absolute probability change below 1e-8 for 241 versus
the earlier solution and for each withdrawn direct model against its
surviving ledger. A faster training claim also requires lower median
charged wall and CPU than whole tree BP and matched Adam. Report every
failure. Repeated measurements and seeds are not new users.
