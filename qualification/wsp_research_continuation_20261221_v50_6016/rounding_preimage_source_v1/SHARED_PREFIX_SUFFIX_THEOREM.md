# Shared forward prefixes and reverse thresholds

Status: new derivation only, with no all147 experiment or new native implementation.

Fix one common parent theta0 and H48. Every family changes one coordinate of that parent. The recorded147 families use the original563a checkpoint; e6 differs at coordinate56 and must not silently replace that parent for other-coordinate families. The current coordinate56 study is unaffected because that is its free coordinate.

For one Q row compute p_j=RN64(w_j^0*h_j), x_0=+0, x_(j+1)=RN64(x_j+p_j), and q0=RN64(x_48+b0) once. The other two Q rows and fixed terminal scores determine a common competing action/score for all coordinate families in this row. Convert first-legal winning into q>=t using c or next(c), as in the main proof.

Let I_c(t)=ceil64((prev(t)+t)/2-c,even(t)). Set T_48=I_b0(t), then T_j=I_pj(T_(j+1)) for j=47,...,1. For coordinate j=0,...,47 the full inverse is

RN64(w*h_j)>=I_xj(T_(j+1)).

Apply the exact rounding cut, divide by h_j (flipping direction for negative h_j), and project onto this coordinate's declared binary32 domain. A variable bias directly inverts RN64(x_48+b)>=t.

Proof: T_(j+1) contains only fixed operations after j; x_j contains only fixed operations before j. Neither contains the varying coordinate. Each reverse step is an equivalence, so shared thresholds equal those from a separate inversion. The competing scores stay fixed for each row. This reuses work across separate single-coordinate families; it does not authorize simultaneous edits. Intersect state constraints separately for each coordinate.

## Operation bound

Each row needs48 suffix inverse additions (bias plus47 products) and48 prefix inverse additions, for96. Separate inversions need sum_(j=0)^47(49-j)=1224 inverse additions for the non-bias coordinates. Both approaches still pay their product cuts and domain projections; bias adds one direct cut/projection.

All three rows share144 rounded products and147 rounded additions per state. At most288 inverse-addition projections and147 domain projections then suffice for all147 single-coordinate constraints. This is O(N*d), d=147, high-level circuit work rather than O(N*d*48) separate inversion, independent of the number of weights in each rank domain. It is a source-derived arithmetic bound, not measured speed or a general neural-editing optimality claim.

## Current-domain native capacity

Under |inverse threshold|<2^510, represent dyadic addition cuts in units2^-1075. Their magnitudes are below2^1585; a temporary sum is below2^1586. Write h=H/2^1074 with |H|<=2^1074, and the final product cut d=D/2^1075. Then the weight cut is D/(2H).

In the current negative binary32 binade, w0=-M0*2^-31 with M0<2^24. Its offset cut is (D*2^31+2*H*M0)/(2*H). Normalize the denominator sign. The numerator magnitude is below2^1617 and denominator magnitude at most2^1075. Thus26 unsigned64-bit limbs (1664 magnitude bits plus a separate sign) suffice for these inverse intermediates and stated carries. This does not cover arbitrary exact unrounded F64 products, all NDU arithmetic, or general multi-binade projection.

First compare the offset cut with0 and4338 by exact cross-products. Outside that domain the cut is constant/empty. Inside it, its floor quotient has at most13 bits, so13 shifted subtract/compare steps suffice, retaining the exact remainder for strict/non-strict projection. These are integer division steps, not model probes.

Existing research HIA RNE64 primitives could compute the fixed forward cache. A new inverse kernel still requires verified limb operations, neighbour/parity handling, directed projection and complete artifact/owner integration. This document neither builds it nor upgrades the installed live profile.
