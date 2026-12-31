# Boxed continuous count and NDU weight program

This is a new source-frozen experiment. The earlier 316-check qualification and its two rejected directions remain unchanged. Source, protocol, an execution plan and an independently reviewed implementation are published before a scientific run.

## Fixed input and objectives

The only base data are the complete retained strict result
`research/hcsn_free_boundary_flow_20261230/cloud/colab_drift_weight/drift_weight.json`,
SHA256 `2ad37c5dd93cb7ca0f72f87280f3ca1840a4041339cbffdc72d481a98626f057`.
The fixed reset model has x=1/2, sigma=3/4, T=2, refractory time r=1/4 and K=8. The two bases are (a,b)=(0,0) and (-1/4,0), with calendar drift a+b t/T.

Each family retains all four old count-response targets, in the original order:
-1/100, +1/100, -1/40, +1/40.
It also has two new **synthetic count-payoff** NDU F targets: +1/1000 and +1/400.
Each readout and family has a separate zero-change control. There are twelve nonzero targets and four zero-change controls in total. No accepted count is filled in before execution.

The new payoff is Y=N/8 in [0,1]. It is not the repository's original speech or image payoff. With the eight retained event tails p_n and their a/b derivatives,

\[
M=\sum_{n=1}^8p_n,\quad S_2=\sum_{n=1}^8(2n-1)p_n,\quad
m=M/8,\quad v=(S_2-M^2)/64.
\]

The exact mathematical design parameters are
\(\lambda=1/10,\kappa=51/50,\varepsilon=1/200\), with

\[
F=m-\tfrac1{10}(\sqrt{1+v}-1),\qquad
\tfrac{51}{50}U+\tfrac1{200}\log\cosh U=F.
\]

These design fractions do not assert identity with the stored binary64 coefficients of an older checkpoint profile. The program computes v and its full derivatives, including the derivative of M squared; it uses the cumulative F_b terms, not a terminal-density derivative.

## Box solution and actual storage

For each readout, the midpoint gradient proposes the unique minimum-G-energy solution of a linear response under the full parameter box [-1/4,1/4]^2. Here

\[
G=\begin{pmatrix}2&1\\1&2/3\end{pmatrix},\qquad
\delta_0=dG^{-1}\widehat g/(\widehat g^TG^{-1}\widehat g).
\]

All equality solutions have the form delta_0+t(-g_b,g_a). Intersect this line with the actual increment box and project zero onto the resulting t interval. This preserves the response equality; coordinatewise clipping of an unconstrained proposal would not do so. The independent qualifier enumerates the interior solution and the four faces instead of duplicating the line-projection algorithm.

The nominal minimum is an optimization over real parameters for the midpoint gradient. It is not a claim of an integer-lattice optimum or of an exact nonlinear inverse. New parameters are rounded to signed Q32 with ties to even, and the complete 16-byte record is decoded again. All final gates use the **actual** increment.

For interval gradient components and a valid curvature upper bound c,

\[
B=\max|[g_a]\delta_a+[g_b]\delta_b-d|+\overline c\,\delta^TG\delta.
\]

The strict response condition is B<=abs(d)/4. The actual parameter box and entire target interval must also pass. Count targets use [0,8]; NDU F uses the valid conservative range [-1/80,1], since v<=1/4 and sqrt(1+v)-1<=v/2.

The retained count curvature is c_count=8 phi(1)/sigma squared. For Y=N/8, the reviewed NDU theorem gives

\[
c_F=\frac{21}{160}c_{\rm count}+\frac1{360}.
\]

For positive NDU F response d, the additional strict gain gate is

\[
\Delta U\ge\frac{40}{41}(d-B)>0.
\]

This avoids a numerical solve of the implicit U root while retaining the correct NDU variance penalty. A zero-change control has status `no_change`; its zero gain is not reported as positive improvement.

## Strict composition and independent controls

The program reuses the previous exact Q192 endpoint arithmetic and consumes already verified event-tail enclosures. Each family needs one new interval sqrt(1+v). It does not replay the base oracle, erfc, quadrature or a new nonzero-b forward model.

The qualifier separately recomposes the readouts using exact rational endpoint operations and Q256 integer square-root endpoints, verifies containment inside the program's intervals, and independently checks nominal box optimality by active-set enumeration. It decodes actual signed Q32 bytes and recomputes energy from all four Gram entries and linear residuals from all endpoint corners.

The two production interval square roots, two independent Q256 square roots, readout composition, all box/proposal/reference work and native operations are real work and are included in the measured section. Ordinary rational operations and Python integer internals are not individually counted. Source hashing/parsing and rejected-input work have their own observed counters. No NumPy, SciPy, mpmath or Torch import is required.

## Native execution and failure retention

The same fixed HIA ELF operates only on private synthetic buffers. Every accepted proposal performs apply, stale-expected rejection, extent15 rejection and rollback, with full uint64 returns and complete allocation bytes retained. A separate 33-byte wrapper control comes first. Total native calls are 1+4*A, where A is observed acceptance, with no native calls for rejected or zero-change proposals.

Actual post-write bytes are decoded and the response and NDU gates recomputed before restoration. Rollback is attempted in `finally`. Saved records survive ordinary Python exceptions; abrupt process termination can still prevent final serialization. The interface has synchronous exclusive-buffer semantics, not concurrent CAS, crash atomicity or production checkpoint adoption.

## Reproducibility and scope

`PROTOCOL.json` binds all scientific input bytes and the fixed target order before execution. The builder packages an explicit source list; the remote driver records actual Python/platform metadata, stdout/stderr, source identities and the complete result. Scientific failures are retained and do not authorize unrecorded parameter or threshold changes.

The intended provider order is HeptaRuntime Colab CPU, then Kaggle CPU when the first route cannot submit science, then a separately recorded configured-operator fallback. An uncertain request is inspected by its original identity rather than duplicated.

This qualification concerns deterministic drift edits at two fixed bases and the explicitly defined synthetic payoff. It does not measure edited-point values, original-task gains, learned representations, generalization, repeated arbitrary-base learning, or a training advantage over BP, SNNs, Transformers or state-space models. The finite-input and joint parameter-field theorems are separate mathematical extensions, not extra experiments folded into this count.
