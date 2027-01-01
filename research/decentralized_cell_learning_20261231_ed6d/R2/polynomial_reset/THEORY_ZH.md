# 固定多项式矩目标的 reset 编辑：完整条件推导

中文提要：对固定连续物理过程、固定奖励矩、共同正分母和次数为 d 的多项式目标，本文证明逐格导数根数上界，并保留恒零、相切、保护约束与实际编码值的验证义务。均值—方差目标的一般保守界是每格 6 根；单比率的 1 根特例不可直接推广。这里没有执行根隔离、原生工具链或模型实验，也不把这类已知标量问题外推为通用 NDU 训练。

Status: theory only; 0 new experiments, solvers, factories, native/model calls, owner writes or ref updates. No frozen controls are rerun. The construction below is not a general neural NDU or unknown-reward training result.

## 1. Fixed family and polynomial target

Use the reviewed continuous R19 regenerative family (blob 6b61fd2e290a8590f49c51bb4f212296a1d8d422). Fix D,beta,s,h>0, b=beta/D>0, kappa=s/beta>0 and T(a)=h+kappa*a. Search a compact positive interval [a_L,a_U] with a finite common reward partition. A singleton domain is checked directly.

On each cell, the K fixed cycle-reward numerators satisfy
\[
R_i(a)=A_i a+B_i e^{ba}+C_i,\qquad \eta_i=R_i/T.
\]
Coefficients are fixed on that cell. All moments share the same b,T, physical model, reward identity and complete tail/age semantics.

Let d be a nonnegative integer and
\[
P(y)=\sum_{|\alpha|\le d}c_\alpha y^\alpha,\qquad F(a)=P(\eta(a)).
\]
Multi-indices have nonnegative integer components. Coefficients, units and target are fixed before selection. d=0 means a constant objective. A state-observable second moment is not automatically a cycle-duration moment, a Fano factor or a cumulative-reward variance.

## 2. Numerator degree

Clear only the known positive common denominator:
\[
N=T^d P(R/T)=\sum_\alpha c_\alpha T^{d-|\alpha|}\prod_iR_i^{\alpha_i}.
\]
Each term has d factors. Choosing j exponential factors leaves d-j affine factors. Hence
\[
N=\sum_{j=0}^d e^{jba}p_j(a),\qquad \deg p_j\le d-j.
\]
Zero blocks and cancellations are allowed. The full containing real exponential-polynomial space has dimension
\[
M_N(d)=\sum_{j=0}^d(d-j+1)=(d+1)(d+2)/2.
\]

## 3. Derivative numerator

For d>=1,
\[
F'=H/T^{d+1},\quad H=TN'-d\kappa N
=\sum_{j=0}^d e^{jba}q_j,
\]
\[
q_j=Tp_j'+(jbT-d\kappa)p_j.
\]
The degree-d leading term cancels in q0, so deg q0<=d-1. For j>=1, deg qj<=d-j+1. If pj is nonzero of degree m, qj has degree exactly m+1 because its new leading coefficient is jb*kappa times that of pj.

Thus H lies in the complete containing space
\[
\mathcal E_H=\mathbb R_{d-1}[a]\oplus
\bigoplus_{j=1}^d e^{jba}\mathbb R_{d-j+1}[a],
\quad M_H=d(d+5)/2.
\]
The root bound below is M_H-1 when H is not identically zero. It uses this particular exponential-polynomial space, not an arbitrary dimension count for the smaller coefficient subfamily. For d=1 it conservatively gives 2; the earlier single-ratio identity H'=R''T sharpens that special case to 1. For d=2 the general bound is 6, not 1.


## 4. Root theorem proved by repeated Rolle

**Theorem.** Let lambda_0<...<lambda_m be distinct real numbers, n_j positive integers, and p_j real polynomials with degree at most n_j-1. A nonzero function
\[
f(x)=\sum_{j=0}^m e^{\lambda_j x}p_j(x)
\]
has at most \(\sum_j n_j-1\) zeros, counting multiplicity, on any nondegenerate finite closed interval. Endpoint zeros count with their analytic multiplicities. An identically zero function is excluded.

Proof. These functions are analytic on the entire real line. Their blocks are linearly independent: if their sum vanished on an interval, analytic continuation would make it vanish everywhere; divide by the largest exponential with a nonzero coefficient polynomial and let x tend to positive infinity. A nonzero polynomial cannot equal a sum of exponentially decaying polynomial terms. Thus the supposed identity is impossible.

