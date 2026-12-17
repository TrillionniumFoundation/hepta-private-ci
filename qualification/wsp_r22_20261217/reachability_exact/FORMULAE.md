# Captured-head reachability with rational outward bounds

## Declared model and relation to the actual artifact

The source adapter is `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`.
The pinned original model implements `base(x) + B(Ax)`, with four edited rows
in `scorer.1` and one edited output row in `scorer.3`. The original profile
measures distances between **merged F32 matrices**. These are different
arithmetic paths. This analysis uses the original merged parent words to
define a real-valued surrogate; it does not silently identify those paths.

For each of four already used training states, the seven cached post-LayerNorm
vectors are $x_j\in\mathbb R^{768}$. Let $P\in\mathbb R^{4\times768}$ be the
recovered, originally captured parent first four merged rows, and let $b$ be
their original bias. The first four hidden coordinates are

$$h_j(D)_{1:4}=G(Px_j+b+Dx_j),\qquad G(t)=t\Phi(t).$$

The other 764 coordinates are fixed original cached F32 constants. With parent
merged output row $p$, the surrogate logit is

$$y_j(D,e)=(p+e)^T h_j(D).$$

Bias differences cancel between classes. All finite F32 words in this
definition are converted to their exact dyadic rational values. The output
row is reconstructed by one F32 multiply and one F32 add per coordinate and
must match the independent original capture SHA before analysis.

The edit family permits arbitrary real $D,e$ within the original necessary
Frobenius bounds. It relaxes the rank-two/rank-one factor structure and the
cross-layer budget coupling. Exclusion in this larger family implies exclusion
in any contained family **for this real surrogate**. It does not exclude
changes caused by unmerged floating-point arithmetic, different representations,
different edited rows, different examples, or changed input/bias values.

## Necessary radii from the actual profile

Let $D_1,D_3,D_A$ denote the exact squared parent norms, and $N_A$ the squared
source ACT distance. The stored integers use a common scale $2^{298}$.
The original layer and global limits give

$$\|D\|_F^2\le D_1/200^2,\quad \|e\|_2^2\le D_3/200^2,$$

$$\|D\|_F^2+\|e\|_2^2+N_A\le(D_1+D_3+D_A)/400^2.$$

With ACT fixed, set $R=(D_1+D_3+D_A)/400^2-N_A$ and use
$r_1^2=\min(D_1/200^2,R)$ and $r_3^2=\min(D_3/200^2,R)$.
The second declared scenario removes the ACT consumption term. This enlarges
the necessary region to include any allowable ACT distance, while leaving the
PRICE surrogate definition unchanged. It makes no claim that the ACT output
is fixed: the real graph sends PRICE confidence into ACT even with ACT weights
unchanged.

## Shared perturbation bound

The global constants $L=5/4$ and $M=1$ satisfy

$$|G'(t)|\le L,\qquad |G''(t)|\le M.$$

For the first inequality, $G'(t)=\Phi(t)+t\phi(t)$ and
$\max_t |t|\phi(t)=1/\sqrt{2\pi e}<1/4$, using $\pi>3$ and $e>8/3$.
Thus $-1/4<G'(t)<5/4$. For the second,
$G''(t)=(2-t^2)\phi(t)$; for $r=t^2\ge0$,
$|2-r|e^{-r/2}\le2$, so $|G''(t)|\le2/\sqrt{2\pi}<1$.

Write $a_j=Px_j+b$ and
$s_j(D)=G(a_j+Dx_j)-G(a_j)$. The triangle bound is

$$\|s_j(D)-s_k(D)\|_2\le Lr_1(\|x_j\|_2+\|x_k\|_2)=T_{jk}^{\rm triangle}.$$

To exploit the same $D$ at both inputs, split the difference first in its
perturbation argument and then in its unperturbed argument. The fundamental
theorem of calculus and the derivative Lipschitz bound give

