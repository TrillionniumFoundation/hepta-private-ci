# A five-action HIA policy for the eight-block portfolio

The [two-stage model](../control.md) has 165 ways to distribute eight equal blocks. For **every** phase and posterior probability, five count vectors suffice to solve its second stage. The reduction is exact before arithmetic quantization. The [HIA program](posterior.hepta) computes the four posterior gains, applies a rounding margin, and returns one of those vectors. The [host](posterior.py) computes phase features and supplies a posterior probability. The archived [native measurements](posterior.json) cover the specified model and the pinned research compiler.

## Action reduction

Write $n$ for nonnegative integer counts summing to eight, $w=n-2\mathbf1$, $k=(1,-1,2,-2)^\top w$, $u=\|w\|^2/64$ and $d=1/(8\sqrt{20})$. Let $p$ be the posterior probability of a positive covariance sign. At observed phase $x$ the conditional moment to minimize is

$$
e^u H(kd),\quad H(z)=pD(x-z)+(1-p)D(x+z),\qquad
D(x)=1.08-A\cos x+B\cos(2x),
$$

where $A=.8e^{-1/4}$ and $B=.08e^{-1}$. The equal allocation gives $H(0)$.

| $k$ | Count vector in text, audio, image, video order | $u$ | Return code |
|---:|---|---:|---:|
| 0 | 2, 2, 2, 2 | 0 | 2222 |
| 4 | 2, 2, 3, 1 | 1/32 | 2231 |
| −4 | 2, 2, 1, 3 | 1/32 | 2213 |
| 6 | 3, 1, 3, 1 | 1/16 | 3131 |
| −6 | 1, 3, 1, 3 | 1/16 | 1313 |

**Proof.** First, $H>.47$, $|H''|<.75$ and $|(\log H)'|<.75$. The first two follow from $D\ge(1-\epsilon e^{-1/4})^2$ with $\epsilon=.4$ and $A+4B<.75$. For the log derivative write $t=\cos x$. If $t<0$ use $D>1.05$ and $|D'|<.75$. If $t\ge0$ then

$$
\frac{|D'|}{D}\le\frac{.624\sqrt{1-t^2}}{1.05-.624t}
\le\frac{.624}{\sqrt{1.05^2-.624^2}}<.75.
$$

Convex combination preserves this derivative bound. By reflection it suffices to treat $k\ge0$. Cauchy–Schwarz gives $\|w\|^2\ge k^2/10$. Moreover $\|w\|^2$ is even since $\sum w_i=0$. This proves minimum cost for the three displayed nonnegative exposures.

- For $k=1,2,3$ the cost $u\ge1/32$ equals or exceeds the cost at 4. If $e^u H(kd)\ge H(0)$, keep equal counts. Otherwise $H(kd)-H(0)<-.47(1-e^{-1/32})<-.014$. For $z=kd$, the difference of the two successive secant slopes over $[0,z]$ and $[z,4d]$ is bounded above by $.75(4d)/2$, by averaging the derivative bound on $H'$. The first slope is below $-.014/(3d)$, forcing the second to be negative. Hence $k=4$ improves this action.
- For $k=5$, $u\ge4/64$ and $u-2/64>.75d$, so the log derivative bound favors 4. For $k=7,8$ the even lower bounds on $\|w\|^2$ are 6 and 8. Thus $u-4/64>.75(k-6)d$ and 6 improves both.
- For $k\ge9$, $k^2/640-4/64>.75(k-6)d$ at 9 and the left side grows faster. Again 6 is better.

These cases exhaust the menu. Restricting to five actions requires matching the model, especially the common shock law, exchangeable block cost, horizon, payoff and availability of all four heads. Pruning under an arbitrary head mask could delete its feasible optimum.

## Interface and error budget

The six signed 64-bit arguments are the funded block count (exactly eight), quantized posterior and the four unweighted gains $D(x)-e^{u_k}D(x-kd)$ in order $4,-4,6,-6$. All except the count have scale $S=2^{28}$. For the alternate sign the gains swap within each pair. The host reserves delivery costs and admits the model before invocation. It must fail closed on a missing head or stale phase. The example expects a prevalidated phase in $[-\pi,\pi]$ and probability in $[0,1]$. This is a separate floating-model interface from the bounded Q32 recursive utility profile.

The kernel rejects invalid arguments with −1 and replaces out-of-range operands by safe zeros before checked arithmetic. The posterior integer $P$ lies in $[0,S]$ and the gain integers in $[-4S,4S]$. For each alternative it computes $P G_k+(S-P)G_{-k}$, whose absolute value is at most $4S^2=2^{58}$. It keeps the largest result only if it strictly exceeds $10S$, falling back to equal counts otherwise.

Suppose the received probability and each gain differ from the intended real inputs by at most $1/S$, including host evaluation and rounding. The four true gains have magnitude less than 4. Each weighted gain then differs from truth by at most $9/S$, by adding $1/S$ for gain errors and $8/S$ for the posterior. Thus any chosen transfer improves the true posterior conditional moment. The regret relative to the full optimum is at most $20/S$ in the unnormalized moment, including fallback. Since every moment is at least $.36$, the ex ante certainty equivalent loss under the specified prior is at most $20/(.72S)<1.04\times10^{-7}$. The bound is relative to the true posterior only if its estimation error also fits the budget. Host floating-point library errors and model calibration are separate empirical obligations.

## Reproduction

Run in this directory with the same Hepta compiler tree as [native.py](native.py), NumPy, Python 3.10+ and an x86-64 Linux linker.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B posterior.py /path/to/Hepta
~~~

The program checks the 65 compiler source objects against the V7 manifest, requires direct native code, and compares assembly bytes to the source generator. A 2,301-byte machine text section passed 78 interpreted edge checks, 12,005 integer boundary checks and 8,192 randomized integer comparisons. Seven malformed host inputs were rejected. For 1,025 phases and 65 probabilities we separately enumerated 165 count vectors, evaluating moments by Gaussian mean and variance. All five actions occurred and the largest observed conditional moment gap was zero on these inputs. This grid does not establish a zero quantization gap elsewhere. At phase 1.2 the native counts change from $(1,3,1,3)$ to $(2,2,2,2)$ to $(3,1,3,1)$ as $p$ moves through $0,.5,1$.
