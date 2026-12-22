# Finite-budget NDU control, a convergent finite-jump scheme, and the encoder gradient

## Result and exact scope

This supplement closes a specific mathematical gap: a sufficient-state, finite-budget recursive-control problem with the project's actual cubic preference has a Bellman principle and verifiable value bounds. A separately defined, time-scaled finite-state jump scheme has an explicit first-order convergence bound. Neither result proves that the existing encoder is sufficient, that the shared neural policy attains the Bellman optimum, or that the complete multimodal model has been trained.

The actual fixed preference is
\[
 h(u)=\frac98u+\frac1{64}u^3,\qquad
 C_p(y)=\mu-\frac14\operatorname{Var}_p(y),\quad
 \mu=\sum_jp_jy_j,\qquad {\cal U}_p(y)=h^{-1}(C_p(y)).
\]
The actual domain is \(0\le y_j\le1\). The new proofs use this domain without clipping. The eight-root training objective remains an external average of conditional recursive values. It is not replaced by a new initial chance node or by a flat mean-variance functional of terminal outputs.

Primary source identities:
- assessment496220f29ebef58f818ae9a0331ce38c8f664295, especially local/inverse/recursive;
- J1 core7df2baa1e8daac7fb930845b40462c78b96fcb2e, especially proxy_ce/proxy_context/gradient;
- original registration83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd;
- already-reviewed jump/reset supplement003962027b1363b8af4eeee3951b280e409f0b4f;
- later shared coreabb487def11865ce85d0bab604ab6531e1163ffd, scoped reconfirmation of its R1/R2 proxy and zero-encoder-VJP fields.

No registration, code, scored checkpoint or historical failure is rewritten. The finite checker is exact rational JavaScript, not a model, native run, HIA run or encoder call.

## 1. What a sufficient controlled state must contain

For one external input \(x=(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video})\), a proposed encoder produces \(z_0=E_\psi(x)\). This alone does not establish a Markov state.

Use a public information state \(s\) sufficient for the conditional joint law of all future observations, admissible controls and terminal payoffs. It may contain the current joint latent state, all visible emitted payloads and decoded feedback, resource balances, accumulated costs, clock/refractory ages, requested modalities, and a belief over hidden environment variables. A finite public history can itself be a state in a finite-horizon model. A compressed latent can replace it only after sufficiency or an explicit approximation has been established.

Hidden target labels are not automatically policy inputs. If utility uses a hidden target, its conditional law belongs in the environment/belief model. Giving the controller the target to make the transition Markov would change the information problem.

Let \(b\in\{0,\ldots,B\}\) be remaining generation budget. Each continuing transition consumes at least one unit. A reset may change the whole latent/output/memory state, but cannot restore consumed budget under this theorem. This guarantees a well-founded finite decision graph even if the physical reset returns to an earlier-looking state. A real protocol permitting zero-cost repeated resets needs a separate no-Zeno/properness argument.

One action \(a\) determines a joint probability kernel over marks, successor information states, costs, and terminal events. For simultaneous output allocation, \(a=w\) must actually affect the shared forward transition, joint output law and resource/cost accounting. Writing the five-action lottery probabilities as “shares” supplies none of this. Correlated modality innovations and correlated costs remain one joint mark; their covariance cannot be recovered from separate marginal laws.

There are three distinct reset semantics.

1. A finite-rate exogenous marked jump has a joint kernel/intensity.
2. A controlled or predictable instantaneous reset has an explicit intervention/boundary operator and, if relevant, refractory state.
3. A deterministic update of a represented population law is a deterministic transition of that entire law state.

The previous source review established that the threshold-cell and population-law implementations do not, by themselves, supply a full stochastic multimodal generator. The theorem below does not invent such an intensity.

## 2. The actual local operator is monotone and stable

**Lemma.** For fixed probabilities \(p_j\ge0,\sum p_j=1\), \({\cal U}_p\) maps \([0,1]^m\) into \([0,1]\), is coordinatewise nondecreasing, and is \(8/9\)-Lipschitz in the sup norm.

**Proof.** Since \(y^2\le y\),
\[
0\le\operatorname{Var}(Y)\le\mu(1-\mu).
\]
Consequently \(C_p(Y)\ge\mu-\mu(1-\mu)/4\ge0\) and \(C_p(Y)\le\mu\le1\). The increasing cubic has \(h(0)=0,h(1)=73/64>1\), so its inverse is in the required interval.

