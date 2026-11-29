# Renewal bank-coordinate mechanism: a frozen diagnostic plan

Status: **PROTOCOL_ONLY_NO_NEW_EXPERIMENT_RUN**.
This adds no runner, model, candidate weights or completed numerical result.
The rank-one geometry R2 and conservative Q147 protocols remain unchanged
and execute first when the authenticated private inputs become available.

Protocol SHA256: `a3ce521715d9bfc5206b1c899fc5c0ab6c4ce143768869998a54a59eaf6093ea`.

## What the original task pays

All original sources below are pinned at
`def96748960a30eaf917bd43a368cfddddfd547f` in
TrillionniumFoundation/hepta-private-ci.

1. [semantic/joint_task.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py):
   `successor` terminates STOP/SUBMIT without a new charge;
   `evaluate_terminal` pays zero for STOP and +1/-1 for a correct/incorrect
   deadline-six label, minus accumulated charges. `Oracle.q` subtracts only
   future continuation-edge charges.
2. [semantic/joint_deploy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py):
   `NumpyPolicy.predict` emits STOP=0 and terminal scores
   `1-2*sigmoid(z), 2*sigmoid(z)-1`.
3. [vendor/value_graph.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py):
   `build` uses the same terminal utility with the reference posterior;
   `strict_scores` reproduces the learned decoder.

Thus no submission fee is missing from this decoder. Previously paid
charges are a common sunk cost at the current state. For the exact
risk-neutral posterior p, the better immediate submission is |2p-1| >= 0.
STOP is Bayes-optimal only at a tie. The inability of fixed nonzero Belief
and editable Q to select STOP describes that edit family's action geometry;
it does not by itself show a defect in the original task objective.

## Where the posterior is already represented

The precise three-source chain is:

- `semantic/joint_deploy.py::NumpyPolicy.represent`: initialize the stored
  prior, propagate the stored transition tables, apply the observation
  history through the fitted confusion matrix, then forecast without new
  observations to horizons min(t+1,6), min(t+2,6), and 6.
- [semantic/planning.py::OwnTableLaw](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/planning.py):
  uses that same initial prior, those same tables, sign mask and emission
  law. It does not rebuild a different nominal dynamics model.
- `semantic/joint_task.py::Oracle.future_mass/posterior`: propagate the
  history-conditioned mass to deadline six, then sum coordinates > 0.

The forecast bank orders its coordinates as three horizons crossed with
thresholds (-.5,0,.5). Hence its coordinate 7 is the third horizon's
zero-threshold probability. `value_graph.semantic_inputs` constructs
[public43, mass33, bank9], so this is input coordinate 83 (the penultimate
coordinate in the actual 85-dimensional profile).

By induction on history updates and subsequent unobserved transitions,
the two expressions denote the same conditional probability under the
stored checkpoint law. This is a mathematical equality of those formulas.
It is **not** a completed floating-point identity check on five checkpoints:
a dot product with a sign mask and a gather-then-sum can round differently.
The plan checks their maximum error and replays the hidden layer against
the authenticated saved H before evaluating any intervention.

The forecast uses known future public drives but no future observations
or realized deadline label. It is not an oracle label inserted into the
candidate. Candidate scores must use reconstructed X[:,83]; graph posterior
is only an independently pinned comparison and evaluation reference.

## Four fixed arms and what they answer

| Arm | Modified quantity | Purpose |
|---|---|---|
| Original Belief | None | Original actions, occupancy and utility |
| Full bank bypass | Last two score columns at all nodes | Recover the explicitly available probability and observe whole-policy effects |
| Reversed bank | Swap those same two columns | Check terminal sign semantics while keeping continuation decisions identical to the bank arm |
| One-node bank | Last two columns at one old-reached node | Isolate one policy response from all other state changes |

All parameters, Q scores, STOP, legal masks, action ties and utility stay
fixed. This is a decoder/graph intervention, **not a weight edit**.
It supplies no new gradient, fitted head, graph-optimal policy or learned
ability. Five parent laws and their original 32 GEN worlds each remain
historical mechanism data, not fresh confirmation.

