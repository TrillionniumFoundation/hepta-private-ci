# A sufficient Cell birth, activation and retirement construction

## Scope

This note supplies a constructive dimension-change argument for the common weighted contraction required by DYNAMIC_CIRCUIT_TRACKING_V1.md. It is a mathematical admission rule for a bounded Cell circuit. It does not establish task utility, actual production topology adoption, representation learning, privacy erasure or a foundation model.

## 1. One additional coordinate

Let the existing complete circuit map F on a product space X have a nonnegative block gain matrix A and a positive weight vector w. Fix a common target 0 <= kappa < 1 such that

    A w <= kappa w.

Add a new coordinate z in a complete bounded space Z. Assume the actual augmented map preserves X times Z, and has block gain matrix

    A_plus = [[ A, v ],
              [ b^T, r ]],

where v and b are nonnegative, and 0 <= r < kappa. These are gains of the actual composed map, including routing, normalizations and any projections. They are not names or nominal weights copied from a model manifest.

For a chosen positive new coordinate weight u, define w_plus=(w,u). Direct block multiplication gives

    A_plus w_plus <= kappa w_plus

if and only if

    v_i u <= s_i := kappa w_i - (A w)_i,   for every old coordinate i,     (1)
    b^T w <= (kappa-r) u.                                               (2)

Thus the new circuit is a contraction in the fixed weighted maximum norm with weights w_plus. The proof is the same coordinate Lipschitz bound used for the existing circuit; there is no appeal to an eigenvalue heuristic.

For a fixed old w, put L=b^T w/(kappa-r) and U=min_{i:v_i>0} s_i/v_i, with U=+infinity if v=0. A positive admissible u exists exactly when there is a positive number in [L,U]. In particular, if L=0 and U=0 there is no positive choice: cancelling both sides in a product inequality would incorrectly accept that case. If L>0, the criterion is simply L<=U; if L=0, it is U>0.

The choice of u affects the meaning of an error tolerance: a weighted bound tau permits absolute error w_i tau in old coordinates and u tau in the new coordinate. Increasing u is not a free improvement in an unweighted accuracy requirement.

## 2. Birth with no outgoing influence

Set v=0 at birth. Choose any u>0 satisfying (2), for example

    u = max(1, b^T w/(kappa-r)).

As part of the construction, retain the old coordinate functions exactly as F(x), independent of the new state. This is an additional functional requirement, not a consequence of the gain inequalities alone. Define the augmented map by

    F_plus_0(x,z) = (F(x), G(x,z)).

For any actual update schedule and old-coordinate input history, the projected old trajectory is exactly the original trajectory, provided the old update schedule, old inputs and old map are unchanged. This follows by induction on each old-coordinate update; no value of z occurs in its actual expression. Equality is stronger than a small error bound.

The functional requirement is necessary: on [-1,1], old output F(x)=x/4 and replacement output x/4+1/4 have the same gain 1/4 and zero coupling from z, and both preserve the domain. Their trajectories from x=0 nevertheless differ. Equal gain bounds with v=0 do not establish preservation of the old function.

For every fixed x, the map z -> G(x,z) is an r-contraction. At the old fixed point x*, it has a unique z*. The augmented fixed point is therefore (x*,z*). The newborn coordinate may be initialized anywhere in Z when its required history is supplied, and the augmented circuit obeys the common contraction proof from that new epoch.

Preserving the old projected trajectory does not assert preserved latency or cost. Executing an additional Cell consumes work and may affect a shared scheduler. The equivalence above explicitly requires the same old update schedule and actual inputs.

This construction applies to an actual invariant map. On interval coordinates, a nonexpansive clipping projection can preserve the domain, but the projection must be part of the deployed composition and must leave F(x) unchanged when v=0. Merely checking (1)-(2) does not prove invariance.

## 3. Activating outgoing influence

Having fixed w_plus for the epoch, choose a proposed outgoing gain vector v satisfying (1). A homotopy of maps with outgoing gains alpha v, 0<=alpha<=1, satisfies the same common contraction bound, provided its old and new remaining gain bounds stay within A, b and r.

