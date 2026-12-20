# Diagonal Q12 temporal step and reset: mathematical contract

This contract specifies a bounded, diagonal state primitive for qualification.
It does not establish a GRU replacement, an optimizer, task utility, deployment, or a state owner.
Native execution evidence, compiler identity, and source/artifact manifests are separate records.

## 1. Domain, units, and transition

Let \(Q=4096\), with width \(1\le d\le1024\).
All \(a_j,b_j,H_j,U_j\) are signed integers represented by little-endian int16 bytes.
Require \(a_j\in[-4095,4095]\) and \(b_j,H_j,U_j\in[-4096,4096]\).
Parameters are fixed throughout any trajectory to which the following time-uniform bounds are applied.
Define \(\operatorname{clip}_M(v)=\max(-M,\min(M,v))\).
The step is, independently for every coordinate,
\[
H_{j,t}=\operatorname{clip}_Q\!\left(\left\lfloor
\frac{a_jH_{j,t-1}+b_jU_{j,t}+Q/2}{Q}\right\rfloor\right).
\]
The floor is mathematical floor, including negative arguments; half ties go toward positive infinity.
Reset returns the exact all-zero state after the same shape and value validation.
Every successful step or reset preserves \(H_j\in[-Q,Q]\).

## 2. Buffers and responsibility boundary

Source has exactly \(4d\) bytes: \(d\) coefficients \(a\), followed by \(d\) coefficients \(b\).
Output has exactly \(2d\) bytes and contains the new state.
Workspace has exactly \(16+4d\) bytes: u64-le mode, u64-le width, int16 old state, int16 input.
Mode 0 selects step; mode 1 selects reset; all other modes are rejected.
The host must supply valid buffers whose complete address ranges are pairwise non-overlapping.
Source and workspace bytes must remain stable for the entire call; concurrent mutation is outside this contract.
Output must not alias old-state/input storage: copy or swap the result only after a successful return.
This is explicit double buffering, not an in-place recurrent-state update.
All lengths, mode, width, and every coordinate range are checked before the first output store.
Consequently a declared shape/range rejection returns \(2^{32}-1\) without changing output.
A successful return is exactly \(2d\), the number of output bytes; workspace is not modified.
Reset still rejects invalid coefficients or inputs, although their values do not enter its zero result.
Non-overlap and stable ownership are host preconditions, not facts proved by the 16-byte header.
Epoch, cursor, parameter version, source identity, deadlines, persistence, and retry semantics belong to the host.
Changing a header or obtaining numeric output does not establish artifact custody or authority.

## 3. Integer implementation range

For each coordinate, write \(N=aH+bU\). Then
\[
|N|\le(Q-1)Q+Q^2=2Q^2-Q=33\,550\,336,\qquad
N+Q/2\le33\,552\,384<2^{25}.
\]
The implementation accumulates around the unsigned offset \(O=2^{40}\).
After either product, both the checked addition and subtraction alternatives remain positive and below \(2^{41}\).
Thus evaluating both alternatives before selecting the signed result introduces no overflow or underflow.
Because \(O/Q=2^{28}\) is an integer,
\[
\left\lfloor\frac{O+N+Q/2}{Q}\right\rfloor
=2^{28}+\left\lfloor\frac{N+Q/2}{Q}\right\rfloor .
\]
Unsigned right shift by 12 therefore implements the required signed floor exactly.
Clipping around \(2^{28}\pm4096\), then encoding the bounded result as int16, preserves the stated transition.
Width checks precede size/offset arithmetic; at maximum width the source/output/workspace sizes are 4096/2048/4112 bytes.
These are arithmetic and layout arguments, not a substitute for actual compiler/native qualification.

## 4. Reference and single-step error

The reference uses the same quantized coefficients, interpreted as exact real numbers:
\[
h_{j,t}=\operatorname{clip}_1\!\left(\frac{a_j}{Q}h_{j,t-1}+\frac{b_j}{Q}u_{j,t}\right),
\qquad h_{j,0}\in[-1,1].
\]
Set \(\widehat h_{j,t}=H_{j,t}/Q\), \(\widehat u_{j,t}=U_{j,t}/Q\),
\(e_{j,t}=|\widehat h_{j,t}-h_{j,t}|\), and \(\rho_j=|a_j|/Q<1\).
Exact rounding has error at most \(1/(2Q)\); clip is 1-Lipschitz. Hence
\[
e_{j,t}\le\rho_je_{j,t-1}
+\frac{|b_j|}{Q}|\widehat u_{j,t}-u_{j,t}|+\frac1{2Q}.
\]
For the fixed-quantized-input reference \(u_{j,t}=U_{j,t}/Q\), the input term is zero.
For a separately verified input quantizer satisfying \(|\widehat u-u|\le1/(2Q)\), it is at most \(|b_j|/(2Q^2)\).
An intended reference input outside the admitted range is not covered by silently clipping it.
Closed-loop changes to future inputs must enter the input-error term; these bounds do not establish identical actions.
Quantization of some other trained real coefficients into \(a,b\) is not included in this reference or bound.
Floating-point evaluation of the reference also needs its own error bound; it is not exact-real evaluation.

## 5. Multi-step, reset, and contraction statements

