# Coupling online Cell edits to asynchronous Neural Circuit stability

## 1. Problem and scope

A fixed Cell circuit can have a valid contraction proof while repeated model edits invalidate its error bound. Conversely, a sequence of edits can decrease a fixed empirical objective without improving deployed prequential loss. These are separate conditions. This note supplies a sufficient tracking condition for time-varying circuits, explains how a fixed-feature head edit can enter that condition, and gives a counterexample to checking each graph's spectral radius separately.

This is a self-contained conditional derivation. The existing HCSN finite live controls used fixed parameters (parameter age zero), four two-state Cells, and controlled local owner/source guards. Their observations do not become an experiment with adaptive parameters through this derivation. The exact FTRL derivation and actual prequential P01 have separate source and execution identities.

## 2. State, gain and timing assumptions

Let X = product_i X_i be a nonempty closed complete product state space. Each coordinate space has norm ||.||_i. Fix positive weights w_i and define

    ||x||_w = max_i ||x_i||_i / w_i.

For every logical transition time t, a map F_t:X->X is a contraction in this SAME norm, with a common 0<=kappa<1. A sufficient, directly checkable condition is a nonnegative block gain matrix A_t satisfying

    ||F_{t,i}(x)-F_{t,i}(y)||_i
       <= sum_j A_{t,ij} ||x_j-y_j||_j,
    A_t w <= kappa w

for every admitted version t. This condition covers changing edge weights or routing only when every resulting complete map satisfies the common inequality. It does not follow just from a stable graph at a previous version.

Assume a uniform map-drift bound

    sup_{x in X} ||F_{t+1}(x)-F_t(x)||_w <= delta.

The index is a logical transition counter. Delta is not a per-second budget unless a separately verified conversion from wall time to transitions exists.

At transition t, a nonempty or possibly empty set U_t of coordinates updates. An updated coordinate applies one internally consistent map version F_{sigma_i(t)}, using a possibly different state age for each input coordinate:

    x_i(t+1) =
       F_{sigma_i(t),i}(
          x_1(tau_i1(t)), ..., x_n(tau_in(t))
       ) + error_i(t).

Nonupdated coordinates hold their previous value. The assumptions are:

1. State ages: t-D <= tau_ij(t) <= t, for a fixed integer D>=0.
2. Parameter/version ages: t-P <= sigma_i(t) <= t, for a fixed integer P>=0.
3. Fairness: in every H consecutive transitions, every coordinate updates at least once, H>=1.
4. Actual update error: ||error_i(t)||_i/w_i <= epsilon.
5. Every resulting state stays in X. An actual nonexpansive projection may provide this if its behavior is included in the map/error accounting.
6. Required initial history and initial map versions exist for negative indices, or the theorem starts at an index with all required prior values defined.

A mixed vector of delayed coordinates belongs to X because X is a product. That fact would not hold for an arbitrary coupled state constraint set; such a set needs a separate invariant-domain argument.

A common version for all coordinates is unnecessary. Each single coordinate update must, however, correspond to an actual consistent F_sigma, not an unbounded mixture of unversioned parameters. These assumptions are mathematical obligations of a runtime admission and source-lease protocol, not properties supplied by an unsigned digest or a local numerical receipt.

## 3. Moving fixed points

By completeness and the common contraction, each F_t has a unique fixed point z_t in X. For consecutive versions,

    ||z_{t+1}-z_t||_w
    <= ||F_{t+1}(z_{t+1})-F_{t+1}(z_t)||_w
       + ||F_{t+1}(z_t)-F_t(z_t)||_w
    <= kappa ||z_{t+1}-z_t||_w + delta.

Therefore

    ||z_{t+1}-z_t||_w <= delta/(1-kappa).             (1)

For b>=a, telescoping gives ||z_b-z_a||_w <= (b-a)delta/(1-kappa). This fixed-point drift amplification is one source of the squared stability margin in the final tracking bound.

## 4. A finite block tracking theorem

