# What this diagnostic can separate
The frozen feature is z_i=(private_h_i,1) in R^17. For each position p and token a, B[p,a,:] includes its sixteen weights and bias. The target constraint is (B_t-B_j) dot z_i >= gamma for every legal rival j.
The stored pre-cast iterate is reconstructed once; the archived original had only hashes of its rounded F32 words and heads. Matching those commitments ties the rounded result to the old run. It cannot recover a unique prior F64 iterate from rounding alone.
The paired score arrays isolate two observed effects: generated B64 versus round32(B64) evaluated with F64 dot products; and that promoted rounded matrix versus actual F32 TF.linear. The latter includes the original kernel's accumulation/bias rounding. None of these F64 computations is labeled exact arithmetic.
For two anchors i,k with different target tokens a,b at a common position, the two real-arithmetic inequalities imply
  (B_a-B_b) dot (z_i-z_k) >= 2 gamma.
If z_i=z_k they conflict. Otherwise, for soft center S and edit D, Cauchy-Schwarz gives the necessary real-affine condition
  ||D||_F >= max(0, 2 gamma - (S_a-S_b) dot (z_i-z_k)) / (sqrt(2) ||z_i-z_k||_2).
This is a diagnostic condition for the real affine inequalities. It is not automatically a certificate for the finite F32 head; a separate arithmetic bound would be required.
An augmented feature dominated by its common bias can make sequential target/rival projections mostly interfere through that bias. The actual all-open-fridge trial is consistent with such interference but does not measure it. Exported Z/parameters and final rivals make this hypothesis checkable without retraining.
A low numerical row rank is not by itself an obstacle to inequalities: unlike the old interpolation equality problem, 24 rows need not be independent for all margin inequalities to be feasible.
A possible later preconditioned or block method must keep original-space box [-4,4], combined R=8 and actual F32 certification. Whitening changes the metric: an Euclidean projection in transformed coordinates is not automatically minimum norm in the original head parameters.
This diagnostic does not select, run or tune that later method, does not use eval, does not add sweeps, and does not change the original CE conjunction or four-modality B gate. It yields train-only linear observations for a separately frozen proposal.
