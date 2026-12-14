# Fixed-network ACTIVE × RESET intervention on TRAIN64

## Question and exact experimental objects

The true fit53 training-final checkpoint has SHA-256
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
All 4,324 neural F64 words, its confusion matrix, normalized coordinates,
public feature construction, and action decoder stay fixed. The independent
environment packet remains
`776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.
Only the policy's own physical CTMC parameters and their compiled G/T assets
change. The environment never consumes a policy checkpoint's G/T or scores.

This asks whether correcting physical state estimation improves the frozen
network's decisions. A smaller physical table error alone does not answer
that question. A network can compensate for a misspecified representation;
restoring the physical law can therefore help, hurt, or interact with another
correction. No positive outcome is assumed.

The endpoint target remains `sign(X_deadline6)>0`. Utility is expected signed
terminal reward minus represented future action fees. It is not first-hit
reward, clipped cumulative-cost NDU, a population law, or priced market profit.

## Eight raw physical coordinates and the 4+4 intervention

Raw order is `(b, sigma, gain, drift_bias, reset_plus, reset_minus, recovery, sd)`.
For raw vector z, the pinned finite-volume compiler uses

    b = .8 + .4 sigmoid(z0)
    sigma = .35 + .45 sigmoid(z1)
    gain = .9 tanh(z2); drift_bias = .2 tanh(z3)
    r+ = .6 b tanh(z4); r- = .6 b tanh(z5)
    gamma = .25 + 1.75 sigmoid(z6)
    sd = b (.06 + .06 sigmoid(z7)).

For each scheduled drive d, active rows 0..30 have up/down rates
`sigma^2/(2 dx^2) ± (drift_bias+gain*d)/(2 dx)`, `dx=2b/32`.
The two refractory rows have escape rate gamma and a truncated Gaussian reset
distribution over the 31 normalized active coordinates. Its normalized means
are `.6 tanh(z4/5)` and normalized sd is `.06+.06 sigmoid(z7)`.

In exact real arithmetic the active block depends only on z0..3 and the reset
block only on z4..7. The boundary cancels in the normalized reset distribution.
Thus concatenating the active raw block from A and the reset raw block from R
is an actual eight-parameter physical intervention, with A,R each learned or
reference. It produces four predeclared models: LL, LR, RL, RR. LR changes four
raw coordinates, RL changes four, RR changes eight, and LL changes none.
Those numbers do **not** count the many derived physical/G/T words, which must
all be reported separately. No low-rank or few-total-parameter claim follows.

The implementation first concatenates the raw blocks, then evaluates the same
F64 physical/G/T compiler for all four arms. It does not substitute generator
rows as the primary intervention. For diagnosis it also forms the corresponding
row splice from the newly generated LL and RR G matrices and reports every
discrepancy. Exact-real cancellation does not imply bit-identical F64 division,
Gaussian CDF, or matrix exponential. This distinction is part of the result.

The original 608e bytes remain the common baseline. Generated LL is a required
compiler no-op control: its raw coordinates are unchanged, while its derived
G/T can differ from the original Torch-exported assets. The four-arm factorial
contrast uses the uniformly generated LL, not silently the original tables.
For comparison to the original trained policy, also report every arm against
the common native 608e baseline. If generated LL changes any actual action,
the claim that differences from 608e isolate raw-parameter replacement is not
qualified; retain the complete planned experiment without tuning it away.

## Fixed environment, changing policy representation

Let E be the independent, fixed normalized environment and S its complete
positive-support State DAG for a supplied TRAIN schedule. Its terminal bands,
transition bands, charges, legal actions, and all State keys are identical
across arms. Histories and charge words remain part of State. There is no
policy-dependent pruning of counterfactual States.

For arm j, its actual native encoder computes

    x_j(s) = [public43(s), mass33_j(s), forecast9_j(s)]
    h_j(s) = tanh(W1 x_j(s) + b1)
    o_j(s) = W2 h_j(s) + b2
    pi_j(s) = legal_argmax([0,o0,o1,o2,1-2 sigmoid(o3),2 sigmoid(o3)-1]).

All W/b words are the same actual 608e words. Each mass/forecast calculation
uses its arm's raw stored transition tables and the same frozen confusion
matrix. The independent reference posterior is never supplied to the network.
The model and reference confusion F64 words have already been read-only
confirmed identical; this observation is bound again during preparation.

Values are calculated under E, not under an arm's belief model:

    V_j(s) = R_E(s, pi_j(s))                              [terminal]
    V_j(s) = sum_e p_E(e|s,pi_j(s)) (V_j(next_e)-fee_e)   [continuation].

The native full-policy difference recurrence and independent candidate-minus-
baseline interval DP remain unchanged. Negative one-step advantage is not an
automatic rejection when later changes compensate. Complete-state negative
and unresolved counts are reported for every arm; a positive cohort mean does
not override a counterexample. The original production/network admission
contract remains unchanged and rejects physical edits as before.

## Native research admission and identities

A distinct read-only qualification profile is necessary: the existing network
profile both freezes non-network JSON and requires identical reconstructed
mass/bank words. The new isolated source adds a Physics candidate variant that
requires a fixed reference environment and a source-pinned five-item checkpoint
menu (original plus four generated arms). It requires every protected field and
neural word to remain unchanged. Only `core.raw`, `core.physical`,
`core.generators`, and `core.tables` may differ, and even these must equal the
precompiled menu hash. It never admits arbitrary caller tables or a caller
graph. This profile grants no production eligibility, effect authority,
artifact publication, or incumbent adoption.

Source identity includes the new profile, candidate menu, policy extension,
original numerical core, reference law, Cargo files and binary receipt. The
prior reader/owner files and their seals are not changed. Existing legacy
admission tests plus explicit network/confusion/table/menu/reference mutation
controls must pass before model evaluation.

Every emitted row includes actual baseline/candidate scores and both native
feature traces. Recomputed feature-to-score words must match the independently
constructed native graph node scores. Graph hashes and full baseline rows must
agree across arms and with the earlier trained-policy feature extraction.
An independently implemented exact/directed DP checks the emitted reference
law and values; no serialized optimizer output or supplied policy verdict is
trusted. These are actual finite F64 execution claims. Numerical F64 G/expm
diagnostics are not promoted to exact continuum CTMC theorems.

## Factorial estimands and limits

For each of the 64 fixed TRAIN roots, define the generated-policy values
V_LL,V_LR,V_RL,V_RR. Report all of:

    reset effect at learned active = V_LR - V_LL
    active effect at learned reset = V_RL - V_LL
    combined effect = V_RR - V_LL
    interaction = V_RR - V_RL - V_LR + V_LL.

The interaction is not assumed to vanish: both the nonlinear representation
and argmax/continuation policy can make it large. Use exact rational interval
arithmetic for arithmetic aggregation and retain every per-world band. Report
all 64 values, means, sign counts, action changes, complete-state negatives and
unresolved states. TRAIN64 is a fixed exposed training cohort; there is no new
confidence interval for unseen-domain generalization. Fresh64 is excluded.
No fitting, gradient step, random draw, new encoder training, data selection,
or post-result physical parameter search is part of this experiment.
