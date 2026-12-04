# Fixed-Belief continuation compilation on the actual normalized fit53 DAG

This is a new, separately sealed experiment using the already disclosed
792-state normalized-law domain. It is not the historical raw-law appended
Q147 program, and no result from that program is reclassified.

## The representable policy class

Keep the actual accepted B49 candidate, the original 85-to-48 encoder, all
physical fields and stored transition/confusion matrices fixed. The only
new editable words are the three continuation output rows and their biases:
3 times 49 = 147 coefficients. Call, Put and Stop scores are unchanged.
At any state, the terminal action with highest fixed score, breaking ties by
the native lowest action index, dominates every other terminal action for
every possible continuation edit. Thus no Q-only edit can select a different
terminal action. The effective action set consists of that single terminal
winner and every legal continuation action.

Backward induction on the finite complete-state DAG gives an upper envelope
for the best policy in this effective action set, even allowing an unrelated
Q value at every state. It is an upper bound on the shared 147-coefficient
network class. It need not equal the unrestricted six-action optimum. This
separates a fixed-Belief limitation from shared-feature realizability.

Use the exact dyadic interpretations of retained native branch-probability
intervals, fee words and endpoint intervals. Rational interval addition and
multiplication introduce no additional arithmetic error. For the optimum,
the interval is [max_a lower(Q_a), max_a upper(Q_a)]. Fix one action by maximum
lower bound with lowest-index ties. Independently evaluate that selected
policy recursively; the optimal upper bound minus its lower bound bounds
selection ambiguity. Do not equate a maximum interval with an attained
policy, nor use a caller-supplied graph for final native quality verification.

For each state, hidden h includes the constant bias coordinate. Continuation
scores are h^T w_a in the exact real abstraction of represented words. The
new fixed target actions define affine inequalities. A continuation target
must exceed all other legal continuation scores and the fixed best terminal
score by delta. A terminal target requires every continuation score below
that terminal score by delta. The fixed terminal-to-terminal ordering is
already determined by native score words and is never changed by this LP.

With d the 147-word difference from the original continuation heads, impose
||d||_infinity <= 16 and ||d||_1 <= 128. One HiGHS solve minimizes ||d||_1,
using an internal 2*delta margin, delta=2^-20, time limit 60 seconds and
fixed 1e-9 feasibility tolerances. No alternative target, regularizer,
initialization, budget or margin may be selected after observing the solve.
RHS conversion rounds downward. Serialize the full candidate and reload
every word before checking all original-delta inequalities and both budgets
with exact fractions. Check the protected encoder, B49 words and non-network
fields bytewise or by the declared canonical JSON value comparison.

Exact affine feasibility is not a universal proof of native floating dot
products. If accepted, run the unchanged qualified native reader on the full
checkpoint and both public schedules; demand all 792 target actions and
evaluate complete native policy Delta against the original checkpoint. Also
compare against the retained B49 policy on every state. The full CI-bound
artifact owner performs its existing all-state guard and mandatory restore.
No guard is weakened, and a rejection remains a rejection even if root value
improves. Costs are declared zero research units for comparability, not free
real computation, financial profit or production authority.

## Infeasibility witness, if needed

An infeasible internal-margin proposal is not itself proof that the original
margin class is infeasible. In that case allow one separate Farkas-witness
proposal for the original-delta constraints, never a second candidate solve.
Write z=(d,t), with d in [-16,16], t in [0,16], ±d<=t and sum(t)<=128. This
has exactly the same feasible d values as the declared norm budgets.
Let A z<=b include action, absolute-value and norm constraints and the box
rows. Search for y>=0, sum(y)=1, A^T y=0 minimizing b^T y. The floating
witness is not trusted to satisfy the equality exactly.

For s=A^T y, the corrected exact contradiction score is

    R = -b^T y - 16 sum_{d coordinates}|s_j|
                    + 16 sum_{t coordinates} min(0,s_j).

Every feasible z would have y^T(Az-b)<=0, while its minimum over the box is
R. Therefore exact y>=0 and R>0 prove infeasibility, without numerical
stationarity tolerances. R<=0 is inconclusive. It is only a certificate for
these fixed action targets and budgets, not proof that no useful Q edit exists.

## Controls and reporting

Before actual input reads, execute exact controls for interval products and
Bellman recursion, fixed terminal dominance, native tie order, downward RHS
rounding, and feasible/infeasible residual-corrected Farkas witnesses. Freeze
all source and input hashes before this experiment constructs targets or
optimizes weights. Preserve every result, proposal and failed exact check.
Report target feasibility, independent policy-value bounds, source/word
identity, native policy quality and actual transaction recovery separately.

There is no encoder training, hyperparameter search, unseen test claim,
continuous-state guarantee or complete Q32 NDU certificate in this experiment.
