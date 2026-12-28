# Evaluation cost and state consistency for recursive output portfolios

## Result and implementation consequence

A portfolio table must be evaluated at the cost and clock state to which it will actually be committed. Paying a common fee after choosing from a table computed at the old cumulative cost can reverse the optimal action. A reservation of spending capacity is not a non-refundable paid fee.

The current native Riccati implementation has explicit declared cost and clock fields, but those declarations are not a physical meter. This note specifies the additional contract for the operational ledger. It proves a cost uncertainty bound for the bounded common-clock profile; it does not claim that arbitrary host latency or natural decoder laws have been measured.

## 1. Profile and identities

Write Q=2^32, with preference coordinates P_L,P_R in [-Q,Q]. The implemented coefficient is
\[
 a=\frac{4Q-P_L-P_R}{256Q},\qquad \frac1{128}\le a\le\frac3{128}.
\]
For a declared duration d, E=exp(4ad) and the flow on [-4,0] is
\[
 F_E(y)=\frac{4Ey}{4-(E-1)y}.
\]
The denominator D=4-(E-1)y lies in [4,4E] for E>=1. Thus F_E preserves [-4,0], is strictly increasing in y, and
\[
 \frac1E\le \partial_yF_E(y)=\frac{16E}{D^2}\le E.
\]
Also
\[
 \partial_EF_E(y)=\frac{4y(4+y)}{D^2}\le0,\qquad
 |\partial_EF_E(y)|\le\frac1E.
\]
For the last bound put x=-y. Its exact algebraic justification is
\[
 [4+(E-1)x]^2-4Ex(4-x)=[4-(E+1)x]^2\ge0.
\]
These identities concern the mathematical profile. The native Q48/Q32 implementation additionally encloses its arithmetic outward.

## 2. A common paid fee reverses the action

Fix P=(0,0), d=1 and E=exp(1/16). Action A emits immediately with gross terminal assessment -19/18. Action B waits one service interval and then has gross assessment -1. A known cumulative cost C is included exactly once at terminal assessment:
\[
 Q_A(C)=-19/18-C,\qquad Q_B(C)=F_E(-1-C).
\]

No numerical exponential evaluation is needed. For 0<x<1, the positive exponential series gives
\[
 1+x<e^x<1/(1-x);
\]
hence 17/16<E<16/15.

At C=0, monotonicity in E gives
\[
 Q_B(0)>-64/61>-19/18=Q_A(0),
 \qquad -64/61+19/18=7/1098>0.
\]
At C=1,
\[
 Q_B(1)<-68/33<-37/18=Q_A(1),
 \qquad -37/18+68/33=1/198>0.
\]
The delayed action is optimal before the fee; immediate emission is optimal after it. Selecting B at C=0 and subsequently charging the common fee 1 therefore loses more than 1/198 under the actual declared objective.

This is an exact rational argument for the cost-state reversal already represented in the retained research examples. It is not a rerun of those experiments. The rational number -19/18 is not exactly Q32-representable; a native regression must use explicit outward rounding or establish a rounding margin. It must not label the rational reference as an exact Q32 literal.

Subtracting a fee after nonlinear transport, F_E(y)-k, is in general different from transporting its complete terminal effect, F_E(y-k). The same issue applies to common encoder, lookup, evaluator and failed-service fees.

## 3. A cost Lipschitz theorem for the finite profile

Consider a finite acyclic conditional decision graph. Pair states at cumulative costs C_1 and C_2 while keeping all other state coordinates equal. The assumptions below must hold throughout the cost bracket and all reachable child costs:

- Terminal assessment is R_h-C, in [-4,0].
- Every paired state has the same legal action set.
- For each action, its joint child law, complete observation, duration, preference coefficient and nonnegative added fees are identical in the paired states.
- A child's accumulated cost is C+k_{ha,j}; its value includes all later fees.
- Graph edges remain aligned. Shared successors retain all incoming probability weights.

For a terminal node set L_h=1. For each action define
\[
 Q_{h,a}(C)=F_{E_{ha}}\left(\sum_jp_{ha,j}
 V_j(C+k_{ha,j})\right),\qquad
 V_h(C)=\max_{a\in A_h}Q_{h,a}(C).
\]
Set
\[
 L_{h,a}=E_{ha}\sum_jp_{ha,j}L_j,\qquad
 L_h=\max_{a\in A_h}L_{h,a}.
\]

This Bellman policy class permits the declared continuation choice at each decision state. A shared static actor may constrain choices at several states jointly. The recursion does not by itself prove that all statewise maxima are realizable by one parameter vector.

**Proposition.** V_h and every Q_{h,a} are nonincreasing in C and Lipschitz with their respective constants L_h and L_{h,a}.

**Proof.** The terminal statement is exact. Assume it for the children. A complete probability-weighted child average is nonincreasing, and changing C by delta changes that average by at most sum_j p_j L_j |delta|. The increasing flow preserves the order; its derivative bound multiplies the variation by at most E_{ha}. Finally, a maximum over the same action set preserves monotonicity and the maximum Lipschitz constant: compare each action at C_1 and C_2, then take maxima. This is backward induction on the acyclic graph. No differentiability of the maximizing policy is assumed. In particular the optimal policy may change with C, as in Section 2. QED.

