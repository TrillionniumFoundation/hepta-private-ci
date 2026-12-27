# Mathematical review of the Cell learning and local-patch claims

## Scope and verdict

The source-removal identities, exact-nullspace construction, zero-extension preservation, and V4 cancellation construction are correct under the hypotheses below. They are standard linear-algebra identities instantiated for this implementation, not claims of new general learning theory. This review adds qualifications without changing any frozen protocol, fit, or result.

The main qualifications are consequential: exactness of Q48 accumulation is different from accuracy of a binary64 solve; a numerical SVD basis is not an exact nullspace certificate; equal scores across an encoder epoch do not imply equal result digests or authority; shrinking phrase tables can enlarge the domain of an *exclusive* gate; and the four-cluster statistical illustration applies to V1, whereas V2–V4 have eight declared future-template clusters. None of these controlled templates establishes independent-user sampling.

Reviewed sources: [learning and withdrawal theory](LEARNING_AND_WITHDRAWAL_THEORY.md), [finite-anchor limits](FINITE_ANCHOR_LIMITS.md), [V2](ANCHOR_PROTOCOL_V2.md), [V3](FEATURE_EXPANSION_PROTOCOL_V3.md), [V4](EXACT_PATCH_PROTOCOL_V4.md), and the native [head evaluator](../../../codex-rs/hepta-neuron/src/cell_head.rs), [learning contract/statistics](../../../codex-rs/hepta-neuron/src/head_learning_contract.rs), [ridge compiler](../../../codex-rs/hepta-neuron/src/head_ridge.rs), and [source ledger](../../../codex-rs/hepta-neuron/src/head_learning_ledger.rs). The accompanying [algebra check](theory_formula_checks_review_v1.py) and [result](theory_formula_checks_review_v1.json) record the reviewed input bytes and small original examples; they are not additional native qualification or user experiments.

## 1. Ridge addition and source withdrawal

Use row features, with the constant bias coordinate included: $X_s\in\mathbb R^{n_s\times p}$, $Y_s\in\mathbb R^{n_s\times m}$, and $U,U_0\in\mathbb R^{p\times m}$. Assume finitely many retained rows, a fixed feature/target contract, a single fixed prior, unit nonnegative sample weights, and $\lambda>0$. For weighted observations the same identities apply after multiplying each feature and target row by the square root of its fixed nonnegative weight.

For $J(U)=\sum_s\|X_sU-Y_s\|_F^2+\lambda\|U-U_0\|_F^2$, define $M=\lambda I+\sum_sX_s^TX_s$ and $N=\lambda U_0+\sum_sX_s^TY_s$. Then $M\succeq\lambda I$, the Hessian on each output column is $2M$, and the unique minimizer is $U=M^{-1}N$. The regularizer includes bias. Replacing sum loss by mean loss while keeping the same numerical lambda changes the objective; it is not an order-invariance argument.

Let $X\in\mathbb R^{r\times p}$, $Y\in\mathbb R^{r\times m}$ contain the removed rows, with $M'=M-X^TX$, $N'=N-X^TY$, and $U'=(M')^{-1}N'$. The **minus sign in the existing deletion formula is correct**:

\[
M'(U'-U)=-X^T(Y-XU),\qquad
U'-U=-(M')^{-1}X^T(Y-XU).
\]

Every factor has the required shape: $X^T(Y-XU)$ is $p\times m$. Consequently

