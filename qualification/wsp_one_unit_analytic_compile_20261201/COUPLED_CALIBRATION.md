# Coupled calibration and its limits

This post-hoc diagnostic adds no new weight candidate and accesses no new holdout. The four previously frozen physical checkpoints remain unchanged.

Let C_old be max(0, old call score, old put score), and C_new the corresponding new terminal maximum. Set all three continuation scores to Q'_a = Q_a + C_new - C_old. In exact real arithmetic Q'_a - C_new = Q_a - C_old and pairwise continuation differences are unchanged. If the winning continuation margin is strict, this preserves whether continuation beats the terminal maximum. It explains why changing only belief confidence can move the stopping boundary.

This algebra does not by itself preserve the original six-action selector. STOP has index 0, continuation indices 1-3 and terminal directions indices 4-5. If a zero terminal anchor becomes positive, ties can move from STOP to continuation; the opposite change can move a continuation tie to STOP. Binary64 addition can also erase an originally strict margin. Three explicit counterexamples are part of the evidence. Therefore this gauge is not a universal floating-point policy certificate.

The already-tested terminal score-word permutation is stronger: it keeps the terminal maximum and all continuation/STOP words unchanged. When a strict terminal direction correction is certified by the analytic posterior interval, it changes only direction, preserves stopping and admits a coupled nonnegative gain proof. Replacing probability magnitude and transforming continuation scores is a distinct runtime profile, not an already-proved fixed-weight edit.

The new finite-world controls are: old Q with the compiled B output; the coupled calibration gauge; and an oracle terminal word permutation. The oracle control uses the disclosed own-law graph and cannot be promoted as an online model that possesses unknown market truth.

A 2x2 factorial decomposition separates Q-column pruning and B replacement. For gains g10, g01, g11 relative to KEEP, the Q contribution is (g10+g11-g01)/2, the B contribution is (g01+g11-g10)/2, and their interaction is g11-g10-g01. These exact per-world identities describe this specific intervention pair, not a general causal claim about future market performance.
