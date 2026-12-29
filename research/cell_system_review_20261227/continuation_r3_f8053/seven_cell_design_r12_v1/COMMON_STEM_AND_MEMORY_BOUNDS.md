# Common stem, persistent memory, and compositional stability

This note derives design conditions, rather than asserting that the production circuit already satisfies them. The concrete numerical input is the fixed continuous two-layer HCSN analysis published in `5730b47bc2a876d3a8592cfd3639712e2ba4b3e3`. The native Q40 qualification and independent continuous-endpoint results are published through `6f3fcda027cc4f8c5ee0e7d57b53cdac2c7501d6`. Their scope is unchanged.

## 1. A cell needs more than one kind of state

Write a cell state as `(z, e, m, theta, v)`: transient inference state `z`; eligibility state `e`; persistent episodic or semantic memory `m`; adopted parameters `theta`; and version/lineage/recovery state `v`. These variables have different update and durability rules. An inference reset can clear `z` without deleting `m` or reverting `theta`. A retained journal identifies an earlier computation; it does not by itself supply a memory readout to the next inference. A parameter candidate becomes part of `theta` only at the existing adoption boundary.

This partition is compatible with a common lifecycle and heterogeneous kernels. It does not require a new process, writer, or scheduler for every variable or functional family.

## 2. Conditional forgetting and persistent memory are compatible

Fix adopted parameters, an external input sequence, and one committed memory version `m`. Suppose a complete transient transition satisfies

\[
\|F(z,m,u)-F(z',m',u)\|_w
\le r\|z-z'\|_w+L\,d_M(m,m'),\qquad 0\le r<1.
\]

For unchanged memory versions `m,m'` and the same inputs, iteration gives

\[
\|z_t-z'_t\|_w
\le r^t\|z_0-z'_0\|_w+
L\frac{1-r^t}{1-r}d_M(m,m').
\]

**Proof.** Apply the one-step bound recursively. The input term is the finite geometric sum. No independence, learning optimality, or statistical generalization is used.

For `m=m'`, the transient state forgets its initial condition. For different memory versions, the limiting sensitivity bound need not vanish. Thus stable inference can coexist with a persistent memory read channel.

Conversely, the full read-only transition `(m,z) -> (m,F(z,m,u))` cannot be a uniform strict contraction in a fixed norm that gives nonzero weight to differences in `m`, over trajectories retaining two distinct memory values. A hypothetical factor `r<1` would force the full distance to zero, whereas the unchanged memory difference gives a fixed positive lower bound. The elementary example `m'=m`, `z'=z/2+m/4` has two distinct fixed points `(0,0)` and `(1,1/2)`.

This is why demanding contraction of all cell state is the wrong acceptance condition for MEM. Check transient stability conditional on a committed memory version; check persistence, read semantics, deletion, and downstream usefulness separately. The earlier HCSN fading-state theorem does not rule out long-lived information in stored memory or adopted weights.

## 3. A sufficient condition for a composed circuit

For one complete logical circuit transition, let `e_i` be the distance between corresponding transient states of cell `i`. Assume a componentwise nonnegative gain bound

\[
e^{+}\le M e + N d,
\]

where `d` measures differences in external inputs or committed context. The bound must include the complete readout, routing, and feedback map of this transition. A local kernel derivative alone is insufficient.

If there is a vector `w>0` and a scalar `r<1` such that `Mw <= r w`, the norm `|e|_w=max_i e_i/w_i` obeys

\[
|e^{+}|_w\le r|e|_w+|Nd|_w.
\]

**Proof.** `e_j <= w_j |e|_w`. Multiply by each nonnegative `M_ij`, sum, and use the assumed row inequality. Iteration gives the geometric input bound in Section 2. This argument is independent of the number of functional families; seven labels neither establish nor invalidate it.

For arbitrary switching among a declared set of transitions, the same proof works if one common positive `w` and one `r<1` satisfy every gain bound. Sparse asynchronous execution often leaves inactive coordinates unchanged, so a strict one-event bound may fail. In that setting the analysis must bind a complete update window, its scheduling assumptions and the corresponding product bound. No asynchronous or unbounded-delay guarantee is claimed here.

### Individual stability does not justify arbitrary rewiring

Let

\[
A=\begin{pmatrix}1/2&2\\0&1/2\end{pmatrix},\qquad
B=\begin{pmatrix}1/2&0\\2&1/2\end{pmatrix}.
\]

Each fixed linear map has spectral radius `1/2`. However,

\[
BA=\begin{pmatrix}1/4&1\\1&17/4\end{pmatrix},\qquad
BA\binom{1}{4}=\binom{17/4}{18}\ge4\binom{1}{4}.
\]

Nonnegativity implies `(BA)^n (1,4)^T >= 4^n(1,4)^T`. Alternating two individually stable maps can therefore be unstable. This is an exact mathematical counterexample, not an observed divergence of the bounded HCSN implementation. It shows why a proposed split/merge/rewire needs a composition condition or a separately justified switching rule.

## 4. Connection to the frozen HCSN cascade

The prior analysis gives the conservative one-event comparison

\[
\binom{e_0^{+}}{e_1^{+}}
\le
\begin{pmatrix}r_0&0\\r_0K&r_0\end{pmatrix}
\binom{e_0}{e_1},\qquad r_0=40/41.
\]

For `K>0`, take `w=(1,80K)`. The two row ratios are `40/41` and `81/82`; therefore `max(e_0,e_1/(80K))` contracts by at most `81/82`. This is exactly the earlier weighted norm, with its constants re-expressed as a composition inequality. The checker consumes the original rational `K`, `K1`, `R0` and weight, rather than rounding their displayed decimals.

This bound applies to the fixed continuous model, fixed weights, common external events and its declared feedforward inter-layer coupling. It is not an estimate of optimal memory lifetime or a measurement of a biological circuit.

## 5. Finite precision gives a different conclusion

If, additionally, a machine transition has a proved one-transition error at most `delta` in the same weighted norm relative to this continuous map, two machine trajectories with the same context satisfy

\[
e_t\le r^t e_0+2\delta\frac{1-r^t}{1-r}.
\]

The bound follows by adding the two local approximation errors before applying the continuous Lipschitz inequality. At `r=81/82`, the asymptotic term is `164 delta`. This proves approach to an error neighborhood, not exact equality of machine states. A Q40 word size alone does not prove a one-transition `delta`: every truncation, nonlinear approximation, normalization, overflow guard and readout must be included. This note does not supply that missing native refinement bound.

## 6. Consequences for implementation and qualification

1. Preserve separate transient-state, persistent-memory and parameter-version identities in the existing owner contracts. A reset experiment must state which identities it resets.
2. Bind the adopted kernel, layout, numerical scale, input/output semantics, objective, state schema and exact epoch before evaluating role-specific claims.
3. Permit fast or slow plasticity independently of the PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN family. Eligibility duration, retention duration and update frequency are separate parameters.
4. For structural candidates, check the complete composed transition or a justified update window. Per-cell stability and a graph drawing are insufficient.
5. Measure preserved old-task performance and acquisition of new tasks separately. A stable numerical kernel, a durable artifact, and useful retained knowledge are different completed results.

`check_common_stem_bounds.py` performs exact rational checks on the frozen cascade constants and the two mathematical counterexamples. It runs no model, gradient, native entry, training, or production task. The general statements above are established by the stated proofs and assumptions, not by enumerating numerical examples.