\[
\|U'-U\|_F\leq
\frac{\|X^T(Y-XU)\|_F}{\lambda_{\min}(M')}
\leq\frac{\|X\|_2\|Y-XU\|_F}{\lambda}.
\]

These are upper bounds, not an assertion that small residual alone makes a source dispensable. In the scalar example $X=Y=1$, $U_0=0$, with no other observations, the full fit is $1/(1+\lambda)$, its residual is $\lambda/(1+\lambda)$, and removing it changes the fit to zero. The residual tends to zero while the change tends to one as $\lambda\downarrow0$. The empty-data mathematical optimum exists; the ledger deliberately exposes `None`, rather than publishing a newly learned prior-only head.

### Positive block inverse and its conditioning

Write $H=I_r-XM^{-1}X^T$. The symmetric block matrix

\[
K=\begin{pmatrix}M&X^T\\X&I_r\end{pmatrix}
\]

has quadratic form $u^TM'u+\|Xu+v\|_2^2>0$ for any nonzero $(u,v)$, because the retained matrix $M'\succeq\lambda I$. Its Schur complement with respect to $M$ is therefore $H\succ0$. Equivalently,

\[
H=(I_r+X(M')^{-1}X^T)^{-1},\quad
(M')^{-1}X^T=M^{-1}X^TH^{-1}.
\]

Substitution gives exactly the stated block-deletion formula. A useful explicit bound is

\[
\lambda_{\min}(H)=\frac1{1+\|X(M')^{-1/2}\|_2^2}
\geq\frac{\lambda}{\lambda+\|X\|_2^2},\qquad
\lambda_{\max}(H)\leq1.
\]

Positive definiteness does not make subtraction $I-XM^{-1}X^T$ numerically safe. Small eigenvalues amplify subsequent error, and forming a small difference of nearly equal quantities can itself lose accuracy. Even a scalar $H$ has condition number one while its formation can suffer cancellation. Rebuilding exact retained moments avoids subtracting approximate inverses; the subsequent solve still requires its numerical acceptance checks.

### What the implementation makes exact

The native contract admits at most 65,536 rows with Q24 coordinates and targets of magnitude at most $8\cdot2^{24}$. Each Q48 moment has absolute sum at most $2^{16}(8\cdot2^{24})^2=2^{70}$, below signed i128 capacity. The integer moment sums, including their merge order, are exact for the **provided quantized rows**. This is not exactness relative to an unknown unquantized measurement.

The current statistics/prior/compiler interface is restricted to at most 64 non-bias features and 16 actions. The separate native head constructor permits up to 4096 input features. V3/V4's expanded heads use explicit external construction or NumPy fitting followed by native evaluation; their wider head validity does not establish that the existing native ridge compiler fits those expanded schemas.

The ridge compiler converts those moments to binary64, scales its equations, performs a Cholesky solve, checks a residual of the rounded equations, and rounds accepted coefficients to Q24 with ties away from zero. A small checked residual alone is not a bound on coefficient error relative to the original real-data optimum without conditioning and data-rounding bounds. In exact arithmetic, if $\widehat U$ has residual $R=M\widehat U-N$, then $\|\widehat U-U\|_F\leq\|R\|_F/\lambda$; applying this to floating records requires accounting for error in $M,N,R$ themselves.

Bit-identical refitting requires the same exact admitted moments, canonical action order, prior and template, and the same deterministic numerical/quantization execution. It is not promised across all libraries, hardware, or floating evaluation orders. Source withdrawal only removes the explicitly represented contributions. Dependencies already embedded in an encoder, prior, distilled model, gate, or earlier selection remain unless separately rebuilt. Stable declared IDs prevent replay of those IDs; they do not prove that differently named content is independent or authorized.

## 2. Anchor constraints and finite precision

Let $A\in\mathbb R^{k\times p}$, with $N\in\mathbb R^{p\times q}$ an orthonormal basis for its **exact** nullspace, $q=p-\operatorname{rank}(A)$. Every feasible update is $D=NB$, $B\in\mathbb R^{q\times m}$, and $\|D\|_F=\|B\|_F$. With $R=Y-XU_0$, the unique constrained optimum is

\[
B_*=[(XN)^T(XN)+\lambda I_q]^{-1}(XN)^TR,\qquad U_c=U_0+NB_*.
\]

When $q=0$, the unique feasible update is zero. When an SVD threshold treats small nonzero singular values as zero, this is instead a computation in a chosen approximate subspace. Report $AN$ or the actual $A(U_c-U_0)$, as well as the threshold. The V2 report gives rank 32, nullity 33, and maximum floating anchor drift about $3.89\times10^{-16}$; this is a numerical diagnostic, not an exact-rank proof. [V2 fit record](results/anchor-v2-preparation/FIT_REPORT.json)

For a row $z$, decompose $z=z_\parallel+z_\perp$ relative to the row space of $A$. If $AD=0$, then $zD=z_\perp D$. Thus the finite-anchor theorem is exact on the full row space, and, under $\|D\|_2\leq r$,

\[
\|zD\|_2\leq r\|z_\perp\|_2.
\]

This worst-case bound is attained by a rank-one update in the $z_\perp$ direction when no additional coefficient restrictions apply. The unrestricted off-span counterexample in the original note is correct. Its arbitrarily large multiplier is a real-model counterexample, not a claim that native bounded coefficients can become arbitrarily large.

For an approximate constraint $E=AD$, a useful extension is

\[
zD=(zA^\dagger)E+z_\perp D,\qquad
\|zD\|_2\leq\|zA^\dagger\|_2\|E\|_2+\|z_\perp\|_2\|D\|_2.
\]

Here $A^\dagger$ is the Moore–Penrose inverse. Near linear dependence can amplify anchor errors through $zA^\dagger$. Merely being close to the row space is therefore insufficient if the residual term is omitted. A score infinity-norm drift below half the old strict action margin preserves the first maximum; ties require a separate tie-rule check.

### The Q24 drift bound really needs only one final truncation unit

Put $S=2^{24}$. The evaluator computes, for each native output row,

\[
A_r=S B_r+\sum_j F_jW_{rj},\qquad Q_r=\operatorname{trunc}_0(A_r/S),
\]

with integer bias $B_r$, features $F_j$, and weights $W_{rj}$. Division is truncation toward zero, including negative values; Python `//` or an arithmetic right shift does not reproduce it on negative nonmultiples. There is one division after the full sum, not one per product. The returned real score is $Q_r/S$, and its error from the decoded affine score is strictly below $1/S$.

For any two real numbers $a,b$, $|\operatorname{trunc}_0(a)-\operatorname{trunc}_0(b)|\leq\lceil|a-b|\rceil$. On either side of zero this follows from the floor/ceiling bound; across zero, truncation reduces the distance. Therefore two native affine evaluations with real score difference at most $\rho$ differ by at most $\lceil S\rho\rceil/S\leq\rho+1/S$, and differ exactly by zero if their accumulators agree.

If the parent coefficients $U_0$ are decoded from actual Q24 integers, $\widehat U$ are the computed pre-quantization coefficients, and $z$ includes the exact bias feature, coefficient rounding gives

\[
\rho_z\leq\|z(\widehat U-U_0)\|_\infty+\frac{\|z\|_1}{2S}.
\]

Thus the V2 bound $\|z\|_1/(2S)+1/S$, **plus the actual pre-quantization constraint residual**, is sufficient. Adding two full truncation units is unnecessary. Its reported `quantization_anchor_score_bound` contains the quantization/truncation terms only; the residual is a separate field. A rigorous certificate would bound the residual of the actual stored pre-quantization coefficients, including floating measurement error, or directly evaluate the final integer accumulators on the declared anchors. Native successful evaluation also requires range-valid scores and nonnegative uncertainty; a small drift bound alone does not establish those conditions.

V2's seven retention regressions do not contradict anchor preservation: the saved selection is `NoUpdate`, despite future correctness 8→37/64, because those inputs were outside the declared training-anchor guarantee. [V2 selection](results/chain-anchor-v2-anchor_constrained/SELECTION.json)

## 3. What V3 local coordinates do and do not guarantee

For a fixed old affine map $f_0(x)=z(x)U_0$, the V3 model is $f_3(x)=f_0(x)+h(x)B$. If $h(x)=0$, the mathematical maps agree. In native arithmetic, retaining the old feature integers, weights, bias, and their order while appending zero products makes their accumulators identical. This also preserves value, uncertainty, and abstention when those rows and the threshold are unchanged. A joint renormalization of the expanded vector would invalidate this argument; the implemented V3 feature rule explicitly avoids it. [V3 construction](feature_expansion_v3.py)

Because every training row of $H$ is zero or one-hot, $H^TH=\operatorname{diag}(n_a)$. The extension rule has a simple exact interpretation:

\[
B_a=\frac{\sum_{i:h_i=e_a}(y_i-f_0(x_i))}{n_a+\lambda}.
\]

If those $n_a>0$ training targets all equal $e_a$, with mean old score $\mu_a$, then on a newly triggered input,

\[
f_3(x)-e_a=[f_0(x)-\mu_a]+\frac{\lambda}{n_a+\lambda}(\mu_a-e_a).
\]

The correction cancels a shrunken **average** old response, not its input-dependent response. Even a correctly firing trigger need not produce exactly the intended one-hot scores. Trigger mistakes and parent-score variation are distinct failure modes. This identity does not retrospectively assign V3's errors to one cause; the retained next-use observation is 19/32 after a 64/64 future panel. [V3 next use](results/chain-feature-v3/NEXT_USE.json)

The guarantee is structural on the explicitly defined zero-trigger domain, not a semantic statement about every task humans regard as unrelated. If a patch changes behavior only on $R=\{x:g(x)=1\}$, any bounded loss $0\leq\ell\leq L$ satisfies

\[
\mathbb E[\ell(f_0)-\ell(f_{new})]
=\Pr(R)\,\mathbb E[\ell(f_0)-\ell(f_{new})\mid R].
\]

When $\Pr(R)=0$, the left side is zero and no conditional expectation is needed. If an intended region is $T$, possible degradation outside it is at most $L\Pr(R\setminus T)$. Without a bound on false triggers that term is unknown; literal phrase matching alone supplies none for unrestricted language.

## 4. Exact V4 patch, with dimensions and integer proof

Separate linear weights from bias: $\phi(x)\in\mathbb R^{1\times d}$, $W\in\mathbb R^{d\times m}$, $b\in\mathbb R^{1\times m}$. Let $h(x)\in\{0,e_1,\ldots,e_m\}$ and $g(x)=\sum_a h_a(x)\in\{0,1\}$. The expanded row and coefficient blocks are

\[
\psi=(\phi,g\phi,h,g),\quad
V=\begin{pmatrix}W\\-W\\I_m\\-b\end{pmatrix},\quad
f_4=\psi V+b=(1-g)(\phi W+b)+h.
\]

The width is $2d+m+1$; for $d=64,m=8$, it is 137. The final block $-b$ is a row of feature coefficients while the separate affine bias remains $b$. In native row-major storage these are the horizontal blocks of each output row, the transpose of this row-feature convention. Calling $W$ the entire affine parameter matrix including bias would double-count bias and make the dimensions wrong.

Let $G=Sg$, $H_a=Sh_a$, with the gated feature block equal to the **same old feature integer** $F_j$ when $g=1$, and zero otherwise. For action row $a$, the Q48 accumulator is

\[
A_a=SB_a+\sum_jF_jW_{aj}-\sum_jgF_jW_{aj}+SH_a-GB_a.
\]

If $g=0$, it equals the old accumulator. If $g=1$, it equals $SH_a$, so native division returns exactly $H_a$. For value/uncertainty rows the identity block is zero, hence their active scores are exactly zero. The native threshold is nonnegative, so active uncertainty zero means `abstain=false`; this is an intentional output choice, not learned calibration or evidence that abstention is unnecessary in a different application.

The proof requires the encoder to enforce the relation among $\phi,g\phi,h,g$. Shape and individual range checks alone cannot establish that relation for an arbitrary caller-supplied vector. Required head/batch bindings must also pass. For width $D\leq4096$, valid feature/parameter magnitudes give every partial accumulator absolute value at most $(8+64D)S^2<2^{67}$, well inside i128. Negating valid coefficients and biases is safe; $S$ for identity coefficients is within the allowed range. The original and lifted heads can nevertheless reject some feature-box inputs on the output range or uncertainty checks. Score equality on $g=0$ is not a promise that the old head succeeds on every bounded feature vector.

Equal score/value/uncertainty/abstention fields do **not** mean equal entire native result objects: encoder identity, generation, head identity, and action digest may change. V4's frozen controls report 128 old/lifted score equalities, 32 zero-gate equalities, and 96 exact one-gate outputs. They are finite native confirmations of the proved identity, not empirical evidence about all language. [V4 native controls](results/exact-v4-preparation/NATIVE_CONTROLS.json)

### Antichain reduction is not monotone in the exclusive activation domain

Removing proper subphrases makes each action's raw matching set $M'_a$ a subset of $M_a$. But the exclusive region is $E_a=M_a\setminus\bigcup_{b\ne a}M_b$. It need not shrink: removing a competing action's generic phrase can turn an ambiguous old input into a unique new match. It can also shrink when the only matching phrase of action $a$ is removed. The protocol's statement that **trigger tables** shrink is correct; a stronger claim that the set of all gated inputs shrinks would be false. The tiny check includes this counterexample. No outcome in the frozen V4 evaluation is changed by this observation.

## 5. Other claims and statistical scope

| Claim in the existing theory | Review qualification |
| --- | --- |
| Sum of omitted additive heads bounds score drift | Correct by the triangle inequality, for the declared additive graph and valid head bounds. The retained margin must be strictly larger than twice the bound. Computing omitted outputs to obtain the bound defeats the claimed omission. |
| Fixed linear Cell compositions stay linear | Correct for fixed affine composition/aggregation without input-dependent nonlinear routing. The XOR example correctly demonstrates that conditional routing enlarges the function class. |
| Fixed-representation information lower bound | Requires $\mathbb E\|Y\|_2^2<\infty$. For vector $Y$, write the first term as $\mathbb E\,\operatorname{tr}\operatorname{Cov}(Y\mid\phi(X))$, or $\mathbb E\|Y-\mathbb E[Y\mid\phi(X)]\|_2^2$; “variance” alone can denote a matrix. |
| Statistics/row payload crossover | The stated algebra is correct for the hypothetical 16-byte packed symmetric moments and 8-byte feature/target encoding, excluding common metadata and the implicit constant bias. Native storage uses a full Gram matrix; serialization, IDs, transfer topology, and retransmission need actual accounting. |
| Balanced source aggregation has logarithmic depth | Correct; it still has $K-1$ merge edges for $K$ leaves. It gives no logarithmic total-byte claim, especially with growing identity lists. |
| RLS and batch-ridge complexity | Correct dense arithmetic orders for the specified fixed representation. They exclude feature acquisition, source verification, communication, quantization, and task evaluation; they do not imply superiority over every BP method. |

The one-sided bound for independent identically distributed cluster gains $D_i\in[-b,b]$, with a candidate frozen before those clusters, is correct:

\[
\mathbb E D\geq\overline D-b\sqrt{2\log(1/\delta)/n}
\quad\text{with probability at least }1-\delta.
\]

Section 4 of the earlier theory uses four future-template clusters: this matches V1. V2–V4 declare **eight** future templates and four next-use templates. At $b=1,\delta=0.05$, the penalty is about 1.22387 for four clusters and 0.86541 for eight. The V4 direct patch's observed future accuracy difference is $54/64=0.84375$, still below the latter penalty even if one provisionally imposed iid sampling; the illustrative lower bound is about $-0.02166$. Costs and multiple comparisons can require a larger or differently allocated penalty. The actual operator-authored templates do not establish the population/iid assumptions, so neither number is an empirical confidence certificate. [V4 selection](results/chain-exact-v4-direct_patch/SELECTION.json)

V4 used knowledge of V3's observed failure to choose a new rule and new evaluation contexts. Not adding old held-out *labels* to the regression inputs does not make the research sequence independent of prior evaluation. Such development is legitimate when retained and described; its final broad claim needs fresh, evaluator-controlled tasks or a valid prospective adaptive procedure. A summable conditional error budget, the graph objective, representation transport, and dense-versus-factored patch growth are developed separately in [Circuit organization theory](CIRCUIT_ORGANIZATION_THEORY.md).

The existing finite-record impossibility argument is sound for unrestricted unseen labels under ordinary correctness loss: two worlds can agree on every observation yet prefer opposite changed decisions at an unseen input. Native exactness on a declared domain and distributional average guarantees under explicit assumptions are compatible with this limit. Source authenticity, permission, current-head switching, useful-work settlement, and foundation-level representation learning remain separate obligations; no algebraic identity in this review grants them.
