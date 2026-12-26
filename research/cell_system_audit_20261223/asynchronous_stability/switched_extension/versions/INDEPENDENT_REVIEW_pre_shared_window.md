# Independent review: switched asynchronous bounds

Reviewer: cell_research. Scope: static mathematical and source review of the three identified files below, plus inspection of the existing result. No qualification, Hepta, HIA, training, E evaluation, or cloud computation was rerun.

## Verdict

Sections 1–4 are internally consistent under their stated assumptions. Section 5 is correct when every switching comparison uses the same history-window width D (or one fixed global upper bound D_bar used in every version's contraction blocks). That common-window premise should be stated explicitly. The phrase “the next version satisfies its own delay/fairness conditions” currently permits an ambiguous reading with a larger new D_v; under that reading the displayed metric-transfer inequality is not established and can fail. This is a necessary clarification of the conditional theorem, not an observed Hepta instability.

## Proof checks

1. **Indexing.** Step k creates state k+1. After steps t through t+M-1, every component has an updated value by state t+M. At t+M+D the entire window [t+M,t+M+D] lies after this complete round. Consequently L=M+D is sufficient; no extra +1 is needed. Subsequent updates during the drain interval still read a window bounded by K.
2. **Common metric and switching.** For e_i=||h_i-g_i||/w_i and epsilon_i/w_i<=epsilon, a coordinate update obeys e_i(new)<=q max(window e)+epsilon. With R=epsilon/(1-q), its positive excess is at most q times the previous window excess. This uses A(k)w<=qw pointwise, so a shared history-dependent kernel sequence is allowed. Independently chosen kernels or schedules are not covered without an additional cross-kernel mismatch bound or an appropriate scheduling comparison; the text makes that distinction.
3. **Changing disturbance.** K=max(V_m,R_m) is invariant within the block because qK+e_m<=K. After the complete update round and window drain, V_(m+1)<=qK+e_m=max(qV_m+e_m,R_m). The stated expanded maximum has the correct exponents and tail indices. At q=0, the q^0 convention retains the final R term and all other positive powers vanish. The repeated-coordinate example (0,0,1) reaches (3/2,1), so it correctly refutes deletion of the floor term.
4. **Separate contractions counterexample.** A_1(8,1)=(6,1/2) and A_2(1,8)=(1/2,6), satisfying q=3/4. Coordinate clipping is nonexpansive in these weighted maximum norms. The two listed points alternate exactly while zero remains fixed. The incompatible inequalities a>4b and b>4a correctly rule out a common positive diagonal weighting with strict gain bound.
5. **Dwell transfer and units.** With the same component norms, state semantics and history window, kappa_uv=max_i(w_ui/w_vi) transfers the full window norm. Old-version contraction occurs before metric transfer, so the exponent is q_u^n_u. The strict sufficient dwell condition is n_u>log(kappa_uv)/(-log(q_u)) for 0<q_u<1 and kappa_uv>1; q_u=0 requires at least one full block. The 8-step example implicitly has M=1,D=0 and yields exactly 8(3/4)^8=6561/8192. In general n counts complete blocks, not individual updates. Uniform equivalence to a fixed reference norm is needed for a physical-coordinate asymptotic statement; finite fixed versions with positive finite weights provide it. A, B, C and P are sensitivity coefficients between the declared norms; epsilon_i is in the i-th state norm, and division by w_i supplies the common weighted-error scale.

## Requested precision for Section 5

Add an explicit assumption such as:

> All adopted versions use a single preserved history-window bound D_bar. For version v, every full contraction block has length M_v+D_bar, and V^(v) always maximizes over that same D_bar-window. The dwell count n_v is a positive integer. In the numerical dwell example M=1 and D_bar=0.

Merely retaining a larger history is insufficient when its width changes. A one-dimensional illustration is an old version with D_u=0 and q_u=0: an initial error 1 is mapped to 0 in one step. If the next version measures D_v=1, its new window still includes the old error 1, whereas kappa q_u^1 V_start is 0. Using the common maximum delay in the old-version contraction blocks removes this gap. Alternatively a changing-window theorem must include the extra retained-history term explicitly.

## Exact qualification review

The source keeps its dynamical quantities in Fraction arithmetic; its exponent ranges are nonnegative. The adaptive selection is deliberately shared by both compared trajectories. The periodic fairness checker tests every cyclic start, and both oldest and mixed reads stay in the declared [k-D,k] interval. The grid size is 3×3×3×4×2×2=432 trajectories. The update-count formula gives 14,208 coordinate updates, consistent with the saved result. The 69,778 check counter total and stored source digest match the inspected files. These are finite consistency checks, not a replacement for the general proof or evidence that the production system meets its hypotheses. The retained initial harness failure is not counted as a dynamical counterexample.

## Source identities

- `THEORY_ZH.md`: `92ee6f6749d337c59b235ca245a8b3a48749fe9539062ed8858ad9973b610c25`
- `qualify_switched.py`: `fb5b4290230d93872d295bea9cb62af285b47bc38db22be8229548ca3003ce33`
- `RESULT.json`: `37857327011008dd75ad3e918870ee762ea213b615dfc6c2051fe25bc646b357`