Set B=H+D and take block endpoints a_k=kB. Define the error envelope using the last D+1 actual states against one fixed target at the endpoint:

    E_k = max_{s in [a_k-D, a_k]} ||x(s)-z_{a_k}||_w.

Let

    C = epsilon + (B+P)delta,
    b = B delta/(1-kappa),
    R = C/(1-kappa) + B delta/(1-kappa)^2.            (2)

Then

    E_{k+1} <= R + kappa max(E_k-R,0),                (3)

and consequently

    E_k <= R + kappa^k max(E_0-R,0).                  (4)

At k=0 the convention kappa^0=1 is used, including when kappa=0.

The constants are deliberately sufficient and conservative. This does not claim the best possible rate.

### Proof

Fix a block beginning at a=a_k and keep z_a fixed throughout this argument. Any map actually used during the next B transitions has index between a-P and a+B-1. Telescoping the map-drift bound gives

    sup_x ||F_sigma(x)-F_a(x)||_w <= (B+P)delta.

Let M=max(E_k,C/(1-kappa)). Every history state at indices [a-D,a] is within M of z_a. Inductively suppose every available state through time t in this block has this property. A coordinate that updates at t has distance at most kappa M+C from z_a, which is <=M. A coordinate that holds also remains within M. Thus every state in the block remains within M. This induction includes independently stale input coordinates, because each coordinate's normalized distance is bounded by M.

Fairness guarantees that each coordinate has updated at least once by state time a+H. Every update in this block has distance <=kappa M+C from z_a; after that first update a held coordinate preserves this tighter bound, and a later update also satisfies it. Hence all states at times [a+H,a+B] satisfy

    ||x(s)-z_a||_w <= kappa M+C.

The last D+1 state times at the next endpoint are exactly [a+B-D,a+B]=[a+H,a+B]. Applying (1) to change target from z_a to z_{a+B} gives

    E_{k+1} <= kappa max(E_k,C/(1-kappa)) + C+b
            = max(kappa E_k+C+b, C/(1-kappa)+b).      (5)

Equation (2) is R=(C+b)/(1-kappa). If E_k>=R, the first term in (5) is kappa E_k+(1-kappa)R and the second is <=R. If E_k<=R, both terms are <=R. This proves (3). Iteration proves (4). No probability statement or unobserved delay distribution is required.

### Fixed-map specialization

With delta=0, R=epsilon/(1-kappa), and the bound reduces to the ordinary quantized asynchronous contraction envelope. No spurious extra factor 1/(1-kappa) is imposed on the fixed-map numerical error.

### Application as an admission budget

If a required steady tracking tolerance is tau>epsilon/(1-kappa), a sufficient map-drift budget is

    delta <= [tau-epsilon/(1-kappa)] /
             [(B+P)/(1-kappa) + B/(1-kappa)^2].      (6)

This is a map-drift allowance, not an arbitrary Euclidean weight-distance allowance. The common gain bound, invariant domain, actual numerical error and temporal assumptions must remain valid for every admitted edit.

## 5. Conditional numbers for the current controlled HCSN circuit

The existing fixed-parameter live design uses kappa=111/128, H=2, D=2, P=0 and epsilon=197/(4*2^24). Its fixed-map tube is exactly

    R0 = 197/(17*2^19).

For tau=1/16, equation (6) permits the conditional sufficient value

    delta_max = 9466603/38923141120.

Here F_t is the continuous proxy map used in the gain derivation. The actual quantized coordinate update is represented by that proxy plus the uniformly bounded error epsilon, evaluated on the actual delayed state. Uniqueness of z_t belongs to the continuous proxy map; this argument does not assert that the quantized transition system has a unique fixed point. Quantized states may remain in a bounded cycle inside the stated error envelope.

These numbers are algebraic substitution, not a measured adaptive-training result. They apply only if each newly edited complete map preserves kappa=111/128, the same uniform epsilon, and the other assumptions. The current numeric error bound depends on actual operators and quantization; it must be revalidated after a changed head or route. It cannot be copied just because a new model has the same shape.