$$\|s_j(D)-s_k(D)\|_2\le r_1\left[L\|x_j-x_k\|_2+
M\|P(x_j-x_k)\|_\infty\min(\|x_j\|_2,\|x_k\|_2)\right]
=T_{jk}^{\rm shared}.$$

The minimum is valid because either input may be used for the second term.
Use $T_{jk}=\min(T_{jk}^{\rm triangle},T_{jk}^{\rm shared})$.
With $d h^0_{jk}=h_j(0)-h_k(0)$ and $q=\|p_{1:4}\|_2$,

$$|(y_j-y_k)-p^T d h^0_{jk}|
\le r_3\|d h^0_{jk}\|_2+(q+r_3)T_{jk}.$$

The $r_3 T_{jk}$ term is retained: omitting it would discard the interaction
between the hidden-layer and output-layer edits. A strictly positive lower
bound for the saved winner's margin against each rival proves that the winner
is invariant throughout the declared real surrogate family.

## Outward evaluation without an unproved libm tolerance

All dot products, squared norms and decisive comparisons use `Fraction`.
For rational $q\ge0$, the lower square-root endpoint on grid $2^{-128}$ is

$$\ell=2^{-128}\left\lfloor\sqrt{\lfloor 2^{256}q\rfloor}\right\rfloor.$$

The upper endpoint is either $\ell$ when $\ell^2=q$, or $\ell+2^{-128}$.
Integer arithmetic verifies both endpoint inequalities.

Machin's identity
$\pi=16\arctan(1/5)-4\arctan(1/239)$ is evaluated with alternating rational
intervals using 64 and 16 terms. It encloses $1/\sqrt{2\pi}$, and for exact
rational $x$ we use

$$G(x)=\frac{x}{2}+\frac{x^2}{\sqrt{2\pi}}
\sum_{n=0}^{\infty}\frac{(-x^2/2)^n}{n!(2n+1)}.$$

Once $n+1\ge x^2/2$, the following magnitudes decrease. The alternating
remainder lies between zero and the next signed term. The implementation
requires that next magnitude be at most $2^{-110}$, caps $|x|$ at 16 and the
series at 2048 terms, and aborts on a violation. It then rounds both endpoints
outward to the $2^{-128}$ rational grid. All actual arguments were within the
frozen domain. Independent 160-decimal `mpmath` checks are qualification
diagnostics; neither `mpmath` nor an assumed `erf` tolerance enters the proof.

## Why a merged-weight budget alone cannot certify the actual factor execution

The qualification includes the F32 input $x=1+2^{-23}$ and two factorizations

$$B=[1,-1],\quad A_0=[1,0]^T,\quad
A_1=[2^{24},2^{24}-1]^T.$$

Both exact real products and both explicitly evaluated F32 merged products
equal 1. Their effective-matrix distance is exactly zero. Nevertheless,
separate F32 evaluation of $B(A_0x)$ returns $1+2^{-23}$ while $B(A_1x)$
returns 2. Every operand and result is finite.

This is also an invertible gauge transformation: take
$S=\begin{bmatrix}K&K-1\\K-1&K\end{bmatrix}$ with $K=2^{24}$.
Then $SA_0=A_1$, $BS=B$, and $\det S=2K-1\ne0$.
No finite real-matrix distance by itself controls this effect. A physical
execution claim therefore needs a specified reduction/rounding path and
factor magnitude or gauge restrictions, or direct interval propagation of
the deployed factors. The witness is constructed and is not an edit to the
Hepta checkpoint.

## Provenance

The prior floating diagnostic and source are in
[CI 7038148](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/703814825165f50f01dff1cdce25e4a1a0a9c5e0/qualification/wsp_r21_20261214/checkpoint/profile_reachability).
`PROTOCOL.json` pins all actual original inputs. `RUN_INTENT.json` binds this
implementation and its arithmetic qualification before the one recorded
analysis. `RESULT.json` retains all 84 pairs in both scenarios, including
the weaker triangle bounds that fail to exclude some changes.