For one block the statement is the polynomial root bound. For several nonzero blocks, divide f by exp(lambda_0*x), preserving zeros and multiplicities. Differentiate n_0 times. The lowest polynomial disappears, and every remaining block becomes
\[
e^{(\lambda_j-\lambda_0)x}
(D+\lambda_j-\lambda_0)^{n_0}p_j(x).
\]
Its degree is unchanged and its leading coefficient is multiplied by the nonzero number (lambda_j-lambda_0)^{n_0}. Independence makes the resulting function nonzero. Repeated Rolle gives at least Z-n_0 zeros if the original function has Z>=n_0 zeros, including multiplicities; if Z<n_0 the desired bound already holds. Induction on the remaining blocks yields
\[
Z-n_0\le\sum_{j=1}^m n_j-1,
\]
which proves the theorem. Zero coefficient blocks may be removed; retaining their degree allowances is merely conservative.

Applying this theorem to the complete containing space in section 3 gives, for d>=1 and H not identically zero,
\[
\#\{\text{stationary roots per cell, with multiplicity}\}
\le d(d+5)/2-1.
\]
This is a real-exponent result. It does not apply to arbitrary oscillatory functions. It is a bound for a specified complete exponential-polynomial space, not a claim that every M-dimensional function family has at most M-1 roots. It is not asserted sharp for the physical coefficient restrictions.

For d=1, N is a single affine-plus-exponential numerator and
\[
H'=TN''=T b^2 B e^{ba}.
\]
If B is nonzero, H is strictly monotone and has at most one root. If B=0, H is constant, either nowhere zero or identically zero. This tighter special argument does not extend to all polynomial targets.

## 5. Flat objectives and zero decisions

On a connected cell with T>0, H identically zero is equivalent to F being constant, and hence to
\[
N=c_*T^d.
\]
Equivalently, all p_j with j>=1 vanish and p_0=c_*T^d. Indeed any nonzero p_j for j>=1 produces a nonzero q_j of one higher degree, so independence prevents cancellation across exponential blocks. The remaining equation Tp_0'-d*kappa*p_0=0 has precisely the displayed polynomial solutions.

A nonconstant P can be constant along this particular moment curve: for an indicator observable, eta_2-eta_1 vanishes identically. Classifying P alone is therefore insufficient. When d=0 the objective is constant without invoking the stationary-root bound.

A flat cell has an interval of stationary points, not finitely many isolated roots. It must be recorded as a separate case. Floating-point smallness is not an identity proof. An implementation needs exact symbolic identities or validated certificates for coefficient zero, nonzero signs and root multiplicity; if these are unavailable within its frozen budget, its result is UNKNOWN. The theorem supplies no general numerical zero-decision procedure.

## 6. Polynomial protection constraints and global candidates

Fix finitely many non-strict constraints
\[
G_\ell(\eta(a))\ge0,\qquad \deg G_\ell\le e_\ell,
\]
where every e_l is a nonnegative integer. Thresholds are included as constant coefficients. No constraint is learned or changed after observing candidates. Clear its known positive denominator:
\[
C_\ell(a)=T^{e_\ell}G_\ell(R/T)
=\sum_{j=0}^{e_\ell}e^{jba}p_{\ell,j}(a),
\qquad \deg p_{\ell,j}\le e_\ell-j.
\]
Its sign is the sign of the original constraint. If C_l is nonzero, the same theorem bounds its boundary roots, counting multiplicity, by
\[
L(e_\ell)=(e_\ell+1)(e_\ell+2)/2-1.
\]
For e_l=0 this bound is zero: a constant constraint is either satisfied everywhere, violated everywhere, or identically at equality. An identically zero numerator is satisfied for a non-strict constraint; it is not a collection of infinitely many isolated boundaries. An equality constraint requires its own exact equality certificate, or can be represented mathematically by two opposite non-strict inequalities. Strict inequalities do not provide the compact-maximum conclusion used below.

Let the fixed search interval have J common cells. Include all J+1 cell/domain knots. Include every root of every nonzero protection numerator and every root of H on every nonflat cell; test feasibility at the candidate itself. Keep tangencies and repeated roots even when endpoint signs do not change. Non-strict constraints can leave a single feasible point, so a sign-change-only algorithm is insufficient.

For this continuous regenerative family the moments glue continuously across reward knots; this follows from their integral definition, not from arbitrary independently supplied coefficient tables. A table implementation must preserve that provenance and boundary consistency. The feasible set is a closed subset of the compact search interval; if nonempty, it is compact and F is continuous on it. A maximizer lies at a feasible cell/protection boundary or at an interior stationary point, unless the objective is flat on its cell. In the flat case any feasible representative has the same value within that cell.

