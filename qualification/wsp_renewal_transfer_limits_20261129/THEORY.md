# Why a finite GEN certificate did not transfer

Status: post-confirmation mathematical diagnosis and limits. This document creates
no candidate, changes no gate, generates no new world and reruns no model.
The completed five-arm confirmation remains unchanged.

## 1. What the independent confirmation established

The frozen confirmation evaluated 160 new schedules after sealing all five
procedures and drawing one entropy value. Both routed Q procedures lost
0.06304223802716452 on one IID world under fit 11. The active-set procedure
also lost 0.12486109037482326 on an OOD world under fit 23. Its pooled mean
changes were negative in both domains. The fixed B edits had zero sampled
utility changes. None of the four predeclared direct-versus-routed-BP approximate
percentile bootstrap lower bounds was positive. The nominal multiplicity
adjustment is not an exact finite-sample familywise guarantee.

These facts are in the [unaltered original result][result], SHA256
b59aacd317d75d33da0fa35a38a40412671d881a848b5805b81f6079efb38b92.
The [complete procedure and raw-head comparison][fresh] preserve the failed
raw BP candidates, whose positive pooled means coexist with larger tail
losses. The raw heads do not replace the predeclared routed procedures.

The result refutes the inference that a GEN safety certificate automatically
protects unseen schedules. It neither invalidates the old graph certificates
nor proves that all direct weight editors are inferior to all training.
The inference is conditional on five fixed checkpoints and sampled schedules,
not a new population of independently trained models or external market data.

## 2. What the existing certificate actually says

For one fixed finite graph G and its original policy pi, define

    A_G^pi(s,a) = Q_G^pi(s,a) - V_G^pi(s).

For any candidate policy pi_prime, the exact weighted-DAG identity is

    V_G^pi_prime(initial) - V_G^pi(initial)
      = sum_s d_G^pi_prime(s) A_G^pi(s,pi_prime(s)).

All edge weights are nonnegative. Thus nonnegative advantages at every state
that the new policy reaches suffice for nondecrease from this initial state.
Nonnegative advantages at every graph state are a stronger sufficient
condition. A protected positive-weight path to a forced positive-advantage
action additionally gives a strict lower bound.

The [frozen exact checker][checker] interprets stored F64 probabilities,
terminal payoffs and incremental fees as exact dyadic rationals. It does not
renormalize outgoing edge sums. This algebra applies to a finite nonnegative
weighted DAG, even when its exact outgoing sums differ slightly from one.
It is not a theorem about an unknown external probability law.

The Q compiler imposed affine score inequalities at the old GEN hidden rows
and used old graph advantages to choose protected and improving actions.
Its active-set revision solved the same recorded halfspaces more accurately.
There was no quantified statement over all future hidden states, masks,
costs, transition laws or posterior payoffs. A successful solver cannot add
these missing quantifiers.

## 3. First transfer requirement: preserve or bound the actual action change

Fix a stored hidden row h and a frozen B49 row. Write a continuation score as
q_a dot h, with a in {1,2,3}. STOP and the two SUBMIT scores are unchanged.
Represent their parameter increments as delta_q_a = 0 for terminal actions.

For exact real dot products, the change in any pairwise gap is exactly

    (score'_i - score'_a) - (score_i - score_a)
      = h dot (delta_q_i - delta_q_a).

Let rho be the Frobenius norm of the represented three-row Q edit. Then

    Q versus fixed terminal: absolute gap change <= ||h|| rho
    Q versus Q:              absolute gap change <= sqrt(2) ||h|| rho
    fixed versus fixed:      gap change = 0.

The sqrt(2) factor follows from
||delta_q_i-delta_q_a||^2 <= 2(||delta_q_i||^2+||delta_q_a||^2).
A componentwise bound using the actual two row increments can be tighter.
If every original winner-to-rival gap strictly exceeds its applicable bound,
the winner cannot change. A non-strict version must explicitly preserve
the original lowest-index tie rule.