If the outgoing contribution is alpha v_i h(z), with ||h(z)||<=Z_max and old-coordinate projection nonexpansive, then changing alpha while holding all other terms fixed has the sufficient complete-map drift bound

    delta_alpha <= |alpha_new-alpha_old|
                   max_i (v_i Z_max / w_i).                            (3)

The state weights do not turn v_i into a dimensionless raw integer word. Z_max and the output units must refer to the actual normalized deployed interface.

Equation (3) can be combined with the asynchronous tracking budget. If its right-hand coefficient is positive, require

    |alpha_new-alpha_old| <= delta_allowed /
                            max_i (v_i Z_max / w_i).

The tracking theorem's state age D, parameter age P, fairness H, common norm, numerical error and invariant-domain conditions remain separate requirements. Version ages refer to the complete alpha/model/graph map used by an actual coordinate update.

A proposal that also changes the old routing normalization, the new Cell's internal map, its inputs, or its feature extractor needs a bound for those changes as well. Equation (3) is not valid for those changes without their additional drift terms.

## 4. Retirement and the boundary between mathematical and runtime claims

If the incoming and internal maps stay within the same gain bounds, decreasing alpha to zero preserves the common contraction inequality and can obey the same drift budget.

Once every map version still admissible for old-coordinate application has zero outgoing influence, old-coordinate transitions are independent of z. The reduced system obtained by projecting out z then has the same old trajectory, given the same old state/history, schedule and inputs. This is the exact mathematical point at which the coordinate can be removed from the state-space description.

The production runtime must additionally establish that no outstanding task, source lease, delayed routing plan or accepted old version can still consume the retired coordinate. A finite parameter-age assumption only has force if enforced at the actual application point. Elapsed wall time, a new graph digest or stopping a scheduler is insufficient evidence that an old asynchronous result cannot still publish.

After a genuine dimension change, restart the finite block theorem with the actual projected/augmented history and one fixed weight vector for that epoch. Changing the norm between epochs requires an explicit norm-conversion bound. If two positive weight vectors w and w' describe the same coordinates, then

    ||e||_{w'} <= max_i(w_i/w'_i) ||e||_w.

Deleting a Cell's state is not the same as deleting its past influence from another model's learned weights or observations. This proof makes no such erasure claim.

## 5. Exact finite example and a denied proposal

Take two old scalar coordinates,

    A = [[1/4, 1/8], [1/8, 1/4]],
    w = (1,1), kappa = 3/4.

Each old row has gain 3/8 and slack 3/8. For the new coordinate take

    b = (1/4,1/8), r=1/4, u=1.

Then b^T w=3/8 and (kappa-r)u=1/2, so birth with v=0 is admissible.

The outgoing proposal v=(1/4,1/8) gives weighted augmented row sums

    (5/8, 1/2, 5/8),

all <=3/4. Every alpha in [0,1] keeps the same inequality. On [-1,1]^3 the corresponding nonnegative linear map also preserves the cube because every ordinary row sum is <=1.

For the alternative v=(3/5,0), L=3/4 but U=(3/8)/(3/5)=5/8. No positive new weight u with the frozen old weights and target kappa can satisfy both inequalities. This is a denial by this specified common-norm rule. It does not claim that every denied matrix is unstable or that no other global proof is possible.

The zero-incoming corner case is also material: b=0 with an old zero-slack row and v_i>0 produces L=U=0, which is inadmissible because u must be positive.

## 6. What this closes and what it leaves to measurement

The construction replaces an unsupported assumption about spontaneous safe topology growth with explicit conditions for a projection-preserving birth, bounded activation, and projection-preserving retirement. It can be implemented as ordinary bounded arithmetic over a versioned gain contract.

It leaves independent obligations: whether the new Cell learns a useful complementary feature; whether outgoing activation improves an independently observed task outcome; whether communication, routing and lifecycle costs are justified; whether the actual owner/source/version protocol enforces the map being checked; and whether a distributed scheduler satisfies its finite ages and fairness.

A population of Cells satisfying this contraction rule is a stable family of composable operators. Becoming a new foundation model still requires trained representation capacity and verified generalization across relevant tasks, modalities and contexts.