Let \(\delta_j=1/(2Q)\) for fixed quantized inputs, or \(1/(2Q)+|b_j|/(2Q^2)\) under the verified input condition.
For \(t\ge1\), induction on the previous inequality gives
\[
e_{j,t}\le
\min\!\left\{2,\ \rho_j^t e_{j,0}+
\delta_j\frac{1-\rho_j^t}{1-\rho_j}\right\}.
\]
At \(t=0\), use the specified initial error directly; both sides reset to zero gives \(e_{j,0}=0\).
The maximum of these coordinate bounds bounds the state infinity-norm error.
A looser scalar recurrence uses \(\rho=\max_j\rho_j\) and \(\delta=\max_j\delta_j\).
At \(|a|=4095\), fixed quantized inputs give \(\delta=1/(2Q)\) and the worst-case asymptotic rounding bound \(\delta/(1-\rho)=1/2\), despite the small single-step error.
With the additional half-grid input error and \(|b|=Q\), the corresponding combined asymptotic bound is 1.
For a fixed real input \(u\), the real map is a contraction on the closed state box and has a unique fixed point.
For a time-varying input sequence, the correct assertion is initial-state forgetting between real trajectories with the same inputs.
The integer map is non-expansive, not necessarily strictly contractive, for the same admitted integer input.
Indeed, integer state distance \(k\ge1\) becomes at most \(\lceil |a_j|k/Q\rceil\le k\) after rounding and clipping.
This argument holds coordinatewise and in the infinity norm; it does not prove exponential integer-state forgetting.

## 6. Counterexamples that qualification must retain

Take \(a=4095,b=0,H_0=2048,h_0=1/2\), and \(\rho=4095/4096\).
Every native step returns 2048, whereas \(h_t=\rho^t/2\).
Thus \(e_t=(1-\rho^t)/2=\rho e_{t-1}+1/(2Q)\): the rounding recurrence is attained exactly.
This counterexample is reachable from reset without changing parameters: fix \(a=4095,b=4096\),
apply \(U_1=2048\), then \(U_t=0\) for all \(t\ge2\). Both first states are exactly \(1/2\).
With \(a=4095,b=0,U=0\), both integer states 0 and 1 are fixed, so uniqueness and strict contraction fail.
Negative coefficients give a stronger distinction: \(a=-4095,b=0\) maps \(1\mapsto-1\mapsto1\).
The real reference tends to zero while the native state has a two-cycle.
That cycle is also reachable from reset with fixed \(b=4096\), a first input \(U_1=1\), and subsequent zero inputs.
Boundedness and the error inequalities remain valid in all these examples.

## 7. Why an arbitrary floating-point quantizer is insufficient

The optional input term requires a proved half-grid error, not merely a function named “round”.
In IEEE binary64 round-to-nearest, ties-to-even arithmetic, let \(u=2^{-13}-2^{-66}\), the predecessor of \(2^{-13}\).
Multiplication by \(Q\) is exact and yields \(1/2-2^{-54}\).
Evaluating the addition \(Qu+1/2\) in binary64 rounds its exact value \(1-2^{-54}\) to 1.
Therefore a binary64 implementation of floor of that sum returns \(U=1\), with
\[
|U/Q-u|=1/(2Q)+2^{-66}>1/(2Q).
\]
An exact rational/integer quantizer or an independently proved, possibly larger input-error bound resolves this issue.
The current integer-only step/reset ABI neither performs this conversion nor verifies an external converter.

## 8. Readouts, averages, and risk gates

For the same exact affine readout \(z_{k,t}=c_k+\sum_jv_{jk}h_{j,t}\), a state bound \(E_{j,t}\) gives
\[
|\widehat z_{k,t}-z_{k,t}|\le B_{k,t}:=\sum_j|v_{jk}|E_{j,t}.
\]
A real implementation must add separate readout rounding/coefficient/input errors where applicable.
Do not count the same state rounding again if an existing end-to-end readout bound already includes it.
Binary logistic loss of a scalar margin is 1-Lipschitz; two-logit cross-entropy can use \(B_{0,t}+B_{1,t}\).
For general multi-logit cross-entropy, \(2\max_k B_{k,t}\) is a valid bound.
These loss statements assume binary targets or targets in the probability simplex.
For fixed nonnegative averaging weights \(\omega_i\) summing to one, endpoint loss error is at most \(\sum_i\omega_i E_i\).
A candidate-minus-source loss difference needs both endpoint errors: \(E_{\rm pair}=E_{\rm candidate}+E_{\rm source}\).
This transfers numeric errors on the same examples; it does not establish a distributional, causal, or learning advantage.
Let \(\Delta_*\) and \(\Delta_q\) denote real-reference and integer-implementation expected paired losses under the same target distribution.
For a distributional gate, require \(|\Delta_q-\Delta_*|\le E_{\rm pair}\), for example from a uniform declared-domain bound; an observed sample-only error bound is insufficient.
If a separately justified one-sided statistical radius satisfies \(\Delta_q\le\widehat\Delta_q+r_\alpha\),
then \(\widehat\Delta_q+r_\alpha+E_{\rm pair}+c\le-m\) is sufficient for \(\Delta_*+c\le-m\).
Here \(c\) and margin \(m\) belong to the predeclared objective, and the numeric bound must cover that objective.
Fresh data, a frozen candidate, a valid sampling unit, declared bounded scores where required, and repeated-test accounting remain separate obligations.
This kernel does not justify Hoeffding bounds for an otherwise unbounded NLL or prove independent data custody.
A conservative computed mean upper bound can preserve safety, but safety alone does not imply statistical power.
If its excess above the exact empirical mean is at most \(\eta_{\rm eval}\), that slack must enter a power calculation.
For \(\Delta_*+c=-g\), on a valid event \(\widehat\Delta_q\le\Delta_q+r_\beta\), a sufficient acceptance condition is
\(r_\alpha+r_\beta+2E_{\rm pair}+\eta_{\rm eval}\le g-m\).
None of these conditional transfers constitutes measured task improvement or a qualified recurrent learning system.