For the stated tanh hidden profile with 48 coordinates and one bias,
|h_j| <= 1 implies ||h|| <= 7. This is a conditional uniform bound for
that feature profile, not a bound for arbitrary caller-supplied hidden arrays.
A small parameter radius alone says nothing about whether the original
winner gaps are larger than the permitted score change.

This guard proves absence of an action change. It therefore cannot by itself
prove a beneficial change. At an intended repair state, the useful task is
to certify the new action's advantage and the resulting reachability.
At protected states, a verified margin is one way to avoid unintended flips.

### Ordered floating-point execution

The implementation compares ordered F64 scores, not abstract real dots.
Let epsilon_a(q_a,h) bound the error of the actual ordered dot for a mutable
continuation row. For the same stored h, a safe extra budget for comparing
old and new observed pairwise gaps is the sum of the old and new epsilon
bounds for each mutable member of the pair. A fixed terminal score has
zero change error because the exact same B/H arithmetic is reused.

This formulation does not assert that an empirically observed error maximum
is a uniform bound. A valid certificate must derive the error enclosure from
the actual operation order, finite ranges, rounding mode, underflow treatment
and overflow exclusions. Without that enclosure, a numerical gap check is
a diagnostic. The present confirmation recorded RN and gradual underflow,
but did not implement outward-rounded universal margin certificates.

## 4. Second transfer requirement: the selected action must remain advantageous

Even if a weight edit produces the same kind of action switch, its value can
change when terminal payoffs, observation laws or continuing fees change.
A score margin is not an advantage margin.

A precise conditional law-transfer bound can be derived on two graphs with
the same nodes, legal action sets and indexed edges. Fix the same policy
action map pi on both graphs. This premise must be verified; the original
parent's action map itself may change when new features change.

Let unprimed values V be the exact old-graph values of pi. For an edge
e = (s,a,next), write weight p_e and incremental fee c_e. Primed quantities
come from the second graph. Define nonnegative error bounds backwards.
For a terminal action,

    E_Q(s,a) = |r'_a(s) - r_a(s)|.

For a continuation action,

    E_Q(s,a) =
        sum_e p'_e E_V(next_e)
      + sum_e |p'_e-p_e| |V(next_e)-c_e|
      + sum_e p'_e |c'_e-c_e|.

Set E_V(s) = E_Q(s,pi(s)). Induction over the finite DAG proves

    |V'(s)-V(s)| <= E_V(s)
    |Q'(s,a)-Q(s,a)| <= E_Q(s,a).