For the one-node arm, pick the changed bank action with largest absolute
old-occupancy times old-policy advantage; break ties by larger occupancy,
then original world and state indices. Both beneficial and harmful changes
are eligible. All score artifacts and this selection are sealed before
intervention utility evaluation. The rule is diagnostic, not a deployment
selection procedure.

## Exact local effect in a finite DAG

Let pi be the original deterministic policy. If pi' differs at only one
node s, it has the same occupancy at s: all predecessor actions are unchanged
and no path can revisit s. Therefore, on the finite nonnegative weighted DAG,

    V(pi', initial) - V(pi, initial) = d_pi(s) * A_pi(s, pi'(s)).

Continuation fees are already included in Q_pi and A_pi. This identity
does not assume the stored dyadic branch weights sum exactly to one.
The independent Fraction checker validates the selected actual action
arrays and reports the stored outgoing-weight discrepancies without
normalizing them. Original floating-point payoff and gain signs are
reported separately. The exact identity is about the supplied finite task,
not about unknown market dynamics.

The global bank arm need not equal the sum of individual old-occupancy
effects: earlier policy changes can alter which later nodes are reached.

## A stronger sign-control invariant

Swapping two always-legal terminal scores leaves their maximum unchanged.
At every node, bank and reversed-bank therefore choose the same
continuation action, or both terminate. STOP retains its lowest-index tie
priority. The two policies consequently have identical occupancy and
continuation expenses. This is checked directly rather than inferred from
similar mean rewards.

For the actual stored antisymmetric terminal payoffs,

    U_bank - U_reverse = 2 * expected_terminal_reward_bank.

If the bank is the exact reference posterior, the right-hand side is
2 times the occupied-terminal sum of |2p-1| and is nonnegative. With finite
arithmetic, closeness of probabilities does not automatically preserve
sign near p=.5; those rows and their actual contribution are reported.
If |bank-p| <= epsilon, a wrong-sign terminal can contribute at worst
-4*epsilon times its occupancy to the bank-minus-reverse difference.
This error bound uses actual terminal mass, not an assumed normalization.

## Why correct Belief still need not improve end-to-end utility

Consider a state whose true better submission value is .8. Suppose the
old Belief assigns .99 to that same direction, and an inaccurate learned Q
assigns .9 to a continuation whose actual old-policy value is -.9.
The original policy submits for .8; replacing only the terminal values
with the correct .8 makes it choose the harmful .9-scored continuation.

This counterexample proves that a correct terminal decoder alone does not
supply a whole-policy improvement theorem. The complete GEN DP and original
mean/tail gate remain necessary. It also explains why a successful
sign-control identity cannot be promoted into an end-to-end gain claim.

If the original current Belief differs from bank and the input replay
passes, the discrepancy is between an informative input and the current
input-to-Belief mapping. That does **not** yet separate loss in the 85-to-48
hidden representation from an inaccurate B49 readout. Absence of exact
hidden aliases also does not establish that logit(bank) lies in its affine
span. No new feasibility or fitting experiment is implied by this plan.

## Cost and execution boundary

The original public protocol describes 72,374 GEN rows across the five
parents. A complete successful diagnostic will reconstruct those rows,
perform 160 hidden forward calls and 160 original readout calls, and charge
the transition/emission and checked-matrix work used to reconstruct X.
It will run 160 baseline, 160 bank and 160 reversed-bank full policy DPs,
plus at most five one-node changed-world DPs. Unchanged worlds in the
one-node arm can reuse byte-identified original results, with reuse recorded.

There is a cooperative 120-CPU-second cap per parent, beginning before
input authentication; shared source preflight is charged separately.
Partial work survives an owned failure, and existing output directories
are never modified on rejected entry. No executable driver, fresh world,
new training, real-model numerical check or production adoption has been
performed for this plan. Raw inputs and any future score/action arrays
must remain outside public Git and CI.