If every remaining path has total declared duration at most T and coefficients satisfy a<=3/128, then
\[
 L_h\le \exp(3T/32).
\]
Indeed each path product of E factors is bounded by that exponential, and each conditional expectation is a convex combination. The local weighted recurrence is often sharper than this uniform bound.

The common-menu assumption is substantive. If a cost change crosses a resource limit, deadline, reset boundary, legality rule or conditional-law change, this proposition cannot be used across that boundary. Partition the state domain and evaluate the resulting menus/laws, or retain an unresolved interval. Do not silently drop an action and claim the same optimality theorem.

## 4. Accepting a table with uncertain final fees

Suppose a completed evaluation will report actual paid cost C* in an a priori bracket [C_-,C_+], with the other paired-state assumptions above. For every eligible action the evaluator returns outward bounds on the complete Q values at both endpoints. Then
\[
 Q_{h,a}(C_+)\le Q_{h,a}(C^*)\le Q_{h,a}(C_-).
\]
Use the lower bound at C_+ and the upper bound at C_- as the action interval. The interval already includes the uncertain fee; it is not a post-selection surcharge.

A strict winner whose lower bound exceeds every competing upper bound is optimal throughout this bracket for the declared decision graph. At completion, the owner checks that the actual meter value lies in the bracket and that the query, law, preference, model, phase, version and legal menu still match. An out-of-bracket or stale completion rejects while retaining already incurred cost.

For a midpoint approximation C_0 with |C*-C_0|<=rho, let all numerical and other independently justified value errors be at most epsilon. If L bounds all eligible action constants, the uniform action error is at most
\[
 \Delta=L\rho+\epsilon.
\]
Selecting within epsilon_opt of the approximate maximum gives regret at most 2 Delta+epsilon_opt under the declared model: insert the approximate values between the true maximizing action and the chosen action, and apply the two uniform error bounds. This does not establish that a learned model equals the population law.

An unknown physical fee has no justified finite rho until a real quote, cap or meter contract supplies one. It must not be represented by zero.

## 5. The operational ledger contract

The ledger distinguishes:
1. reserved capacity, which reduces availability but may be released;
2. irrevocably paid utility cost C;
3. cumulative accepted work, including failed evaluations;
4. physical elapsed time and the declared model clock;
5. selected/pending work versus confirmed completion.

Each started evaluation receives an identity tied to the current owner snapshot, ledger epoch, model/law versions and preference. Its budget is accepted before the relevant work. Work counters never reset merely because evaluation returns an error. Failure does not roll back a paid fee or imply that pending output/refinement completed.

There are two sufficient cost-placement contracts:

**Known non-refundable prepayment.** A fee really settles before constructing the table. The table uses the resulting C'. The receipt binds that settled cost and the same ledger epoch. Calling a refundable reservation "prepaid" would violate this condition.

**Bounded cost uncertainty.** A table is valid for the entire predeclared fee/state region, and the final actual receipt falls inside that region. The strict comparison in Section 4 can then select safely. If an evaluator instead recomputes at the final measured state, all further recomputation time and cost remain part of the ledger; a second evaluation is not free.

The existing numerical structural counter, nominal owner MAC budget and utility fee use different units. A conversion needs an explicit measured or contractual definition. Hashes bind the chosen definitions; they do not create a physical calibration.

## 6. Clock, information and value of computation

Cost bounds alone do not bound clock changes. If time varies only in a common flow prefix with a fixed y, fixed law, fixed preference and unchanged feasible menu, then
\[
 |\partial_d F_{\exp(4ad)}(y)|\le4a\le3/32.
\]
This follows from the E derivative bound and dE/dd=4aE. It is a local prefix result. Time that changes first passage, output legality, decoder state, remaining horizon, information or the menu needs the corresponding full-state transition bound; endpoint clock checks alone are insufficient.

For a genuinely common completed prefix, F_E is increasing. Once its actual fee and information have entered the state, maximizing the continuation at that resulting state also maximizes utility through the common prefix. This validates the continuation choice after paying for evaluation.

It does not prove that paying for evaluation was optimal in advance. The global controller must also compare "evaluate/observe" with immediate legal output or another computation service, including the evaluation's fee, duration, failure and information distribution. That is a further controlled service in the same recursive objective.

Similarly, an encoder output may initialize the forward state, but its actual paid cost, time, provenance and relevant history must accompany it. Sufficient-state/Markov properties and natural multimodal quality require their own evidence.

## Verification scope

The accompanying algebra checker verifies the exact rational brackets, positive margins and coefficient range by integer arithmetic. It performs no exponential calls, model runs, old experiment reruns, native Rust tests, output dispatch or performance measurement. The native ledger integration and physical fee/time model remain distinct implementation and empirical work.

