# Second finite-development GPI weight program: mathematical scope

This note states the pre-execution justification for the single frozen proposal. It does not report a solver outcome. The parent is complete checkpoint `0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e`; the original norm and rounding anchor remains `cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b`. Only the same sixteen previously consumed development graphs are used.

## 1. Exact weighted DAG policy improvement

Let each legal continuation action use its stored nonnegative binary64 edge weights exactly:

\[
T_a L(s)=\sum_{(p,t,c)\in E(s,a)}p\,[L(t)-c].
\]

Terminal actions use the captured terminal reward. No edge-weight normalization is performed or required. For a fixed policy, write `T_pi L = r_pi + P_pi L`, where `P_pi` is strictly upper triangular in the verified graph order. Therefore `P_pi` is nilpotent and the exact policy value is unique.

Take the already verified full parent value `L=V_parent` and define `safe(s)={a : T_a L(s)>=L(s)}` over every legal action. If a new policy selects only safe actions, its residual `e=T_new L-L` is nonnegative and

\[
V_{new}-L=(I-P_{new})^{-1}e
=\sum_{k=0}^{N-1}P_{new}^{k}e\ge0.
\]

This is a full-state guarantee on these exact finite graphs. It does not require stochastic rows, a discount factor, or a model of future unseen worlds. The implementation still computes the complete new exact policy value independently after selecting actual rounded scores.

## 2. A sufficient linear branch in the shared Q147 head

The hidden rows and all fixed terminal score words remain unchanged. At each ordinary state, the parent action is the fixed safe witness. The new witness score must exceed every unsafe competitor in the covering family. That cover contains all legal Q actions and the highest-scoring legal fixed terminal action, with the original first-index tie rule. Other fixed terminal actions cannot win over this representative under any Q edit. Membership in this cover does not assert that an action is attainable inside the original radius or that a single shared head can realize arbitrary choices jointly.

The parent witness need not remain the selected action: another safe action may overtake it. This keeps the sufficient set broader than demanding every existing action identity remain fixed, while protecting every state's parent value, including previously root-unreachable states.

At OOD_007 state 532, the designated witness is READ. The former WAIT action is safe because `T_WAIT L=L`. Consequently a constraint that READ beat only unsafe actions need not change the policy at all. Before any scientific execution, the protocol was corrected to make READ exceed every other legal action at this one target, including safe WAIT and every legal terminal. The target, floor, radius, and compute budget were not changed.

## 3. Actual source49 ordering, not only exact-real affine ordering

For Q row `j`, let its exact-real score at the parent be `m_j=H dot theta_parent,j`, and let `delta=theta_new-theta_parent`. The qualified source49 expression has 49 multiplications, 49 additions, and depth at most 11. On the original accepted ball, the already qualified uniform error bound is

\[
E_j=(F-1)\sum_i |H_i|(|\theta_{anchor,j,i}|+1)+49\eta F,
\quad F=(1+2^{-53})^{11},\quad\eta=2^{-1074}.
\]

The frozen input gates verify the original radius is below 1, anchor Q magnitudes below 2, and hidden magnitudes at most 1. Every accepted new coordinate differs from its original anchor by less than 1. The source49 intermediate sums are therefore far below binary64 overflow. This envelope remains centered on the original anchor even though the optimization objective uses a different center.

Fixed terminal scores are exact stored constants with no new rounding error in this comparison. For witness `w` and competitor `a`, impose

\[
(h_w-h_a)^T\delta\ge m_a-m_w+E_w+E_a+2^{-30}.
\]

The actual source49 witness score then exceeds the actual competitor score by at least the positive strict margin. At ordinary states this excludes every unsafe argmax; at the target it forces actual READ. The proof uses the stored candidate's exact coefficients after serialization. The floating-point optimization proposal alone is not the certificate.

## 4. Step objective and original-anchor acceptance are different objects

The one analytic QP minimizes `0.5*||delta||^2` relative to the complete parent, subject to the chosen linear INNER branch. Its numerical right-hand side is rounded upward after adding the fixed `2^-36` solver guard. The exact acceptance inequality has no tolerance.

After materializing and reading back all 147 parameter words, acceptance separately requires

\[
\|\theta_{stored}-\theta_{anchor}\|^2\le R_0^2,
\qquad R_0^2=\|\theta_{anchor}\|^2/4.
\]

It would be incorrect to replace this with a bound on `||delta||`, or to reset the original radius around the parent. A minimum-step proposal that fails the original ball is rejected. Such a failure would not prove that no different feasible point lies in the ball: the objective center and ball center differ.

For any complete nonnegative returned multiplier vector `lambda`, the exact INNER dual lower bound is

\[
D(\lambda)=b_{INNER}^{T}\lambda-\tfrac12\|A^T\lambda\|^2.
\]

For a stored INNER-feasible step, `0.5||delta||^2-D(lambda)>=0` by weak duality. This is a bound for one fixed witness branch and step objective. It is not a global NDU optimum, a minimum number of edited weights, or a statement that neural-network gradients were never used anywhere. This program uses analytic objective and constraint derivatives and performs no neural backpropagation.

## 5. Why the endpoint still needs checking

Under the parent policy, state 532 has exact root occupancy 1 and the abstract READ replacement has positive advantage. A shared weight edit can change earlier actions, so that parent occupancy is not automatically the new occupancy. Forcing READ at state 532 alone does not establish a strict new root improvement.

The fixed endpoint therefore requires all 8,688 actual selected states to remain at or above the parent value and the OOD_007 root value to increase strictly. It also records the complete new policy and the gross/fee decomposition relative to both the parent and original KEEP. No original off-path repair is deleted merely because it was unreachable under one previously observed root policy.

## 6. Limits of interpretation

The proposal is the second adaptive GPI iteration on the same consumed finite development data. Fresh-128 inputs and results are not accessed. A successful candidate would show that an analytically specified policy improvement can sometimes be compiled into a single shared parameter edit under the fixed guards. It would not establish generalization, market profit, full-model circuit understanding, single-weight causal attribution, or global optimality. A failed proposal is retained without changing the target, witnesses, radius, solver budget, or acceptance rules.
