# A causal scalar readout with paid labels

Fix a receiver and training panel. Before each label it has a local
forecast a and an all-party forecast b using the same visible task.
Both vectors lie in the three-outcome simplex. The prediction for
x in [0,1] is p(x)=a+x d with d=b−a. Write y for the observed one-hot
advisory label. The difference in Brier loss from local is

    f(x) = c x² − 2 g x,    c=||d||²,    g=<y−a,d>.

All calculations use rational numbers. Only labels actually obtained
by a policy schedule enter the following sums. Label acquisition
occurs after the forecast, in each receiver's own stream. The task
label in this simulator is invariant to the advice delivered, so the
same label identifies the losses of all scalar choices. This property
would require justification for an interactive deployed product.

## Equivalence and failure at the boundary

Let C and G be past sums of c and g on purchased labels. Minimize
(x−h)² + C x² − 2 G x over [0,1], where h is either 0 or 1/2.
The prediction uses clip((h+G)/(1+C)). To update the unconstrained
state u=(h+G)/(1+C) after one observed item, subtract the gradient
of its loss at u, scaled by 1/[2(1+C+c)]. Then

    u + (g−c u)/(1+C+c) = (h+G+g)/(1+C+c).

Thus the unconstrained quadratic gradient update exactly agrees with
the sufficient statistic method, including all clipped predictions.
The code checks both recursions independently. This gradient is
evaluated using a possible extrapolation outside the simplex, while
the actual public forecast is clipped. It need not match backpropagating
through the clip operation.

If the new state itself is projected, the equivalence can fail.
Let a=(1/2,1/2,0), b=(1,0,0), h=0. After label two, the unconstrained
state is −1/3 and the projected state is 0. After label one the former
returns to 0, while the latter is 1/4. We include both projected
curvature updates and a projected gradient rule at fixed step 1/4.
No measurement here times a full neural-network backward pass.

## Exact observed regret

Index only the observed events. Let F_t(x)=(x−h)²+sum_{s<=t} f_s(x),
let x_t minimize F_{t−1}, and write A_t=1+sum_{s<=t} c_s.
Define the nonnegative stability term

    D_t = F_t(x_t) − F_t(x_{t+1}).

Expanding around x_t, the directional linear term from F_{t−1} is
nonnegative for any feasible displacement by first-order optimality.
The remaining quadratic has curvature coefficient A_t. Minimizing
over all real displacements bounds D_t by f'_t(x_t)²/(4 A_t).
Since p(x_t) and y are probability vectors, ||p(x_t)−y||²<=2.
Cauchy-Schwarz gives f'_t(x_t)²<=8 c_t. Telescoping, with F_0(h)=0,

    sum_t f_t(x_t) = F_T(x_{T+1}) + sum_t D_t.

Against any fixed feasible z, observed regret is therefore at most

    (z−h)² + 2 sum_t c_t/A_t <= (z−h)² + 2 log(1+C).

The last inequality follows by integrating 1/x over each increment of
A_t. We check the sharper rational bound and the equality directly.
The observed hindsight optimum z_o for the unregularized objective
is clip(G/C) for C>0. For C=0 choose zero, since every d and g
vanishes. The full-sequence comparator z_f is computed only at audit.
The exact full regret equals

    observed regret against z_o
    + sum_observed [f_t(z_o) − f_t(z_f)]
    + sum_unobserved [f_t(x_t) − f_t(z_f)].

The middle term is nonpositive. The last term can be positive and is
not controlled by an observed-only guarantee. Report all three terms
for both centers. All receiver and panel comparisons sum these identities,
allowing separate best static coefficients. A learner with changing
weights can beat a fixed coefficient, so regret can be negative.

## What is paid

There is one read-only public fixture. Distinct decisions within a
stream use a hashed order of reservation keys, or its reversal, with
separate states per receiver and training panel. A new replay shares
only precomputed fixed forecasts. A schedule acquires after every
decision, every fourth beginning at the first, or never. A purchased
label reads dates in ascending order, stopping if already departed,
otherwise reading all distinct legs. The full evaluation sweep is
separate. No current status can enter a prediction before commitment.
The deterministic forecast hash also binds the labels actually read.
Forecast order is an experiment parameter. It is not real arrival time.

All learners see the same feedback and the same two no-query forecasts.
The recorded gain vs best static is the difference from the least
aggregate loss among fixed 0, 1/2 and 1 on this panel. This is an
ex-post strong control, not a deployed selector. The status unit cap
divides a positive total gain by actual status reads, assuming equal
other costs. When the comparator is local-only, include the extra
644 bytes per training condition for all-party pooling. A hypothetical
free natural label removes the marginal status price only if such a
truthful label already arrives independently. In this experiment every
such label is produced by simulator calls. We do not observe a user,
future approval, counterfactual online feedback or a payment.