A conservative count of candidate types is
\[
(J+1)+J\sum_\ell L(e_\ell)+J R(d)+J,
\]
where R(1)=1, R(d)=d(d+5)/2-1 for d>=2, and the stationary term is zero for d=0. The last J allows one representative per nonempty flat cell. This deliberately overcounts shared endpoints and multiplicities. It is not a bound on numerical isolation iterations.

The finite mathematical candidate characterization does not imply that finite-precision software has isolated all roots or decided all degenerate cells. Distinct roots with overlapping uncertified enclosures cannot simply be merged. Coefficient intervals, rather than fixed exact coefficients, require a separate robust-family argument: roots of the interval centers do not cover all permitted coefficients.

## 7. Explicit mean-minus-variance algebra

Let eta_1 be E_mu[Y] and eta_2 be E_mu[Y^2] for the same bounded stationary state observable Y. Activity and age rewards for the second moment must actually be the squares of those for the first moment. This is stationary state variance, not passage-time variance, counting-process Fano factor or asymptotic variance of a correlated cumulative reward.

For fixed lambda>=0, with consistent units,
\[
F=\eta_1-\lambda(\eta_2-\eta_1^2).
\]
Put L_i=A_i a+C_i, E=exp(ba). Then
\[
N=T(R_1-\lambda R_2)+\lambda R_1^2
=p_0+Ep_1+E^2p_2,
\]
\[
p_0=T(L_1-\lambda L_2)+\lambda L_1^2,\quad
p_1=T(B_1-\lambda B_2)+2\lambda B_1L_1,\quad
p_2=\lambda B_1^2.
\]
Writing p_0=r_2 a^2+r_1 a+r_0, p_1=s_1 a+s_0 and p_2=t_0 gives
\[
r_2=\kappa(A_1-\lambda A_2)+\lambda A_1^2,
\]
\[
r_1=h(A_1-\lambda A_2)+\kappa(C_1-\lambda C_2)+2\lambda A_1C_1,
\]
\[
r_0=h(C_1-\lambda C_2)+\lambda C_1^2,
\]
\[
s_1=\kappa(B_1-\lambda B_2)+2\lambda A_1B_1,\quad
s_0=h(B_1-\lambda B_2)+2\lambda C_1B_1,\quad
t_0=\lambda B_1^2.
\]
The derivative numerator is H=q_0+E q_1+E^2 q_2, with
\[
q_0=(2hr_2-\kappa r_1)a+(hr_1-2\kappa r_0),
\]
\[
q_1=\kappa b s_1a^2+
(hb s_1+\kappa b s_0-\kappa s_1)a+
(hs_1+hb s_0-2\kappa s_0),
\]
\[
q_2=2\kappa b t_0a+(2bh-2\kappa)t_0.
\]
The three containing blocks have dimensions 2,3,2. Thus a nonzero H has at most six roots per cell, counting multiplicity. This is a valid conservative bound, not a claim of six realized roots or a sharp physical bound. When lambda=0, the special single-ratio argument again applies.

## 8. A physically valid mean-variance instance

This is an exact analytic example, not a numerical run. Set D=beta=s=h=1 and restrict a to [1/4,1]. Let Y be one on the activity tail y>=1 and zero below that threshold and throughout the refractory-age interval. Then Y^2=Y. Integrating the original untruncated activity density numerator gives
\[
R_1=R_2=r(a)=e^{-1}(e^a-1),\qquad T=1+a.
\]
The source is one fixed indicator reward for the entire interval. It is not redefined at each candidate.

Write zeta=e^{-1}, E=e^a and p=r/T. For lambda=2,
\[
F=2p^2-p,\qquad N=-(1+a)r+2r^2.
\]
Its numerator coefficients are
\[
p_0=(1+a)\zeta+2\zeta^2,\quad
p_1=-(1+a)\zeta-4\zeta^2,\quad
p_2=2\zeta^2.
\]
The derivative numerator factors exactly:
\[
H=\zeta(aE+1)\,[4\zeta(E-1)-(1+a)].
\]
Equivalently,
\[
q_0=-(1+a)\zeta-4\zeta^2,\quad
q_1=-a(1+a)\zeta+4(1-a)\zeta^2,\quad
q_2=4a\zeta^2.
\]
Also
\[
p'=\zeta(aE+1)/(1+a)^2>0,\qquad F'=(4p-1)p'.
\]

For a=1/4, exp(a)-1<a*exp(a) implies p< a/(1+a)=1/5<1/4. At a=1, p=(1-exp(-1))/2>1/4 because exp(1)>2. Therefore exactly one interior stationary point exists and it is a strict minimum, characterized by
\[
4e^{-1}(e^a-1)=1+a.
\]
No value of that root has been computed here. The maximum of this example lies among its endpoints; no numerical comparison of those endpoints is asserted.

