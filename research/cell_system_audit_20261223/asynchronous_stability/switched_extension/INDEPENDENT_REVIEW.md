# Independent review: switched asynchronous bounds

Reviewer: cell_research. Scope: static mathematical and source review of the three identified files below, plus inspection of the existing result. No qualification, Hepta, HIA, training, E evaluation, or cloud computation was rerun.

## Verdict

GO for the conditional mathematical statements and the finite qualification scope. The initial review requested an explicit common history-window premise for Section 5. The revised text now fixes one D_bar for every adopted version and every V, uses L_v=M_v+D_bar, requires integer n_v>=1, and states the distinct zero-delay and delayed examples. This closes the identified gap. No remaining mathematical blocker was found within this review scope; no production stability, task benefit or RSI claim follows.

## Proof checks

1. **Indexing.** Step k creates state k+1. After steps t through t+M-1, every component has an updated value by state t+M. At t+M+D the entire window [t+M,t+M+D] lies after this complete round. Consequently L=M+D is sufficient; no extra +1 is needed. Subsequent updates during the drain interval still read a window bounded by K.
2. **Common metric and switching.** For e_i=||h_i-g_i||/w_i and epsilon_i/w_i<=epsilon, a coordinate update obeys e_i(new)<=q max(window e)+epsilon. With R=epsilon/(1-q), its positive excess is at most q times the previous window excess. This uses A(k)w<=qw pointwise, so a shared history-dependent kernel sequence is allowed. Independently chosen kernels or schedules are not covered without an additional cross-kernel mismatch bound or an appropriate scheduling comparison; the text makes that distinction.
3. **Changing disturbance.** K=max(V_m,R_m) is invariant within the block because qK+e_m<=K. After the complete update round and window drain, V_(m+1)<=qK+e_m=max(qV_m+e_m,R_m). The stated expanded maximum has the correct exponents and tail indices. At q=0, the q^0 convention retains the final R term and all other positive powers vanish. The repeated-coordinate example (0,0,1) reaches (3/2,1), so it correctly refutes deletion of the floor term.
4. **Separate contractions counterexample.** A_1(8,1)=(6,1/2) and A_2(1,8)=(1/2,6), satisfying q=3/4. Coordinate clipping is nonexpansive in these weighted maximum norms. The two listed points alternate exactly while zero remains fixed. The incompatible inequalities a>4b and b>4a correctly rule out a common positive diagonal weighting with strict gain bound.
5. **Dwell transfer and units.** With the same component norms, state semantics and history window, kappa_uv=max_i(w_ui/w_vi) transfers the full window norm. Old-version contraction occurs before metric transfer, so the exponent is q_u^n_u. The strict sufficient dwell condition is n_u>log(kappa_uv)/(-log(q_u)) for 0<q_u<1 and kappa_uv>1; q_u=0 requires at least one full block. The 8-step example implicitly has M=1,D=0 and yields exactly 8(3/4)^8=6561/8192. In general n counts complete blocks, not individual updates. Uniform equivalence to a fixed reference norm is needed for a physical-coordinate asymptotic statement; finite fixed versions with positive finite weights provide it. A, B, C and P are sensitivity coefficients between the declared norms; epsilon_i is in the i-th state norm, and division by w_i supplies the common weighted-error scale.

## Common-window clarification: closed

The initial review and its source identities are retained in `versions/INDEPENDENT_REVIEW_pre_shared_window.md`. The former wording allowed an ambiguous larger-new-window interpretation; a scalar old D=0,q=0 update can erase current error while a new D=1 window still contains earlier error. Section 5 now expressly excludes that use and carries the same D_bar-window across metric transfer.

The added source example preserves D_bar=2, updates both components each step (M=1), and performs eight complete three-step blocks per version, hence 24 steps. Its oldest read is exactly k-2. The zero comparison trajectory is a fixed trajectory for both clipped maps, so norm(history[s],weight) is the actual trajectory difference. The inside-window bound uses q^floor((step+1)/3), with indices covering all three stored states, then converts the entire same window by kappa. Four version segments yield 96 inside-window checks and four metric-transfer checks. A further exact scalar comparison records the window-enlargement counterexample. All added dynamical arithmetic remains Fraction arithmetic.

## Exact qualification review

The source keeps its dynamical quantities in Fraction arithmetic; its exponent ranges are nonnegative. The adaptive selection is deliberately shared by both compared trajectories. The periodic fairness checker tests every cyclic start, and both oldest and mixed reads stay in the declared [k-D,k] interval. The grid size is 3×3×3×4×2×2=432 trajectories. The update-count formula gives 14,208 coordinate updates, consistent with the saved result. The revised 69,879 check counter total and stored source digest match the inspected files. The 432 trajectories and 14,208 updated components count the original grid; the explicit switching/counterexample/dwell checks are separately enumerated and must not be added to the grid counts implicitly. These are finite consistency checks, not a replacement for the general proof or evidence that the production system meets its hypotheses. The retained initial harness failure is not counted as a dynamical counterexample.

## Source identities (final static review)

- `THEORY_ZH.md`: `df0620a34369fa4f5bf1eaacf6294997e7dcb194e5a462f757c8d9ee99d2c711`
- `qualify_switched.py`: `063fb35ad0eeda385a6e4f415684c00671d27719c7b5883387fba2860e2fc358`
- `RESULT.json`: `96f91f1298ecb14ad620ed925adcf688947b31e284627ca2766ddf8bef022d50`
