# When an additional evaluation is worth its cost

## Controlled computation belongs inside the output portfolio

A ledger establishes which costs were incurred. It does not by itself prove that incurring them was optimal. A controller that maximizes global recursive utility must include an admissible computation or observation service in its action menu, alongside output and refinement. The computation service has its own complete joint transition law, cost, duration, possible failure and information.

For the existing common-clock profile, an admitted service with one declared duration d has
\[
 Q_{\rm compute}(s)=F_{\exp(4a_sd)}
 \left(\mathbb E[V(S')\mid s,\mathrm{compute}]\right).
\]
The child state S' includes the paid cumulative cost, completed time, observed information, updated resource ledger, retained failure/completion identity, and all model/law/preference versions. A failed evaluation is one of the admitted successor states. Its incurred work is retained.

This expression requires the stated common-duration semantics. A random physical duration correlated with the outcome cannot generally be collapsed to one mean duration, or moved through nonlinear F. Such a service needs a justified full clock/path operator or a valid uniform enclosure.

## An exact finite value-of-information example

The following is an analytic two-world service contract. It is not a claim that a natural encoder or evaluator can reveal an unknown future target.

The current conditional support is omega in {0,1} with probability 1/2 each. Two output actions have gross terminal assessments
\[
 R_A=(-1/2,-3/2),\qquad R_B=(-13/8,-1/2).
\]
Each output action takes one declared tick. A computation service takes one tick, pays non-refundable fee c, and reveals omega before the output choice. The signal is an assumed admitted observation of a present input feature; a real implementation must establish its actual information law. The deadline permits at most one computation followed by one output. After this observation only A and B are eligible.

Fix P=(0,0), so E=exp(1/16), and let the already paid cost be C. Output can finish the episode immediately after its own service; no utility evolution is charged after completion.

Without computation, A is best because its conditional mean is -1, whereas B's is -17/16. Therefore
\[
 V_{\rm stop}(C)=F_E(-1-C).
\]
After observing omega, A is best in world 0 and B is best in world 1; both selected gross assessments are -1/2. All future fees are already inside that continuation, so
\[
 V_{\rm compute}(C,c)
 =F_E(F_E(-1/2-C-c))
 =F_{E^2}(-1/2-C-c).
\]
The equality follows by direct substitution in the Mobius map. There is no independent-marginal substitution or post-flow fee subtraction.

## Exact fee threshold

Because F_E is strictly increasing,
\[
 V_{\rm compute}(C,c)>V_{\rm stop}(C)
 \quad\Longleftrightarrow\quad
 F_E(-1/2-C-c)>-1-C.
\]
Solving this scalar inequality gives
\[
 c<c_*(C),\qquad
 c_*(C)=-1/2-C+
 \frac{4(1+C)}{4+(E-1)(3-C)}.
\]
Equality means equal utility; an interval implementation must retain ambiguity unless it has a separate justified strict margin.

Use only the analytic bracket 17/16<E<16/15. Then
\[
 \frac{19}{42}<c_*(0)<\frac{61}{134},
 \qquad
 \frac{27}{62}<c_*(1)<\frac{29}{66}.
\]
For the same fee c=89/200,
\[
 c_*(0)-c>\frac{31}{4200}>0,\qquad
 c-c_*(1)>\frac{37}{6600}>0.
\]
Thus the globally preferred action is to compute at C=0, but to emit A directly at C=1. Both choices use the same observations, preferences, law, output menu and fee. Only the cumulative cost differs.

The derivative in the terminal argument of F_{E^2} is at least 1/E^2>225/256 throughout [-4,0]. Applying the mean-value theorem between c and c_* gives explicit value margins:
\[
 V_{\rm compute}(0,c)-V_{\rm stop}(0)>
 \frac{93}{14336},
\]
\[
 V_{\rm stop}(1)-V_{\rm compute}(1,c)>
 \frac{111}{22528}.
\]
Every payoff used here, including counterfactual output choices after the fee, remains inside the profile's [-4,0] terminal domain.

## Q32 implementation of this regression

The exact rational reference fee 89/200 is not Q32-representable. A possible declared Q32 fee is
\[
 c_Q=\lfloor 89Q/200\rfloor/Q,\qquad Q=2^{32},
\]
with 0<=c-c_Q<1/Q. The C=0 preference for computing becomes no weaker. At C=1 the fee remains above its threshold because
\[
 c_Q-c_*(1)>\frac{37}{6600}-\frac1Q>0.
\]
All four gross assessments and C=0 or 1 are exactly Q32. A native test can therefore use this fee and outward Riccati flow intervals without pretending that 89/200 itself is an exact native literal. Its numerical interval width must still be included in the strict comparison.

The accompanying integer checker verifies the rational threshold brackets, margins, endpoint-domain constraints and exact raw fee. It does not run the native implementation, reveal a natural hidden label, or rerun the previous numerical experiments.

## No-benefit computation and policy class

Under a narrower no-change contract, an extra service supplies no new useful information, leaves the same continuation menu/law/preferences available, and only adds a nonnegative fee and a common elapsed prefix. Cost monotonicity and F_E(y)<=y on [-4,0] imply that the extra service cannot improve value. Strict loss follows whenever the fee or elapsed flow changes a value in the interior. This statement does not cover an exogenous state change that improves the future opportunity set.

Consequently, an actor or weight edit that preserves every actual action and output continuation in such a declared experiment cannot claim a utility gain from a better proxy loss alone. A real gain can instead come from improved admitted decisions, improved true output continuations, useful information or reduced future paid work. Each mechanism requires its own measurements and joint-law contract.

The Bellman construction presumes statewise continuation choices in the declared policy class. A single shared static parameter vector may constrain several states jointly. Statewise maxima alone do not establish that those choices can be realized by one such vector; the existing shared-policy feasibility gap remains relevant.

## Development acceptance

A corresponding implementation must preserve the complete paired law across output and computation actions, make information available only after the corresponding completion, carry every paid failed attempt into C, and compare all currently legal actions under one objective and common state version. It must distinguish the theorem's admitted signal from a prediction that merely asserts a conditional mean.

This analytic menu has two output alternatives and a computation action. It is not an implicit extension of the existing owner's five-action enum; an operational extension needs its own versioned action and completion contract.

The present native owner takes caller-declared continuation values. This analytic example defines a useful integration regression and an operational Bellman target. It does not establish natural multimodal quality, a calibrated physical fee, or a solved population world model.

