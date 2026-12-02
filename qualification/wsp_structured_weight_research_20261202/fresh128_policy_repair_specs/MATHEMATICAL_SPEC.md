# Multisite policy repair specifications after a fixed fresh failure

## What is and is not evaluated

The inputs are the six previously observed negative roots from the original
fresh128 run, the unchanged KEEP and 0cc policies, their stored exact V/G/F
vectors, and the completed attribution proof. This is explicitly post-hoc
diagnosis. No neural weights are constructed, fit, selected, executed or
deployed. No new seed or world is produced. The hypothetical objects below are
finite lookup policies on already known graphs. Their root values are derived
algebraically from existing reference values and new forward occupancy, not
obtained by a backward value-DP solve or by a neural-model evaluation.

## Multisite PDI and the occupancy correction

For an existing candidate policy C and a finite set S, let pi_S choose the
original KEEP action on S and the C action elsewhere. Define

    b_C(s) = T_KEEP(s) V_C(s) - V_C(s).

The finite-DAG performance-difference identity gives

    V_piS(r) - V_C(r) = sum_{s in S} d_piS(s) b_C(s).

The occupancy on the right is that of the final lookup policy, not generally
d_C. A single-state change cannot alter its own incoming occupancy in a DAG,
so the one-state formula simplifies to d_C(s)b_C(s). Upstream changes can
alter the occupancy of a different downstream state; the simplification
cannot be applied independently to several changes and then added.

Writing transition matrices with rows as outgoing weights, both occupancy
row vectors satisfy d = e_r + dP. With D = d_piS - d_C,

    D = d_C (P_piS - P_C) + D P_piS.

The program builds the injection d_C(P_piS-P_C) directly from the changed
outgoing rows, and checks the equation at every state using exact Fraction
arithmetic. This also equals

    D = d_C (P_piS - P_C) (I-P_piS)^(-1),

where the inverse is a finite polynomial because the graph is acyclic. No
matrix inverse or stochastic-row normalization is required in the checker.
Gross and fee root differences use the same d_piS with their own local
residuals, and their difference must equal the value-root difference.

## IID056: fixed two-state interaction

The fixed states are u=642 and t=657, both originally READ in KEEP and WAIT in
C. The original graph order places u before t. The saved result already shows
that u has candidate-root occupancy one, t has candidate-root occupancy zero,
and a single reversion at u worsens the root despite u's negative advantage
relative to KEEP.

Four objects are examined: C, C with only u reverted, C with only t reverted,
and C with both reverted. The all-KEEP policy is an additional reference
control. No other state pair or action is searched. For the pair,

    gain_pair = d_pair(u)b_C(u) + d_pair(t)b_C(t).

The checker records the exact new visit weight at t, the negative first term,
and the positive second term. It checks that the pair agrees with KEEP at
every state in KEEP's positive reachable closure, has the same full root
occupancy vector as KEEP, and restores its root V/G/F exactly. This is a root
closure result; it does not imply an all-state KEEP floor for the two-state
lookup policy.

## Parent-monotone order

For any current policy p, if a proposed policy q satisfies

    T_q(s) V_p(s) - V_p(s) >= 0  for every state s,

then V_q >= V_p at every state. Subtracting the local equations gives
V_q-V_p = (I-P_q)^(-1) A_p; all entries of the finite-series inverse are
nonnegative. A strictly positive residual at a q-root-reachable state makes
the root improvement strict. This proves a condition for each immediate
parent, not a claim that arbitrary combinations of edits inherit it.

For IID056, first revert the downstream state t. The only nonzero local
residual is b_C(t)>0, so every state is nondecreasing. The root is unchanged
because d_C(t)=0. Call this intermediate lookup policy C_t.

Its change from any start s is k_C(s,t)b_C(t), where k_C is the C-policy visit
weight from s to t. This follows from the same one-state PDI, not a new value
DP. Thus the second-stage local residual for reverting u is

    b_after_t(u) = b_C(u)
        + [k_(KEEP at u then C)(u,t) - k_C(u,t)] b_C(t).

Both bracket terms are obtained by two exact forward propagations starting
at u. The checker verifies that this residual is strictly positive, and that
the derived root difference from C_t to the pair equals its incoming visit
weight at u times this residual. Therefore downstream-first, then upstream,
is parent-monotone at all states. The reverse order has a negative first
step. These are statements about lookup actions; changing shared neural
weights could alter many more actions and requires separate certification.

## Common-floor specifications for all six negative roots

On any finite positive-weight DAG, a vector L and legal policy pi satisfying

    T_pi L >= L

imply V_pi >= L. This follows by reverse induction, or by the nonnegative
finite-series inverse. The code checks the local inequalities directly in
the supplied floor; it does not produce a new all-state value vector.

Two specifications are frozen:

1. KEEP floor: L=V_KEEP. Revert every currently selected action whose
   T_C V_KEEP-V_KEEP is negative to KEEP, and preserve all other C actions.
   Each selected action is then safe relative to L. This guarantees every
   state is at least KEEP, but need not preserve all gains of C.

2. Maximum-parent floor: L(s)=max(V_KEEP(s),V_C(s)). At each state, select the
   action from whichever original parent attains this maximum, breaking ties
   toward C. Its own parent Bellman equation equals L(s), and all successor
   floors are at least that parent's successor values. Nonnegative edge
   weights therefore imply T_pi(s)L>=L(s). Every legal safe set is nonempty,
   and any policy selecting only from these safe sets attains V_pi>=L.
   Every one of the six roots then strictly improves over its negative C
   result and is at least KEEP, by construction of the floor.

The two specifications are evaluated only as post-hoc policy algebra. A safe
lookup witness does not prove simultaneous attainability by a protected
shared Q147 head inside the original R0 ball. Even when each witness action
was individually selected by one of the two actual parent networks, their
statewise combination may be impossible for the same shared parameter set.
No optimization or feasibility search for such weights is performed here.

## Fixed comparison and no favorable-case selection

For all six roots, the checker also derives the root consequence of reverting
only locally unsafe actions that were reachable under the original C root.
This is the tempting local-contribution deletion rule. All cases are retained,
including IID056 where it fails, and all actual positive offsets remain in
the prior raw outcome record. Identical policy action arrays may share one
occupancy calculation; both specification names and the reuse flag remain in
the output. There is no result-driven variant, target or margin change.

All values above concern the original non-renormalized dyadic graph law and
the policies captured by native source49 arithmetic. They are not individual
weight interventions, full NDU optimization, physical First-Passage claims,
new held-out model-quality measurements or a permission to fit on fresh data.