Differentiating the polynomial CE gives
\[
 \frac{\partial C_p}{\partial y_j}
  =p_j\left[1-\frac12(y_j-\mu)\right]\ge \frac12p_j,\qquad
 \sum_j\frac{\partial C_p}{\partial y_j}=1.
\]
The segment between any two cube points stays in the cube. Integrating these derivatives along it proves monotonicity and
\[
 |C_p(y)-C_p(z)|\le\|y-z\|_\infty.
\]
Finally \(h'(u)=9/8+3u^2/64\ge9/8\), giving the stated factor. Zero probability components cause no difficulty. \(\square\)

The value-domain assumption is substantive. Equal probabilities on \((0,5)\) and \((0,6)\) give CE values \(15/16\) and \(3/4\), respectively. Increasing the second outcome decreases CE, even though both right-hand sides lie in \([0,1]\). Testing only the inverse RHS would miss this failure.

## 3. Finite-budget DPP and verification

Let terminal utility be \(G(s)\in[0,1]\). At a nonterminal node \((b,s)\), each feasible action \(a\in A_b(s)\) has a finite joint kernel. Its successor variable is either a terminal payoff \(G(t)\), or a continuation value \(v_{b-d}(s')\) with integer \(d\ge1\). Define
\[
 (T_{b,a}v)(s)
 =h^{-1}\!\left(E[Y_{b,a}(v)]-\tfrac14\operatorname{Var}[Y_{b,a}(v)]\right).
\]
A fixed policy is evaluated by applying this operator at every declared decision node.

**Stopping convention matters.** In the actual assessment, STOP contributes its terminal payoff inside the current local root or child operator. A deterministic STOP therefore returns \(h^{-1}(G)\) at that node. It is not silently replaced by \(G\). The terminal boundary of a graph with no further decision is its specified terminal utility. Inserting an otherwise irrelevant decision node can therefore change the fixed-h score.

Assume:
- the displayed public state is sufficient;
- action sets are nonempty and finite;
- all reachable utilities stay in the cube;
- admissible policies have perfect recall and permit pasting an admissible continuation after each distinct successor information state;
- constraints are represented in the state and action sets, not by a hidden cross-branch or cross-input coupling.

Then the optimum over this unrestricted admissible policy class satisfies
\[
 V_0=G,\qquad V_b(s)=\max_{a\in A_b(s)}(T_{b,a}V)(s).
\]
Other explicitly specified terminal boundaries work identically.

**Proof.** Induct on remaining budget. Every policy's child value is at most the corresponding \(V_{b-d}\). The lemma implies that its parent value is at most \(T_{b,a}V\), hence at most the displayed maximum. Conversely, choose a maximizing current action, then paste maximizing child policies. The finite graph and finite action sets make these choices attainable. Equal information states must receive the same continuation policy; the sufficient-state assumption makes the same optimal Markov choice valid there. This proves equality and produces a Markov optimizer. \(\square\)

For compact action sets the same induction works when kernels, payoffs and admissibility are continuous and maxima are attained. These additional hypotheses must actually be supplied; a KKT point is not a substitute.

**Verification.** If an array \(W\) takes values in the same cube, has terminal boundary at least \(G\), and \(W_b(s)\ge T_{b,a}W(s)\) for every action, induction gives \(W\ge V\). If a feasible policy attains these equalities while all other actions remain below \(W\), it is optimal for this finite problem. This is a certificate, rather than a claim that numerical optimization happened to converge.

For an approximate Bellman array in the same cube with exact terminal boundary and every local residual bounded by \(\varepsilon\), monotonicity and the \(8/9\) Lipschitz bound give
\[
 \|W_b-V_b\|_\infty
 \le \varepsilon\sum_{k=0}^{b-1}(8/9)^k
 =9\varepsilon[1-(8/9)^b].
\]
This remains valid when continuation edges consume more than one unit: induct against the increasing bound on all smaller budgets.

**Certified intervals.** Evaluate CE at complete lower and upper continuation vectors; monotonicity encloses the true CE. Invert each endpoint by rational polynomial comparison on a grid of spacing \(\tau\), then take the maximum lower and maximum upper action bounds. Each endpoint has at most one grid-spacing error. The full interval width obeys
\[
 \ell_b\le(8/9)\max_{j<b}\ell_j+2\tau,\qquad
 \ell_b\le18\tau[1-(8/9)^b]
\]
for an exact terminal boundary. A single exact RHS has inverse width at most \(\tau\), but a nontrivial child interval has two rounded endpoints. The initially authored one-endpoint width formula was actually rejected by the checker; the rejected source and observation are retained as1bdb0d2718c9bd892f8b221fa1dd52c3d8851d8d. No transition, value, menu or test grid was changed to obtain the corrected certificate.

The frozen two-state/two-level example enumerates all16 feedback policies and all4 open-loop schedules. Its Bellman policy is JUMP at state0 and STOP at state1 at either decision level. The exact interval result gives approximately0.5593706089060153 versus0.4814623245534911 for the best open-loop schedule. The strictly positive gap is certified by rational endpoints:
\[
 \frac{94185336515645013080865}{1208925819614629174706176}>0.
\]
The decimal displays are not acceptance arithmetic. This example verifies the finite definition and feedback comparison, not a multimodal learned-model result.


## 4. A new, convergent finite-state jump clock

This section defines a new family. Its preference at clock step \(\Delta\) is
\[
 g(v)=v/8+v^3/64,\qquad h_\Delta(v)=v+\Delta g(v).
\]
At \(\Delta=1\) this is the project's fixed cubic, but replacing fixed \(h\) by \(h_\Delta\) at other step sizes changes the preference specification. It does not recompute, improve or reinterpret a registered J1/R1 score.

Let the state space have finitely many elements. Each state has a nonempty finite action set, fixed independently of the unknown value vector. For each action, the generator row \(Q_i^a\) is autonomous, has nonnegative off-diagonal entries, row sum zero, and exit rate
\[
 -q_{ii}^a=\sum_{j\ne i}q_{ij}^a\le\Lambda<\infty.
\]
Parameters defining these rows may be frozen model parameters. The theorem does not permit an unanalysed dependence \(Q=Q(v)\). Explicit clock dependence would require additional time regularity in the consistency estimate.

For \(\Delta\Lambda\le1\), use the stochastic Euler kernel
\[
 P_\Delta^a=I+\Delta Q^a,\qquad
 (T_\Delta v)_i=\max_a h_\Delta^{-1}
 \left(E_{P_\Delta^a(i,\cdot)}v-\tfrac14
       \operatorname{Var}_{P_\Delta^a(i,\cdot)}v\right).
\]
This kernel is not the exact continuous-time transition matrix \(\exp(\Delta Q)\).

**Theorem.** On the value cube, \(T_\Delta\) is monotone and has sup-norm Lipschitz constant
\[
 c_\Delta=(1+\Delta/8)^{-1}.
\]
Define
\[
 \Gamma_i^a(v)=\sum_{j\ne i}q_{ij}^a(v_j-v_i)^2,\qquad
 F_i(v)=\max_a\{(Q^a v)_i-\tfrac14\Gamma_i^a(v)-g(v_i)\}.
\]
The autonomous initial-value problem
\[
 \frac{dV}{d\tau}=F(V),\qquad V(0)=\phi\in[0,1]^m
\]
has a unique solution for every finite remaining horizon \(\tau\), and it stays in the cube. With
\[
 M=\frac54\Lambda+\frac9{64},\quad
 L=3\Lambda+\frac{11}{64},\quad
 C=\frac14\Lambda^2+\frac{11}{64}M,\quad
 D=C+\frac12LM,
\]
the exact-arithmetic scheme satisfies
\[
 \|T_\Delta^n\phi-V(n\Delta)\|_\infty
 \le D\Delta^2\sum_{k=0}^{n-1}c_\Delta^k
 \le Dn\Delta^2.
\]
For a fixed horizon \(T=n\Delta\), this is a first-order bound \(DT\Delta\).

**Proof: stability and exact jump expansion.** The CE derivative argument from Section 2 is unchanged because \(P_\Delta\) is a probability law. Now \(h_\Delta'\ge1+\Delta/8\). The inverse remains in the cube, proving monotonicity and the factor \(c_\Delta\).

For one state/action let \(a=(Qv)_i\) and \(b=\Gamma_i(v)\). Direct expansion, with no small-jump approximation, gives
\[
 \mu=v_i+\Delta a,\qquad
 \operatorname{Var}_{P_\Delta}(v)=\Delta b-\Delta^2a^2,
\]
\[
 C_{P_\Delta}(v)-v_i
 =\Delta(a-\tfrac14b)+\tfrac14\Delta^2a^2. \tag{1}
\]
Here \(|a|\le\Lambda\), \(0\le b\le\Lambda\), and the variance is nonnegative because the Euler row is stochastic. Its upper bound is \(\Delta\Lambda\). Since CE is at most its mean,
\[
 -\tfrac54\Lambda\Delta\le C_{P_\Delta}(v)-v_i
 \le\Lambda\Delta.
\]
This two-sided argument is needed: simply dropping the positive quadratic term in (1) inside an absolute value would not prove the bound.

Write \(w=h_\Delta^{-1}(C_{P_\Delta}(v))\). The identity \(w+\Delta g(w)=C_{P_\Delta}(v)\), together with \(0\le g(w)\le9/64\), gives
\[
 |w-v_i|\le M\Delta.
\]
The action-specific first-order drift \(F_i^a(v)=a-b/4-g(v_i)\) therefore obeys
\[
 w-v_i-\Delta F_i^a(v)
 =\tfrac14\Delta^2 a^2+\Delta[g(v_i)-g(w)].
\]
On the cube, \(g'\le11/64\), so
\[
 |w-v_i-\Delta F_i^a(v)|\le C\Delta^2. \tag{2}
\]
Taking maxima preserves this uniform estimate. This proves consistency without expanding a reset into an infinitesimal displacement.

**Proof: the limiting ODE.** On the face \(v_i=0\),
\[
 F_i^a(v)=\sum_{j\ne i}q_{ij}^a
              (v_j-\tfrac14v_j^2)\ge0.
\]
On the face \(v_i=1\), every action has
\[
 F_i^a(v)=\sum_{j\ne i}q_{ij}^a(v_j-1)
 -\tfrac14\sum_{j\ne i}q_{ij}^a(v_j-1)^2-g(1)\le0.
\]
Thus the vector field points inward on every cube face.

For two cube vectors, the \(Qv\) difference is at most \(2\Lambda\) times their sup distance. Each squared difference in \(\Gamma\) changes by at most four times that distance, so the risk term contributes at most \(\Lambda\). The \(g\) contribution is at most \(11/64\). Finite maxima preserve the resulting constant \(L\). The field is locally Lipschitz also in a neighbourhood of the cube. Existence and uniqueness for the finite-dimensional ODE, together with inward invariance, therefore give a global solution on every finite horizon. Moreover \(\|F(v)\|_\infty\le M\) on the cube.

The exact ODE flow over one step has remainder at most \(LM\Delta^2/2\):
\[
 \left\|V(t+\Delta)-V(t)-\Delta F(V(t))\right\|_\infty
 \le\int_0^\Delta L M s\,ds.
\]
Combining this estimate with (2) gives a one-step scheme-versus-flow defect at most \(D\Delta^2\). Apply the \(c_\Delta\) stability factor at each subsequent step and sum the geometric recurrence. This proves the theorem. \(\square\)

The same proof quantifies the inverse solver. If each local inverse endpoint is rounded outward with error at most \(\tau_{\rm inv}\), either endpoint adds at most
\[
 \tau_{\rm inv}\sum_{k=0}^{n-1}c_\Delta^k
\]
to the exact-scheme value error; the total interval width adds at most twice this expression. Taking \(\tau_{\rm inv}=O(\Delta^2)\) keeps an \(O(\Delta)\) global enclosure at a fixed horizon. The present checker instead freezes the much smaller grid \(2^{-80}\) for its finite test list.

For row-wise Markov control, the maximization is also compatible with verification. Within the cube, each off-diagonal derivative of \(F_i^a\) is
\[
 q_{ij}^a[1-\tfrac12(v_j-v_i)]\ge q_{ij}^a/2.
\]
Hence the system is cooperative. A bounded measurable time/state selector gives a Carathéodory ODE with the same uniform Lipschitz and invariant-domain properties. The comparison principle follows, for example, by applying a positive-part maximum estimate to the cooperative field and Gronwall's inequality. Its value is bounded above by the solution for \(F=\max_a F^a\). Choosing the least-index maximizing action along the continuous solution \(V(\tau)\) gives a measurable selector whose ODE is that solution. This verification statement concerns this newly defined finite-state, rectangular Markov control family. It does not make the actual shared neural parameter class rectangular.

### Reset interpretation and limits of the theorem

For a finite-state marked reset \(R(i,a,z)\) with finite intensity measure \(\nu_i^a\), the off-diagonal rates may be
\[
 q_{ij}^a=\int {\bf1}_{\{R(i,a,z)=j\}}\,\nu_i^a(dz),\quad j\ne i.
\]
Then the full risk contribution is
\[
 \Gamma_i^a(V)=\int [V(R(i,a,z))-V(i)]^2\,\nu_i^a(dz).
\]
No derivative approximation replaces this square. Resource and remaining-budget components can be part of the finite state; admissibility may prevent jumps once the budget is exhausted.

The clock theorem has a fixed terminal horizon and continues to apply the preference drift \(-g(V)\) when \(Q=0\). It is not an instant-stop boundary theorem. To use absorbing termination, controllable immediate STOP, threshold-triggered reset, or a hybrid diffusion/impulse boundary, one must specify and match the boundary/intervention operator. The earlier finite-budget theorem already handles explicit terminal marks under its declared per-decision STOP convention. The two conventions cannot be exchanged silently.

The pure-diffusion exponential cancellation does not extend verbatim to finite jumps. For \(Z=\exp(-2\kappa V)\),
\[
 \frac{QZ}{Z}
 =-2\kappa QV+2\kappa^2\Gamma(V)
 +\sum_{j\ne i}q_{ij}
 \{e^{-2\kappa(V_j-V_i)}-1
       +2\kappa(V_j-V_i)-2\kappa^2(V_j-V_i)^2\}.
\]
The last term is generally nonzero. It is the same reset obstruction retained in the already-audited jump supplement, not an omitted diffusion correction.

### Exact finite checks of the scheme

The checker uses two specified two-state generators with exit rates at most one, all 25 value pairs on the frozen five-point grid, both actions, both rows, and four step sizes. Its 400 rows verify the exact variance identity and the consistency bound using rational cubic-inverse enclosures. For \(\Lambda=1\), the displayed constants reduce exactly to
\[
 M=89/64,\quad L=203/64,\quad C=2003/4096,\quad D=22073/8192.
\]
These finite checks support the implementation of the formulas. The theorem, not a grid sample, supplies the uniform claim.


## 5. Counterexamples that prevent changing the research question

### Fixed \(h\) has no identity-consistent refinement

Take one state, no jump, terminal value \(1/2\), and a physical horizon of one. Repeating the old fixed operator \(n\) times produces \(u_n=h^{-1}(u_{n-1})\). Because \(h(u)\ge9u/8\),
\[
 0\le u_n\le\tfrac12(8/9)^n\longrightarrow0.
\]
This collapse occurs even though nothing happens physically. It cannot be called a consistent finer discretization of an unchanged continuous preference.

The new clock family instead converges to
\[
 V'=-V/8-V^3/64,\quad V(0)=1/2.
\]
Putting \(w=V^{-2}\) gives \(w'=w/4+1/32\), and hence
\[
 V(T)=\sqrt{\frac8{33e^{T/4}-1}}.
\]
The checker encloses \(e^{1/4}\) using the Taylor polynomial through degree 24 and a rational geometric remainder. It encloses the square root by exact polynomial comparisons. At \(T=1\), this yields approximately \(0.4397312529135486\). For 32 steps the scaled scheme is approximately \(0.43984996554697015\), while fixed-\(h\) iteration is approximately \(0.011389395394670921\). No floating-point exponential is used in the checker.

For this zero-generator example, the theorem gives \(D=297/8192\). All six frozen resolutions \(n=1,2,4,8,16,32\) satisfy the bound after explicitly adding the inverse enclosure tolerance. The mathematical collapse concerns the exact fixed-\(h\) recurrence; a finite inverse grid can eventually impose its own rounding floor and is not used to prove an infinite-limit claim.

### Eight roots are an external population average

The frozen actual assessment groups identical public inputs with weights equal to group size divided by eight, then averages their conditional recursive values. With four root values \(1/4\) and four root values \(3/4\), that objective is exactly \(1/2\).

If these roots are instead treated as a new chance stage, their CE is \(31/64\) and the new score is \(h^{-1}(31/64)<1/2\). Even eight identical root values \(1/2\) would become \(h^{-1}(1/2)<1/2\). Both the new root variance and the extra cubic inverse alter the objective. The example uses attainable conditional values: deterministic terminal utilities \(h(1/4)\) and \(h(3/4)\) are in the original domain.

For a differentiable common parameter vector \(\vartheta\), the declared empirical objective is
\[
 J(\vartheta)=\frac18\sum_{r=1}^{8}U_r(\vartheta),
\]
with the actual information/alias rules respected. This formula does not license eight independent parameter choices. It also does not by itself establish generalization from those eight inputs.

### Recursive NDU is not flattened terminal mean-variance

Let the two child values be \(1/4\) and \(3/4\), each created by a deterministic terminal utility \(h(1/4)\) or \(h(3/4)\). A fair root gives recursive value \(h^{-1}(31/64)\). Flattening the terminal law and applying NDU once gives a strictly larger value, certified by disjoint exact inverse intervals. Removing intermediate inverses changes the criterion.

The reason to specify recursion explicitly is also visible without cubic arithmetic. At a future information set compare:
- action A: a fair Bernoulli payoff \(0\) or \(1\), CE \(7/16\);
- action B: deterministic payoff \(113/256\), CE \(113/256>7/16\).

Suppose the present root reaches this information set with probability \(1/2\); otherwise its payoff is \(1\). Flat terminal mean-variance prefers A:
\[
 C_{\rm flat}(A)=45/64,\qquad
 C_{\rm flat}(B)=735263/1048576,\qquad
 C_{\rm flat}(A)-C_{\rm flat}(B)=2017/1048576>0.
\]
The conditional decision prefers B. Applying an increasing cubic inverse preserves these orderings. Recursive NDU is a deliberately different, dynamically composable criterion; it is not a proof that the flat criterion already satisfies Bellman recursion.

### Independent Bellman actions can exceed a shared policy class

Take two equally weighted public states with opposite optimal actions. A matching action yields conditional value \(3/4\), a mismatch \(1/4\). Restrict the policy class to two constant deterministic actions, shared across both states. Every feasible common action has global mean \(1/2\). Pasting the two individually best actions gives \(3/4\), a relaxation gap \(1/4\).

This is a specific counterexample to independent optimization within a nonrectangular class. It is not a claim that every neural network has this restriction. If an encoder maps these two distinguishable public states to the same representation and the controller observes only that representation, the same deterministic alias restriction occurs. The observed implementation's public-key grouping must be checked separately; the example does not relabel its actual states.

A global shared-\(\theta\) optimum, if sought, must retain the common parameter constraint across every branch and root. The unrestricted Bellman solution supplies an upper bound or a representational target under the stated hypotheses. It supplies a feasible neural solution only after realizability is proved or a concrete common parameter vector is verified.

## 6. The complete gradient into a trainable encoder

The following differential is exact for a differentiable finite law with fixed support and a locally fixed information partition. Let \(\kappa=1/4\), \(\sum_jp_j=1\), and \(U=h^{-1}(C_p(y))\). Write
\[
 \mu=\sum_jp_jy_j,\quad
 A_j=p_j[1-2\kappa(y_j-\mu)],\quad
 B_j=(1+2\kappa\mu)y_j-\kappa y_j^2.
\]
Differentiating the mean and second moment gives
\[
 dU=\frac{\sum_j A_j\,dy_j+\sum_j B_j\,dp_j}{h'(U)},
 \qquad \sum_jdp_j=0. \tag{3}
\]
Every probability path and continuation-value path is present. Adding a constant baseline to all \(B_j\) leaves the probability differential unchanged.

For unnormalized weights \(w_j\), \(W=\sum_jw_j>0\), \(p_j=w_j/W\),
\[
 \frac{\partial U}{\partial w_j}
 =\frac{B_j-\sum_kp_kB_k}{W h'(U)}.
\]
For softmax logits the corresponding derivative is
\[
 \frac{p_j(B_j-\sum_kp_kB_k)}{h'(U)}.
\]
If the actual probabilities include a coverage map such as \(q_j=(1+11p_j)/16\) for five actions, the chain factor \(11/16\) must be included. Replacing those probabilities by unconstrained softmax values changes both derivatives and feasible policies.

For the new clock family, replace \(h'\) by \(h_\Delta'\). The cubic derivative remains positive. The value-domain guarantees \(A_j\ge p_j/2\) and \(\sum_j A_j=1\), but those domain guarantees are not transferred to an arbitrary extrapolated surrogate.

### Reverse recursion and shared parameters

On a finite unrolled graph, start each external-root adjoint at \(1/8\). At a parent with adjoint \(\lambda\), add
\[
 \lambda\,A_j/h'(U)
\]
to its child-value adjoint. Add the terms \(\lambda B_j\,dp_j/h'(U)\) to every shared parameter on which the law depends. Continue through terminal utility, costs, joint transition states, output heads, feedback, and any differentiable reset. A terminal mark receives the same chain rule through its own utility. Contributions to a shared child state or shared parameter are summed; no branch receives a private copy of the parameter.

If the initial state is \(z_{0,r}=E_\psi(x_r)\), then, when this is the encoder's only use,
\[
 \nabla_\psi J
 =\frac18\sum_{r=1}^{8}
   [D_\psi E_\psi(x_r)]^{T}\nabla_{z_{0,r}}U_r.
\]
Further uses of the encoder, encoded feedback, or parameter-dependent beliefs contribute their own chain terms. This equation gives a genuine end-to-end encoder VJP contract. It does not generate that VJP in a runtime which deliberately freezes the encoder.

For simultaneous allocation \(w\), the continuation differential must include how \(w\) changes the whole joint transition and cost law. The covariance effect belongs to that law. Differentiating only a lottery's categorical probabilities does not implement a simultaneous-allocation gradient.

### Exact gradient check

The frozen rational fixture uses
\[
 p=(1/2,1/2),\quad y=(227/512,355/512),\quad
 \mu=291/512,\quad C=289/512=h(1/2).
\]
Thus \(U=1/2\), \(h'(U)=291/256\), and the value adjoints in (3) are
\[
 (136/291,\ 120/291).
\]
Let a scalar parameter change \(p\) by \((-1,+1)\) and \(y\) by \((+1,-2)\). The probability contribution is \(64/291\), the value-path contribution is \(-104/291\), and the complete derivative is
\[
 -40/291.
\]
An independent dual-number evaluation gives \(dC=-5/32\), which divided by \(h'(U)\) is the same result. A separately evaluated centered difference at \(2^{-20}\), with exact cubic inverse intervals, lies within \(2^{-12}\) of this derivative. This is a finite mathematical check; it invokes no encoder.

### What differentiability does and does not justify in the actual source

The frozen J1 source computes \((v/8).backward()\) for each of eight contexts. It explicitly records frozen actual codec feedback, zero encoder VJP calls, a frozen EmbeddingGemma encoder, and autograd into the fusion adapter. Its proposal extension has domain \([-1,1]\); the actual codec NDU domain remains \([0,1]\). It explicitly disclaims an unbiased actual-objective gradient.

The scoped reconfirmation of shared core abb487def11865ce85d0bab604ab6531e1163ffd finds the same external averaging and zero encoder calls. Its R2 proposal restricts gradients to the shared audio-head rows \(4000:12000\), with 136000 parameter words, and freezes policy parameters. The full candidate is separately reevaluated through actual codecs and gates. Those are useful, narrower training contracts, not implementation of the encoder derivative above.

Ordinary reverse differentiation of (3) requires the represented laws and path functions to be differentiable. Hard codec quantization, finite binary32 arithmetic, Hamilton count allocation, discrete action argmax, changing public-history alias partitions and quality-minimum ties need separate treatment. A straight-through derivative, continuous shadow or held-feedback proposal is a specified surrogate; it is not automatically an unbiased derivative of the accepted serialized output objective.

With a finite action maximum and a unique maximizing branch separated by a strict gap, the local value is differentiable when that branch is differentiable. At ties, the ordinary derivative need not exist; directional derivatives or appropriate generalized derivatives require their own stated hypotheses. An encoder that changes which public histories are identified can alter the information partition itself, so assuming a fixed partition there would omit a real discontinuity.

For inference, fixed learned parameters and a feasible control law define the forward-generation process. For training, all shared weights and the encoder parameters must be optimized against the declared common objective and constraints, then tested through the actual output contract. Bellman verification for unrestricted actions and exact local differentiation do not prove that this nonconvex shared training problem has reached its global optimum.


## 7. A concrete implementation boundary for the next model

The implemented exact checker is an executable instance of the finite-budget recursion and the clock scheme. For each state/budget it computes all admissible action laws, propagates outward rational intervals, and selects the maximum of their endpoints. The finite example checks this recursion against all time/state policies, rather than comparing only two hand-picked controls. The clock example implements the stochastic Euler row and compares its whole interval to an independently bounded analytic solution.

To connect such an operator to an actual multimodal model, the callable transition must expose one joint successor/terminal law and exact resource consumption. The public state, actions, budget decrement, STOP convention, terminal utility domain and external root weights are part of the contract. The shared parameter vector is passed unchanged to every occurrence of that transition. A learnable encoder must expose its actual VJP if encoder training is claimed. An implementation that only exports frozen encoder embeddings can still support inference or adapter training, but does not meet that encoder-training claim.

For a finite model, the interval Bellman result supplies an independently checkable upper certificate. A proposed shared policy can be evaluated with the same local law and interval arithmetic. A gap between those results is evidence about that relaxation and that policy, not proof that no richer shared network can close it. If the public-state sufficiency, transition law, exact utility or resource admissibility is missing, the theorem cannot fill in those data by assumption.

### Precisely qualified HIA scope

The actually executed complete-head qualification concerns the same fixed 3072-dimensional image-head function on four complete input cases. Each response contains a four-byte status and 3072 binary32 words: 12292 bytes per response, 49168 bytes across the four responses, and 12288 output words. “Four cases” does not mean four separately implemented and tested modality heads.

The five method groups and 3184 calls also cover primitive arithmetic, activations, Core error handling and ABI rejection. They do not establish multimodal end-to-end training, a tensor automatic-differentiation engine, GPU execution, or encoder gradients. The actual HIA source and byte-ABI qualification is distinct from the old MKL backend; none of the theory in this supplement retroactively supplies its still-open uniform kernel-error bridge.

This scope is bound to final actual HIA delivery ac458a3243f4a4c2943e977689cd979df72ced83 and actual receiver result061a4acb4f1bc46b508ff21840c506c951472837. That original native execution is not repeated here.

## 8. Reproduction, retained rejection and limitations

The fixed final protocol is7234d313f71a7934fd355f04998c54a47ac03c4d. The exact verifier isefc14beb8f3c0893a2639749b59d3b3fbf73375b. Its complete result is24e1665a10d0fa7dfcae4c89ce17eb67477df270.

The verifier actually completed in the functions JavaScript environment with:
- 6748 assertions;
- 695 rational inverse calls;
- 55600 exact dyadic inverse comparisons;
- 125 local-domain rows;
- 400 finite-generator rows;
- all 16 finite feedback policies and all 4 open-loop schedules;
- all six fixed versus scaled clock resolutions.

The complete result is 406867 bytes and includes every finite row and rational endpoint, not a summary standing in for an unretained run. It binds six full input texts and the exact rational helper. The companion replay map specifies their whole Git identities and the precise invocation. No Python, Rust, model, HIA, H dispatch or reference mutation occurs.

The initially rejected width claim remains visible as protocol a6e9a6df8b5852d8197835607622aa26bcbb35bf, checker5721060591bbac5d3224579eb9da85db57dbd112, and actual rejection observation1bdb0d2718c9bd892f8b221fa1dd52c3d8851d8d. Its finite example has total inverse interval width \(2/2^{80}\), exceeding the erroneous one-endpoint bound \((17/9)/2^{80}\). The final checker explicitly preserves that counterexample and uses the two-endpoint bound. This is a mathematical certificate correction, with unchanged scientific sources and finite test data.

The supplement establishes the stated finite sufficient-state control result, an autonomous finite-jump convergence theorem, and a complete smooth finite-law gradient. It does not prove encoder sufficiency, a diffusion or impulse comparison theorem, convergence for unbounded jumps, numerical guarantees for arbitrary native kernels, shared-neural global optimality, all quality gates, or full-foundation-model completion. It contributes no new path to the fixed 15206-item repository semantic-coverage count.
