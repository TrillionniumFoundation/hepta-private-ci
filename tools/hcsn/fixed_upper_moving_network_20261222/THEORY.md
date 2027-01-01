# Shared-clock moving-boundary network with direct boundary targets

## Fixed dependencies and the new parameterization

This package composes the qualified [moving-phase operator](../fixed_upper_moving_phase_20261222/moving.py) and [margin/Risk geometry](../fixed_upper_geometry_20261222/geometry.py). Those files and the scalar field implementation are unchanged. The new [direct target operator](direct_target.py) holds \((u,b_*)\), rather than \((u,K)\), on each macro interval. Its actual state is \(Z=(x,v,b)\).

For the fixed positive compatible cost box, the decreasing cost map defines

\[
b_{\rm lo}=\beta(K_{\rm hi}),\quad b_{\rm hi}=\beta(K_{\rm lo}),\quad
\mathcal B=[b_{\rm lo},b_{\rm hi}].
\]

The fixed box is constructed once. A direct step receives \(b_*\in\mathcal B\) and records \(K_H(b_*)\) and \(K_H'(b_*)\) by analytic field evaluation. It does not solve \(\beta(K)\). The second control cotangent is the target-boundary cotangent itself.

This is a different network parameterization from cost sigmoid:

\[
b_{\rm lo}+(b_{\rm hi}-b_{\rm lo})\sigma(z)
\ne
\beta\!\left(K_{\rm lo}+(K_{\rm hi}-K_{\rm lo})\sigma(z)\right)
\]

in general. Since \(K_H'<0\), increasing the new boundary logit lowers its semantic compatible cost. The same weights need not define the same network under the two parameterizations. This decision preceded any fitting of this network; only synthetic qualification has run.

At an identical held target, the direct and cost-based cell maps coincide. The cost reference supplies the separate chain check

\[
\bar K=\bar b_*\,\beta'(K),\qquad
\bar b_*=\bar K\,K_H'(b_*).
\]

That slope is evaluated at the target. Channel shape derivatives during evolution are evaluated at the actual stage boundary, which can be different.

## State, messages, and the shared clock

Layer \(\ell\) has \(n_\ell\) cells and fixed physical cell configuration. All layers use the same macro interval and cell integrator. The message is

\[
M(x,v,b)=(x-b,\ p(x;b)).
\]

Flattening uses cell-major order, margin then Risk. The state retains \(v\), but messages do not transmit it directly. The coordinate geometry concerns \((x,b)\); it does not make all three state coordinates observable from one message.

At macro time \(n\), read all old layer states and external input first:

\[
m_n^1=a_n,\qquad
m_n^\ell=\operatorname{vec}M(Z_n^{\ell-1})\quad(\ell>1).
\]

Compute every held control before advancing any cell:

\[
u_n^\ell=U^\ell m_n^\ell+d^\ell,\quad
z_n^\ell=V^\ell m_n^\ell+e^\ell,\quad
b_{*,n}^\ell=b_{\rm lo}+(b_{\rm hi}-b_{\rm lo})\sigma(z_n^\ell).
\]

The trainable arrays are U, V, bias, and offset; physical parameters and the boundary box are fixed. The sigmoid uses stable positive/negative branches. After the complete control pass,

\[
Z_{n+1}^\ell=F_\Delta(Z_n^\ell,u_n^\ell,b_{*,n}^\ell)
\]

is evaluated per cell. Upper layers never consume a newly computed lower endpoint from this same macro interval.

The top endpoint margin/Risk is the network output. Traces additionally store every layer's initial and subsequent full state, all cell observations \((\mathrm{Call},\mathrm{Risk},x-b,b)\), held controls, old messages, and complete RK4 records.

For fixed initial states, the first top endpoint of a two-layer network is independent of bottom-layer parameters and current external input. Its old bottom-state cotangent can still be nonzero. Bottom parameters affect later top endpoints through the stored state history. If an external initializer depends on weights, that initializer would need its own derivative; the present statement conditions on the explicit initial state.

## Exact boundary and numerical phase evolution

Within a held-control macro interval,

\[
q(t)=e^{-\lambda_b t},\quad
\alpha(t)=-\operatorname{expm1}(-\lambda_b t),\quad
b(t)=b_0+\alpha(t)(b_*-b_0).
\]

Every RK4 stage uses absolute macro time, including later substeps. Convexity preserves \(\mathcal B\). The \(x/v\) equations and their actual-boundary channels remain

\[
\dot x=u-\kappa x-Ac(x;b)-Bp(x;b)-v,\qquad
\dot v=\epsilon(x-\gamma v).
\]

The phase variables use the same finite RK4 map as the frozen moving operator. Only control-to-target inversion is removed. Actual semantic cost \(K_H(b(t))\) can differ from target semantic cost \(K_H(b_*)\).

Only the boundary time evolution is analytic. Closed-form scalar spatial fields do not make the coupled \(x/v\) time evolution an exact ODE solution.

## Full discrete VJP and the correct time index

At fixed physical coordinates,

\[
D_ZM=
\begin{pmatrix}1&0&-1\\ p_x&0&p_b\end{pmatrix}.
\]

If Risk is represented in margin coordinates as \(r(m,b)\), then \(p_x=r_m\) and \(p_b=r_b-r_m\). Qualification compares this conversion with the actual-boundary observation Jacobian.

The direct cell reverse differentiates every RK4 stage and exact boundary evaluation. With \(f_b=-Ac_b-Bp_b\), it accumulates

\[
\bar b_0=q(\Delta)\bar b_+
+\sum_jq(t_j)f_{b,j}\bar k_{j,x},\qquad
\bar b_*=\alpha(\Delta)\bar b_+
+\sum_j\alpha(t_j)f_{b,j}\bar k_{j,x}.
\]

The stage cotangents include all RK4 weights and reverse dependencies. The second returned control cotangent is \(\bar b_*\), without a \(\beta'\) factor.

For returned control cotangents \(g_u,g_b\), define

\[
g_z=g_b\odot(b_{\rm hi}-b_{\rm lo})\sigma(z)[1-\sigma(z)].
\]

Then

\[
\begin{aligned}
\bar U^\ell&\mathrel{+}=g_u(m_n^\ell)^\top,&
\bar d^\ell&\mathrel{+}=g_u,\\
\bar V^\ell&\mathrel{+}=g_z(m_n^\ell)^\top,&
\bar e^\ell&\mathrel{+}=g_z,\\
\bar m_n^\ell&=(U^\ell)^\top g_u+(V^\ell)^\top g_z.
\end{aligned}
\]

For upper layers, the message contribution goes to the old lower state:

\[
\bar Z_n^{\ell-1}\mathrel{+}=
(D_ZM(Z_n^{\ell-1}))^\top
\operatorname{unvec}(\bar m_n^\ell).
\]

It never goes to \(\bar Z_{n+1}^{\ell-1}\). The implementation keeps before_bar and after_bar separate. Reversing time passes the complete old-state cotangent into the preceding macro step. The output cotangent enters the top observation Jacobian, and parameter contributions sum across time.

No body dependency is detached, and no surrogate hard-threshold derivative is introduced. This is the derivative of the declared real-arithmetic discrete map evaluated in binary64, not the derivative of floating-point rounding, an exact continuous adjoint, or a universal floating-point theorem.

## Immutable configuration-bound traces

Saved arrays use immutable byte-backed storage, including parameter snapshots, old messages, observations, and stage arrays. Cell and network records carry configuration signatures; network records also bind their parameter arrays. Pullbacks reject changed configuration or parameter identities.

Changing caller-owned input or parameter containers after a run does not alter the saved trajectory. Streaming single steps and splitting a sequence into chunks preserve the defined state transition. Chunked reverse passes compose through all three state coordinates, not just through emitted messages.

These are ordinary reference-trace integrity checks, not a security claim against deliberate construction of forged Python objects.

## Conditional global boundedness of a finite cascade

Assume uniformly bounded external input, fixed finite weights and biases, finite initial states with \(b\in\mathcal B\), and the qualified scalar channel assumptions. The sigmoid and exact relaxation keep all boundaries in \(\mathcal B\). The endpoint extension gives \(0\le c,p\le1\).

Use the exact stage decomposition and \(G,Q_j\) matrices in [moving-phase THEORY §7](../fixed_upper_moving_phase_20261222/THEORY.md). For a Schur-stable linear RK4 part \(G=R_4(hA_0)\), choose \(P\succ0\) with \(q=\|G\|_P<1\). Write

\[
S=\sum_j\|Q_je_1\|_P,\qquad D=U_{\max}+A+B.
\]

Each substep satisfies

\[
\|w_{k+1}\|_P\le q\|w_k\|_P+DS.
\]

Consequently \(\max(\|w_0\|_P,DS/(1-q))\) bounds all substep endpoints. Internal RK stage positions need not lie inside that same ellipse. They are finite affine combinations of the bounded substep start and bounded stage forcing, so separate stage bounds exist; the global endpoint extension keeps channel forcing bounded even outside the endpoint ellipse. The forcing estimate uses channel values; it does not contract differences of nonlinear trajectories.

Given a lower-layer componentwise message bound \(M\),

\[
|u^\ell|\le |U^\ell|M+|d^\ell|.
\]

A cell radius \(R_j\) in the P norm yields

\[
|x_j|\le\sqrt{(P^{-1})_{11}}R_j,\quad
|v_j|\le\sqrt{(P^{-1})_{22}}R_j,\quad
|x_j-b_j|\le\sqrt{(P^{-1})_{11}}R_j+\max_{b\in\mathcal B}|b|.
\]

Together with \(|p_j|\le1\), this supplies the next message bound. Induction proves a finite global bound for every fixed finite-depth feedforward cascade. The boundedness method records this conservative induction.

The constructor numerically checks strict Schur and weighted-norm margins for its declared linear step. Defaults use \(P=\operatorname{diag}(\epsilon,1)\), matching the qualified damped-rotation bound. The theorem is conditional on the exact real-arithmetic stability condition; saved binary64 calculations qualify the selected configuration.

The matrix G and its spectral radius refer to the damped linear decomposition A0, not the actual nonlinear cell or network Jacobian. Regenerative channel feedback and Hopf behavior are not excluded by this decomposition bound.

The bound is not uniform over unbounded depth or arbitrarily growing learned weights. It does not apply to arbitrary instantaneous self-feedback or arbitrary explicit step sizes. State boundedness does not imply gradient contraction or well-conditioned long-horizon learning.

The one-step state Jacobian is block lower bidiagonal. Its diagonal contains the independent frozen-control cell Jacobians, and its subdiagonal contains message/control derivatives. Its eigenvalues are the union of diagonal spectra. At a consistent fixed point under constant input, diagonal multipliers strictly inside the unit disk imply local discrete stability. This does not assert that all operating states or oscillators satisfy that condition, or rule out nonnormal transient amplification.

## Actual deterministic qualification and limits

[QUALIFICATION.json](QUALIFICATION.json) and [QUALIFICATION.npz](QUALIFICATION.npz) retain exact source identities, configuration, all coordinate descriptors and finite differences, oracle comparisons, layer states/CallRisk observations, controls, and RK4 stages. [The qualifier](qualify.py) used two layers, two cells per layer, input dimension two, and four macro steps. It read no dataset and performed no learning update.

The first recorded qualification passed:

| Check | Observed result |
|---|---:|
| Direct target, all three state and two control coordinates | maximum scaled FD error \(4.0291\times10^{-11}\) |
| Network: 32 trainable, 8 input, and 12 initial-state coordinates | maximum scaled errors \(2.7825\times10^{-10}\), \(5.1844\times10^{-10}\), at two widths |
| Three same-target cost-oracle cases | forward stages and endpoint observations bitwise equal |
| First top output: bottom parameters and external input | exactly zero gradients |
| Later top output: bottom parameter gradient | nonzero, maximum \(0.0105703559575\) |
| First top output: old lower-state gradient | nonzero, maximum \(0.0190364158880\) |
| Streaming and two-chunk forward | states and outputs bitwise equal |
| Chunk-composed reverse | maximum scaled difference \(1.9563\times10^{-17}\) |
| Direct network forward, 16 cell macro steps | zero cost inverses |
| Saved direct pullbacks | zero cost inverses |
| Fixed box construction | four cost inverses, counted separately |
| Immutable saved arrays examined | 332 |

The old cost oracle used two setup inverses and three step inverses. These are verification costs, not direct network execution. Removing step inversions does not eliminate scalar field evaluations or initialization work.

The qualification took about one second on the recorded ROG environment. This is correctness evidence, not a training-speed or efficiency benchmark. No end-to-end fitted model, multimodal task, energy comparison, or SNN/Transformer advantage has been established here.

The financial-inspired scalar fields, phase states, and relaxed boundaries define a new mathematical construction. They do not establish biological spike/reset/refractory behavior. The package supplies a concrete differentiable network and its verified finite reference; task usefulness and scaling remain separate experiments.
