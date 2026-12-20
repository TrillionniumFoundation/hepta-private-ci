# Q24 state with Q12 coefficients: contract and error bound

This is a candidate numerical primitive. Build and native evidence are separate records.
It is not a GRU replacement, trained PRED export, optimizer, state owner, or utility result.
The deterministic G source, its original qualification, and its Q12 ABI remain unchanged.

## 1. Definition and fixed domain

Let \(Q=4096\), \(S=Q^2=2^{24}\), and \(1\le d\le1024\).
Each \(a_j,b_j\) is int16, with \(|a_j|\le Q-1\) and \(|b_j|\le Q\).
Each old state \(X_j\) and input \(V_j\) is int32, with \(|X_j|,|V_j|\le S\).
The transition is
\[
X'_j=\operatorname{clip}_S\left(\left\lfloor
\frac{a_jX_j+b_jV_j+Q/2}{Q}\right\rfloor\right).
\]
Floor includes negative arguments; half ties go toward positive infinity.
Reset returns zero after exactly the same shape/range validation.
Both modes preserve the stated state box.

## 2. Buffer and host boundary

Source is \(4d\) bytes: int16 \(a[d]\), then int16 \(b[d]\), all little-endian.
Output is \(4d\) bytes of int32 new state.
Workspace is \(16+8d\) bytes: u64-le mode and width, then int32 old state and input.
Mode 0 is step; mode 1 is reset; other modes are rejected.
Every header, length and coordinate is checked before any output store.
A declared rejection returns \(2^{32}-1\) and leaves all buffers unchanged.
Success returns \(4d\); source and workspace remain unchanged.
All three complete buffer ranges must be valid, disjoint and stable for the call.
The host copies or swaps the new state only after a successful result.
Aliasing, concurrent writes and invalid addresses are outside this borrowed-buffer contract.
The header does not establish the artifact, previous-state identity, epoch, cursor or authority.
Persistence, reset policy, retry/readback, optimizer state and live permissions remain host responsibilities.

## 3. Signed arithmetic through an unsigned offset

For \(N=aX+bV\),
\[
|N|\le (2Q-1)S=137\,422\,176\,256<2^{37}.
\]
Adding \(Q/2=2048\) still leaves the maximum below \(2^{37}\).
The implementation starts at \(O=2^{40}\); both add/subtract alternatives after either product are positive and below \(2^{41}\).
The int16 coefficient and int32 state signs are decoded separately.
Because \(O/Q=2^{28}\) is an integer,
\[
\left\lfloor(O+N+Q/2)/Q\right\rfloor
=2^{28}+\left\lfloor(N+Q/2)/Q\right\rfloor .
\]
Clipping around \(2^{28}\pm S\), then int32 two's-complement encoding, gives the declared output.
At width 1024, source/output/workspace are 4096/4096/8208 bytes.
These layout/range arguments do not replace actual compilation and native verification.

## 4. Reference, finite-time and input error

Fix the coefficients during a trajectory and use the exact-real reference
\[
h_{j,t}=\operatorname{clip}_1\big((a_j/Q)h_{j,t-1}+(b_j/Q)u_{j,t}\big),
\qquad h_{j,0}\in[-1,1].
\]
Let \(\widehat h_{j,t}=X_{j,t}/S\), \(e_{j,t}=|\widehat h_{j,t}-h_{j,t}|\), and \(\rho_j=|a_j|/Q<1\).
Clip is 1-Lipschitz and rounding error in normalized state units is at most \(1/(2S)\). Therefore
\[
e_{j,t}\le \rho_je_{j,t-1}
+(|b_j|/Q)|V_{j,t}/S-u_{j,t}|+1/(2S).
\]
For the same quantized input \(u_{j,t}=V_{j,t}/S\),
\[
e_{j,t}\le\min\left(2,\rho_j^te_{j,0}
+\frac{1-\rho_j^t}{2S(1-\rho_j)}\right),\qquad t\ge1.
\]
Both sides reset exactly to zero, giving initial error zero.
A separately proved Q24 half-grid input bound adds at most \(|b_j|/(2QS)\) per step.
Binary64 conversion is not automatically such a proof.
Quantization from other coefficient values, readout arithmetic and differences in closed-loop inputs require separate terms.

## 5. Tight bound and remaining discrete behavior

At \(|a|=Q-1\), the fixed-quantized-input asymptotic bound is \(1/(2Q)=1/8192\).
For \(a=Q-1,b=0,X_0=Q/2\), every native state remains \(Q/2\).
The reference is \(h_t=\rho^t/(2Q)\), so \(e_t=(1-\rho^t)/(2Q)\) attains the recurrence.
The example is reachable from reset with fixed \(b=Q\): use first input \(V_1=Q/2\), then zero inputs.
The map still has distinct fixed states 0 and 1, and \(a=1-Q,b=0\) still gives \(1\leftrightarrow-1\).
Its normalized cycle amplitude is \(1/S\). More precision does not establish strict contraction.
For fixed inputs the exact-real reference contracts; time-varying inputs require a common input path for initial-state forgetting.
Allowing a different coefficient profile with \(\rho=1-1/S\) would restore the worst-case bound \(1/2\).

## 6. Meaning of the paired G/Q24 comparison

The new experiment initializes \(X_{24,0}=QH_{12,0}\) and uses \(V_{24,t}=QU_{12,t}\).
It then advances both actual native states independently; it never resets Q24 from the G state at each step.
Both variants therefore share the exact same normalized initial state, coefficients and input sequence.
The common Fraction reference uses \(u_t=U_{12,t}/Q=V_{24,t}/S\).
Each variant must satisfy its own signed integer oracle and its own finite-time error bound.
All pointwise error differences, including equality or Q24 disadvantage, are retained.
No assertion requires Q24 to win at every point or in an aggregate metric.
The 4096-fold improvement concerns the uniform state-rounding bound with the same coefficient domain.
Rescaling an old Q12 input does not reduce its error relative to an earlier unquantized signal.
State/input/output each change from 2 to 4 bytes; excluding the common header, the three-buffer payload changes from 10 to 16 bytes per coordinate.
These payload sizes and finite reference errors are not wall-time, peak-memory, energy or task-performance claims.
The paired calls are new qualification work, separate from G's original 845-call record.

## 7. Use in a readout or gate

An exact affine readout obeys \(|\Delta z_k|\le\sum_j|w_{jk}|e_j\).
Add separate readout/coefficient/input implementation errors where applicable, without double counting a complete end-to-end bound.
Fixed nonnegative weighted means use the corresponding weighted error sum.
Candidate-minus-source loss needs both endpoint error bounds.
Distributional risk gates additionally need a target-distribution error guarantee and independently valid statistical accounting.
Finite numeric agreement does not prove an independent evaluation owner, learned adoption, or recursive improvement.