The old one-root rule is genuinely false for general polynomial targets, even with this same physical family and only this one monotone moment. Let
\[
P(p)=p^3/3-9p^2/40+p/20.
\]
Then
\[
P'(p)=(p-1/5)(p-1/4).
\]
The strict monotonicity and endpoint inequalities above show that F(a)=P(p(a)) has exactly two distinct interior stationary points. This is a formal counterexample to importing the single-ratio one-root rule, with no numerical solving or new experiment.

On the same interval, the non-strict protection G(p)=-(p-1/5)^2>=0 leaves exactly one feasible reset value. Its cleared numerator has a double root, because p' is positive there, while its sign is negative on both sides. This is an explicit tangency case that a sign-change-only scan would miss. No encoded feasibility of that real point is asserted.

## 9. Actual-format and error contract

The source rewards, full age and tail terms, physical parameters, shared partition, polynomial coefficients and all protection constraints must be frozen before candidate selection. The theory uses fixed exact quantities. Outward numerical intervals may enclose those quantities, but their center values cannot silently redefine the objective.

A useful numerical result requires a positive denominator lower bound T_L>0, validated evaluation of coefficients and all products, powers, exponentials and divisions, and complete coverage of the feasible search domain. Every root enclosure crossing a cell boundary needs the corresponding boundary and both valid coefficient pieces. No unproved sign decision, zero tolerance or merging of unresolved close roots is permitted.

The stored reset parameter is an encoded value, generally different from an abstract real root. Re-evaluate its actual decoded value, all moments, domain membership and all protection conditions. For a non-strict constraint, a certified nonnegative lower bound suffices; an interval merely containing zero does not certify equality or feasibility. A continuous feasible set may contain no feasible value of the chosen finite format. In that case the continuous theory authorizes no stored candidate.

If every feasible search region, including previously pruned regions through their retained valid certificates, is covered by a global objective upper bound U, and an actually encoded, independently certified feasible candidate has objective lower bound L, then U-L is a valid upper bound on its suboptimality relative to the continuous feasible maximum, provided the enclosures are consistent. This also bounds its gap to the maximum over encoded feasible values. If no encoded feasible candidate exists, or U<L because of inconsistent certificates, adoption must be rejected. A root-count theorem alone supplies neither U nor L.

For an explicit moment-error bound, suppose
\[
|\eta_i-\hat\eta_i|\le\epsilon_i,\quad M_i=|\hat\eta_i|+\epsilon_i.
\]
For fixed exact polynomial coefficients,
\[
|P(\eta)-P(\hat\eta)|\le\sum_i L_i\epsilon_i,
\]
\[
L_i=\sum_{\alpha:\alpha_i>0}|c_\alpha|\alpha_i
M_i^{\alpha_i-1}\prod_{j\ne i}M_j^{\alpha_j}.
\]
This follows by integrating the gradient along the line segment in the containing box. No independence of the moment errors is assumed. Polynomial factors with exponent zero equal one, including at a zero coordinate; terms with alpha_i=0 are omitted from that derivative sum.

If the exact coefficient c_alpha is enclosed by a center hat c_alpha and radius epsilon_c,alpha, use the gradient bound for the center polynomial and additionally include
\[
\sum_\alpha\epsilon_{c,\alpha}\prod_i M_i^{\alpha_i}.
\]
This bounds the difference between the exact-coefficient target at the true moments and the center-coefficient polynomial at the approximate moments. All finite-arithmetic evaluation errors must also be included, not only the final division. Applying the same construction or full outward interval evaluation to each protection polynomial yields a sufficient feasibility certificate. Objective error bounds alone do not certify complete root isolation.

Tangencies, multiple roots, nearly zero coefficients and nearly coincident roots can require arbitrarily higher precision than a coarse display suggests. Unresolved identity, isolation, ordering or feasibility at the fixed resource limit is UNKNOWN; it is not a reason to relax the original gate.

## 10. Complete cost accounting and implementation limits

The finite root bound controls the number of mathematical candidate types, not the cost of producing their certificates. At least the following costs remain separate.

1. Source preparation. Read and bind the complete K reward definitions, age rewards, common partition, tail contract and physical parameters. The original cumulative reward/tail representation can prepare each cell's moment coefficients with work proportional to the actual supplied grids per moment. This is not free if rewards change, and it is not a claim that unknown reward functions have been learned.

2. Polynomial preparation. Let S be the number of nonzero monomials of P. In a dense degree-d polynomial,
\[
S\le {K+d\choose d},
\]
so preparation can grow rapidly with K even though the final containing root space depends only on d.