The two existing opposite-context runs deliberately cold-initialized separate contexts. Their design's possible context-map change 9/128 is much larger than this small per-transition tracking allowance. Cold initialization of two contexts therefore supplies no evidence of continuously tracking that context switch.

## 6. How an actual head edit can enter the map bound

For a fixed normalized feature vector phi(x) with ||phi(x)||_2<=Phi, a linear output head W has

    ||(W_new-W_old)^T phi(x)||_infinity
       <= Phi max_j ||delta_w_j||_2
       <= Phi ||W_new-W_old||_F.                      (7)

If all feature coordinates have absolute value at most 1, including one constant bias feature, Phi<=sqrt(H_hidden+1). The words and input/output values of a fixed-point artifact must first be converted using their actual scale factors. Applying (7) directly to raw Q12 words as if they were normalized weights is invalid.

Suppose the complete circuit map depends on the model's normalized output through a uniformly L_out-Lipschitz interface, with all other terms fixed. Then

    delta <= L_out Phi ||W_new-W_old||_F.             (8)

A saturating readout may reduce actual drift, but (8) must use a bound for the actual deployed composition, including all routing/normalization steps. Changes to the feature extractor require a separate feature-drift term. Changes to the input/context add their own map-drift contribution. The existing exact head-bound routine can contribute evidence; it does not establish L_out or the circuit-wide invariant domain by itself.

A prospective integration can enforce: fixed cohort anchor and exact observation identities; a candidate from the unchanged rank-one solver; actual integer objective and guard checks; uniform circuit gain and map-drift checks; independent predictive utility/cost evidence; and one current owner adoption transition. Passing any one condition does not imply the others.

## 7. Why individual graph stability is insufficient

Consider two nonnegative two-coordinate gain matrices

    A0 = [[0,2],[0,0]],   A1 = [[0,0],[2,0]].

Each matrix squares to zero, so each has spectral radius zero. But A1 A0=diag(0,4), and alternating the maps can expand a component by a factor of four every two transitions. There is no positive w and common kappa<1 satisfying both A0 w<=kappa w and A1 w<=kappa w: the two required inequalities imply 4<=kappa^2.

The phenomenon also appears on a bounded invariant product space. Let c(u)=max(-1,min(1,u)), and define

    F0(x,y)=(c(2y),0),  F1(x,y)=(0,c(2x))

on [-1,1]^2. Each individual map has the unique fixed point zero and reaches zero after two repeated applications. Starting at (0,1/10), alternating F0,F1 reaches the nonzero period-two orbit (1,0),(0,1). Thus individual-version convergence does not prove convergence of a changing circuit.

A graph admission rule therefore needs a common contraction/small-gain condition or another explicitly established switching-system argument. Counting more Cells, checking each diagonal retention coefficient, or verifying each candidate's independent spectral radius does not close this gap.

## 8. Learning utility and topology changes remain separate obligations

The exact anchored FTRL theorem bounds unquantized chronological minimizers. For an actually deployed head, the signed term sum_t w_t(||d_t||^2-2<r_t,d_t>) accounts for the difference between deployed and exact predictions. Rejected updates, quantization, delayed adoption and changed anchors can all contribute. The eight-step counterexample keeps improving the integer ridge objective while accumulating positive deployed regret against the zero comparator.

Likewise, (4) bounds state tracking around a moving fixed point; it does not say that the moving fixed point produces useful answers. A useful-work reward needs observable task outcomes and complete charged costs independently tied to the deployed version. Circuit stability and useful-task generalization need different checks.

Birth/retirement of Cells changes state dimension. The theorem applies directly only after a fixed-dimensional embedding and an invariant interpretation of inactive coordinates have been established, or after a separately proved transition between state spaces. A planned warm start, an intuitive biological analogy or a head-level residual does not supply that proof.

A practical sufficient route is to admit edits in frozen epochs, co-version the graph and model artifact, cap state and parameter ages, retain actual source/owner identities, and validate a common weighted gain vector before publication. Relaxing that route is a further research problem. HIA may implement these bounded operations and their checks efficiently; the mathematical assumptions and utility evidence are still required.
