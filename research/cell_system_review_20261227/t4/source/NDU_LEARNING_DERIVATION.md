# T4: nonlinear recursive utility and differentiated credit

This experiment follows the exact derivation and validation frozen at
`de2075d91eb77c4bf029ae44a07ed8bdcddd22e4`. It asks whether replacing the
continuation derivative by a convenient common factor changes learning in
a bounded, known finite model. It does not register a new production NDU
aggregator or supply a real feedback owner.

## Model and derivatives

There are two states and two actions. A two-parameter stationary policy is
`pi(a=1|s)=(1+theta_s)/2`, with each theta projected to represented Q32 ±0.9.
For a fixed world and horizon H=10,

\[
c_t(s)=\sum_a\pi(a|s)r(s,a),\quad
z_t(s)=\sum_{a,n}\pi(a|s)P(n|s,a)V_{t+1}(n),
\]

\[
V_t(s)=c_t(s)+\beta z_t(s)+\gamma z_t(s)^2,
\qquad k_t(s)=\beta+2\gamma z_t(s).
\]

The exact local derivative is

\[
b_t(s)=\frac{r(s,1)-r(s,0)}2+
\frac{k_t(s)}2\sum_n[P(n|s,1)-P(n|s,0)]V_{t+1}(n).
\]

With alpha initially equal to the initial state distribution, propagate
`alpha_next(n)=sum_s,a alpha(s)*k_t(s)*pi(a|s)*P(n|s,a)` and accumulate
`gradient_s += alpha(s)*b_t(s)`. The independent reference differentiates
each Bellman expression, carrying both parameter sensitivities directly
from its continuation values, without constructing alpha.

All four learning arms retain the same correct local b. `fixed_discount`
changes only the propagation k to beta; `unit` changes it to one;
`shared_broadcast` averages the two complete recursive gradient components
and sends that common result to both coordinates. Thus the experiment
does not silently optimize a different reward in the negative controls.

## Boundedness and native arithmetic

Rewards and terminal values have magnitude at most 0.2, beta=0.6, and
gamma is either -0.15 or +0.15. If continuation values have magnitude at
most one, z does too, and `|V| <= 0.2+0.6+0.15=0.95`. Induction gives the
bound for every horizon, and k lies in [0.3,0.9].

The direct local term has magnitude at most 0.2. The difference between
two continuation expectations has magnitude at most two, so
`|b| <= 0.2+0.9=1.1`. Alpha has total mass at most one for every arm before
shared averaging. Each coordinate's accumulated gradient therefore has
magnitude at most 1.1H=11. The executable guard is 12, leaving slack for
binary64 evaluation; a violation aborts rather than clipping the gradient.

All native inputs and intermediate products fit signed Q32 under that
bound. Learning rate is exactly 1/16, the per-coordinate delta clamp is
exactly 1/32, and the image is the previously proved fixed two-export ELF.
The existing update wrapper minimizes its gradient argument, so T4 sends
the negative utility gradient to obtain ascent. Every call is compared
with the separate unbounded-integer oracle. Parameter projection happens
after the native delta and is recorded in every curve row.

The machine-code result proves the scalar update semantics, not the
binary64 Bellman gradient. Nearest conversion of a floating gradient,
toward-zero native multiplication and production NDU ties-even evaluation
are distinct operations. The present nonlinear world evaluator is a
research model; no production integer derivative is asserted.

## Assessment, costs and interpretation

Twenty-four predeclared families receive twelve training worlds each.
Every arm uses 48 updates and two native scalar calls per update. All
policies and training receipts are written before the 32 assessment
worlds per family are generated. These are new within-family worlds, not
zero-shot new-family evaluation. The operator can inspect the generator
and seeds, so this is development assessment without independent custody.

Retain all initial/final values, worse outcomes, direction diagnostics,
per-family comparisons, and costs. A wrong gradient can still improve
the terminal score, and a correct gradient need not win at a fixed step
size or on every assessment family. No learning-rate search or replacement
seed is permitted in this frozen run.

The reference calculation is diagnostic work performed in every arm and
included in recorded training CPU/wall. Equal native calls and fixed
logical model counts do not establish equal FLOPs, cloud lifecycle cost,
energy, money, or net end-to-end benefit. T4 cannot close production
canonical integration, independent evaluation or recursive improvement.