Indeed, each edge difference is the sum of
(p'-p)(V-c), p'(V'-V), and -p'(c'-c); the triangle inequality yields
the displayed expression. No probability normalization is required.

Consequently,

    A'(s,a) >= A(s,a) - E_Q(s,a) - E_V(s).

A verified old advantage exceeding this error budget remains nonnegative.
Combined with protected action comparisons and the complete new reachable
graph, this could support a genuine transfer certificate. These are
sufficient conditions; failure of the bound does not prove a repair
impossible.

The current old-versus-new tasks do not come with a verified same-state
correspondence, invariant parent policy or uniformly bounded law-uncertainty
set satisfying these premises. This derivation is therefore a specification
for a future verifier, not a retroactive certificate for the two failures.

## 5. The two fixed counterexamples now have an exact causal decomposition

The [completed, source-bound diagnosis][harm] authenticated the existing
graph, hidden cache, head, action and occupancy artifacts for exactly the two
adverse worlds already identified by the unchanged confirmation. It did not
select a replacement head or generate another world. The table reports the
active-set head and its original parent; displayed decimals are rounded
summaries of the complete linked records.

| Quantity | Fit 11, IID world index 2 | Fit 23, OOD world index 3 |
| --- | ---: | ---: |
| Original to edited action | READ to WAIT | WAIT to READ |
| State / tick | 609 / 4 | 421 / 2 |
| Original winner score margin | 0.000369501499 | 0.000612007228 |
| Edited winner score margin | 0.000151668961 | 0.000136741424 |
| Old and new occupancy at the changed state | 0.452321697789 | 1 |
| Exact old-policy advantage of the edited action | -0.139374782009 | -0.124861090375 |
| Terminal-reward change | -0.076611888961 | -0.050332963245 |
| Incremental-fee change | -0.013569650934 | +0.074528127130 |
| Net utility change, exact stored-law result as float | -0.06304223802716453 | -0.12486109037482342 |

Each graph contains exactly one changed state with positive original
occupancy and exactly one reached negative-advantage state. For both cases,
the exact identity

    total value change = d_new(changed_state) * A_old(changed_state, edited_action)

holds, with zero rational residual. In the IID case, waiting reduces fees
but sacrifices more terminal reward. In the OOD case, reading both reduces
terminal reward and increases fees. Thus the small Q-ranking crossing at
an already reached state accounts for the complete loss in each example.

The edited policies newly reach 2 and 24 states, respectively. Their total
negative-advantage contribution is exactly zero in both cases. The number
of newly reached states is therefore not the cause of these observed
losses. The Belief row is byte-identical and REPAIR is illegal at both
reported states, so neither a changed Belief parameter nor an unmasked
REPAIR score explains these action switches.

For the IID case, the independently sealed V2 head also replays the same
READ-to-WAIT switch, with edited winner margin 0.00015055765594892967.
This is a check of the previously sealed heads, not another selection.
The two statewise diagnoses do not establish that a particular hidden
coordinate is defective, that Belief is globally correct, or that this is
the mechanism of every possible transfer failure.

### Additional diagnosis cost and failure accounting

The original confirmation saved complete actions and occupancies, not full
score matrices. The diagnosis therefore made exactly five additional
cached-H single-row head calls: parent/active/V2 for the IID case, and
parent/active for the OOD case. It performed four reverse policy passes
with reward and fee channels, four occupancy passes, and two complete
advantage decompositions. The reported 12 value channels are three
outputs per reverse pass; they are not 12 separate DPs.

There were zero hidden forwards, gradients, new candidates, new worlds
or entropy draws. External child CPU was 0.243534 seconds and wall time
0.47661625199907576 seconds. The scientific child exited 0 and persisted
its result before an outer final-console TypeError caused wrapper exit 1.
Both receipts remain in the [provenance record][harm-provenance], and no
diagnosis was repeated. Its original result SHA256 is
4eb3639371de1c67bf98059bbf7c085d3f587fdd44e8dc915b888a1649e16267.

These are exact statements about the recorded finite own-law DAGs.
They neither repair the negative confirmation nor prove external-market
causality. The new cached-row calls are additional to the original
confirmation's cost and do not alter its outcomes or budget.

## 6. How the fixed-B envelope helps without overstating optimality

For each state, retain only the actual learned terminal-score winner t_B,
plus all legal continuations. Exact reverse Bellman recursion computes U_B.
Every frozen-B Q head on this graph belongs to this relaxed action family,
including the radius-limited shared head. Allowing every terminal action
gives U_all. Thus, for any actually feasible candidate,

    V_candidate <= U_B <= U_all.

The [implemented pure envelope][envelope] separates the exact gaps

    U_all - V_candidate = (U_all-U_B) + (U_B-V_candidate).

The first gap is a frozen terminal-ranking restriction. The second still
mixes shared-feature expressivity, the represented parameter ball and solver
or objective limitations. Neither gap is a generalization estimate.
A statewise upper policy may require mutually inconsistent shared-head
inequalities, so U_B is not automatically attainable.

The pure controls also construct an original-radius shared scalar head
that achieves value 0.625 while Q_ORACLE mixing achieves only 0.125.
Replacing continuation scores with task-optimal Q values is not an upper
bound when learned terminal scores retain another calibration.

### A decision-consistent score construction is not a minimum-norm edit

There is a direct score construction for the relaxed optimal policy.
Let m_B(s) be the actual score of the winning legal terminal action t_B(s),
and r_B(s) be that same action's own-law payoff. Let Q_B^*(s,a) be the
continuation return obtained by backing up U_B, including the original
incremental fees. For any fixed positive scalar kappa, define statewise
continuation scores

    desired_score(s,a) = m_B(s) + kappa * (Q_B^*(s,a) - r_B(s)).

Keep all terminal scores unchanged. Among continuations this is a positive
affine transformation of Q_B^*. A continuation beats t_B exactly when
its Q_B^* exceeds r_B. On equality, the original lowest-index rule chooses
the same action as the Bellman recursion. Other terminals cannot defeat
t_B under the fixed score ranking. Thus, in exact real arithmetic, these
statewise scores implement U_B.

This construction explains a missing unit conversion in absolute-Q score
replacement. It does not prove that one shared Q147 matrix can represent
the targets, that rounded F64 evaluation preserves their boundaries, or
that this score assignment uses the smallest permitted parameter change.

The existing scalar control makes the distinction concrete. With H=1,
parent WAIT weight 0.75, terminal score m_B=0.875, terminal payoff r_B=0.125
and optimal continuation return 0.625, kappa=1 prescribes WAIT score 1.375.
Its weight increment 0.625 exceeds the original relative radius 0.375.
Yet WAIT weight 1 already attains U_B=0.625 within that radius. Failure to
fit the first score target therefore would not establish that the optimal
policy is unreachable.

A subsequent compiler should distinguish score-fitting error from policy
feasibility. With B frozen, each desired winner gives linear Q-head
inequalities, including the actual tie priorities. A minimum-norm solve
can test one specified policy cell without forcing arbitrary score levels.
Even infeasibility of that cell would not by itself rule out every optimal
policy when several Bellman actions tie, or every policy with a smaller
positive gain. Exact stored-head action replay and the original radius
and task gates remain necessary. No such new fit or cell solve is performed
by this mathematical addition.

## 7. Consequences for further work

The two observed causal chains are now identified. The remaining blockers
are to measure the fixed-B bound on the original GEN artifacts and determine
how much of that bound is reachable under shared Q147.
The implemented envelope itself creates no head and supplies no promotion.

A verifier that computes the complete current own-law graph and chooses
between the old and proposed policies could reject a newly harmful edit.
That would be a new contextual inference procedure with its own information,
graph-construction and exact-DP costs. It would not demonstrate that the
unchanged edited head generalized, and it would not manufacture a positive
gain if all changed sampled outcomes were harmful or zero.

Any later repair that uses these two fresh cases is development on now-seen
data. Its confirmation would need a separately frozen protocol and genuinely
unseen evaluation. The completed five-arm experiment must remain in the
cumulative evidence and cost ledger.

[result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/935af70b4a3b8ce2fb82cc3ace2d97058d03e266/qualification/wsp_renewal_fresh_actual_results_20261129/RESULT.original.json
[fresh]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/935af70b4a3b8ce2fb82cc3ace2d97058d03e266/qualification/wsp_renewal_fresh_actual_results_20261129/README.md
[checker]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea24e5d88275f33cb9e593c91d267b072e5a0c41/qualification/wsp_renewal_exact_certificate_20261129/exact_dag_certificate.py
[envelope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6d646075a458bcb0b4ad2590ecf6e736980812e/qualification/wsp_renewal_fixed_b_envelope_20261129/envelope.py

[harm]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/958e13509801dc7c699efc6974c9f3d2a0251a3d/qualification/wsp_renewal_fresh_harm_20261129/evidence/RESULT_AGGREGATE.json
[harm-provenance]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/958e13509801dc7c699efc6974c9f3d2a0251a3d/qualification/wsp_renewal_fresh_harm_20261129/evidence/PROVENANCE.json
