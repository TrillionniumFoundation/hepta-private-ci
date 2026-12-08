# K=3 fixed TRAIN-only functional low-rank block solve

This protocol follows the reviewed derivation in
../supervised_basis_v1/BLOCK_OBJECTIVE_PROOF.zh-CN.md.
No future arrays, new cohort, hyperparameter grid, recurrent encoder step,
teacher call, retention claim, adoption or D/E claim is permitted.

## Fixed inputs and cohort

All original TRAIN configurations: streams 930823/930827; model seeds
860201/860203; hcsn/ordinary_linear; dt 0.025/0.0125. Each has 64 times,
4 members and two numerical views: n=512, m=256, not independent sample N.
The original 104-event history and source state arrays remain immutable.

Manifest pins:
- TRAIN: 95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e
- supervised final heads: 514b2cafbbba0769d1623c50495d914e8ef1f1da77ce73be60d495331e830f5d
- old CV heads: bd547e7f06f3602e97669cd7cdfe7f5d8d2fcbda2149131a544800d2b1bf35f1
- old PCA bases: 8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33

Only these complete pinned inputs are opened. Their manifest and every member
are rehashed before/after. If the retired original UNKNOWN TRAIN directory has
appeared, stop; do not merge its effects or call its cost zero.

## One objective and exact initial meaning

Use saved common c28, provisional d226/q4, and original output_scale unchanged.
Z_p=F_p/diag(c); L_p=diag(d_p/c), L_s=diag(d_s).
J=data/n + 10*mesh/m + 1e-4*(sum||L_p B A_p||^2+||L_s C||^2).
Report all three terms, per-output/per-family risk in original output_scale,
and both dt views separately. No data RMS is re-estimated after a basis update.

Start from the saved final refit Q and H=diag(scale26)^-1 K diag(output_scale/q);
split H into eight A_p and original slow C. Check its prediction against the
complete saved refit prediction. This start already used the previous supervised
basis/whole CV search; those costs and failures remain in lineage.

Compute complete original full-provisional and old CV-PCA reference coefficients,
predictions and J under the SAME new objective. The old methods were not trained
under the same head objective; this is an explicitly conditional TRAIN diagnosis,
not a retrospective replacement of their old scores.

## Fixed updates and gates

For every configuration perform A/B, A/B, A/B, final A: maximum 7 least-squares.
A jointly solves all A_p and C using 994x26 with 4 right-hand sides.
B jointly solves B and C using 3976x92 with one vector right-hand side.
All full singular spectra, numerical ranks, default rcond thresholds, design
shapes and stationarity/residual information are preserved.

Use NumPy float64 lstsq(rcond=None). A numerical rank below the design width or
nonfinite result stops that configuration with its previous accepted candidate;
do not restart, change rank, add directions or change ridge. Other configurations
continue, so an early stopped member is not dropped from the cohort.

A candidate is accepted only if its computed finite J_after <= J_before.
A finite increasing proposal is saved and rejected without retry.
Every B proposal also receives an explicitly charged 28x3 SVD rank check
(s_min > max(shape)*eps*s_max) and reduced QR. Degeneracy stops the configuration.
Sign Q columns by their first largest-absolute entry and update the matching R
row. Apply B=Q and A_p=R A_p; slow C is unchanged.

Check QR orthogonality <=2e-12 and basis/product/prediction transport with
2e-10*(1+reference maximum). A failed check stops with the old candidate.
These are numerical checks, not exact-real machine proofs. Save both pre-QR and
post-QR measured J; require each <= pre-B J before accepting the final proposal.
Tiny QR arithmetic differences are reported, not called exact bit preservation.

## Cost and evidence

The cohort cap is 56 solves: 32 A and 24 B. At full completion these expose
114688 scalar TRAIN target entries to solver right-hand sides. If an early
numeric stop reduces that count, report actual counts and the failed attempt;
do not claim the capped count actually ran.

Every objective/risk evaluation adds a separately counted 2048 target-residual
terms. Each explicit augmented solver residual/stationarity reconstruction also
reads 2048 target terms, counted separately from its solver RHS equations.
Before each solve, the original candidate's augmented-design residual must
match its separately evaluated J within 2e-10*(1+abs(J)); this also charges
2048 target-residual terms. After solving, the independently evaluated proposal
must match its augmented residual objective using the same numerical check.
All design construction, basis-products, QR, extra rank SVD, failures,
parameter snapshots, array reads, manifest hashing, elapsed times and RSS count.
No equality of wall time is inferred from identical algorithms or shapes.
ordinary receives the same initialization rule, three rounds, gates and costs.

Save complete final/each-proposal B,A,C; common coefficients; predictions,
data/mesh/penalty residual arrays; solver spectra; source pins and raw job
receipts. Full, oldCV and original refit references are retained. No candidate
is exported through native Dataset/CURRENT or qualified as a future-tested model.

No extra iteration is allowed after inspecting TRAIN. Any subsequent method
requires a new frozen protocol. This experiment can diagnose optimization or the
shared-rank restriction only; it cannot establish future benefit or preservation.
H utility/adoption HOLD, UNANCHORED, retention NOT_ASSESSED, old clock 5 observed
+1 UNKNOWN and original unknown cost remain unchanged.