For one explicit naive construction, expand each monomial as d factors, including the required T factors. After m factors the possible pairs (exponential index, polynomial degree) occupy at most
\[
{m+2\choose2}
\]
coefficient positions. Multiplication by an R_i has at most three contributions per position (constant, a, exponential); multiplication by T has at most two. Thus a conservative upper bound is
\[
3S\sum_{m=0}^{d-1}{m+2\choose2}
=3S{d+2\choose3}
\]
coefficient multiply-accumulate incidences for these expansions, plus at most S*M_N(d) positions for coefficient scaling and summing the monomials. This is a formal bound for this named algorithm, not an executed operation count. Actual sparsity or shared computations can reduce it. For d=0 no factor expansion is needed.

The derivative coefficients then require O(M_H) formal coefficient operations. Evaluating the polynomial blocks by Horner uses O(d^2) formal arithmetic operations, plus construction or validated evaluation of the d exponential powers. Every protection polynomial incurs its corresponding degree-e_l work on every cell. Precision, operand size, outward rounding, exponential evaluation and input verification are separate costs; unit-cost arithmetic is not a CPU measurement.

3. Root and feasibility certification. All scalar function/derivative evaluations, subdivision branches, precision escalations, multiplicity/zero decisions, tail validation, root ordering and failed attempts must be counted. A bounded number of roots does not bound these operations or their bit complexity. Near-collisions and degenerate coefficients can defeat any preassigned numerical budget even though the mathematical candidate set is finite. A practical protocol must freeze budgets and preserve failures or UNKNOWN outcomes.

4. Stored-candidate verification. Encoding, actual decoded-value evaluation, protection checks, objective bounds, source/currentness checks, independent next-use evaluation and owner adoption have their own costs. The scalar objective certificate cannot stand in for an authorization, a learned benefit, an independent evaluation, or a payment receipt.

For numerical conditioning on a cell with right endpoint u, the same function may be written in the basis exp(j*b*(a-u)) with adjusted coefficients. This leaves all dimensions and root counts unchanged. Such coefficients should be derived from the original stable reward representation and enclosed with their conversion errors. Replacing an overflowing exp(b*a) by a shifted display without accounting for coefficient conversion does not certify the original function.

No latency, CPU, memory, energy or communication advantage has been measured here. The original four-state controls and all their counts remain attached to their original frozen sources; none has been rerun or borrowed as a qualification for this extension.

## 11. What this does and does not provide for NDU editing

For a known one-parameter continuous physical family, fixed bounded reward moments, one finite common partition, and a declared finite-degree polynomial target, this reduction gives a constructive mathematical search contract: a positive common denominator, explicit coefficient degrees, a finite stationary/boundary root bound, exact degeneracy cases and an actual-format feasibility requirement. It extends the earlier single-ratio contract without falsely retaining its one-root bound.

It does not identify arbitrary neural NDU rewards, optimize a changing representation, solve a general nonlinear Cell circuit, certify a log utility, or infer missing teacher/model information. A polynomial approximation to another target is a new surrogate and needs a separately proved approximation and constraint error; it does not inherit exact equivalence. Targets containing moments outside the assumed shared R_i/T family also need a new derivation.

The derivative used here is an analytic sensitivity. Avoiding an unrolled backpropagation implementation for this fixed scalar problem is not eliminating global credit assignment or proving that BP can be replaced in general model training. The Rolle argument and exponential-polynomial algebra are classical mathematical tools. The contribution here is their explicit reduction and bounded-scope interface for this fixed family, not a claim of mathematical priority.

## 12. Provenance and execution status

- Mathematical source reviewed earlier: continuous R19 regenerative/reset theory, Hepta Git blob 6b61fd2e290a8590f49c51bb4f212296a1d8d422.
- Independent earlier review of that physical source and projection-bias table: blob 5485eeb1e2f9e67594dfbd7eaecb62368f7e56e7.
- Related finite-projection bridge review: blob df9a5837c4d71b5ca454c0af9e2b4459aa496b50; no projected-chain result is substituted for physical moments here.
- A separate reviewer checked the degree formulas, the complete-space dimension, the d=2 six-root bound and constant-degree caveats by reasoning only. That check was not an executable validation or an independent numerical root certificate.
- This artifact contains a proof and analytic examples only. New scientific executions: 0. New numerical root solves: 0. New source-model evaluations: 0. New native or model executions: 0. New real-user observations: 0. No production source or Git ref is changed.
- The offline executor is not bypassed. Only immutable private Git text blobs and readback identities are used for preservation. No runtime or solver receipt is fabricated.

