# DRAFT: exact homogeneous IR to observed FP words, action and DAG loss certificates

Status: source review only. No build, new control, private input, model, old compiler run or deployment has occurred. The completed exact homogeneous experiment remains unchanged.

## 1. Corrections and essential scope

The proposed product and ordered-sum bounds are valid under the following conditions. They cannot be replaced by a generic claim of numerical compatibility.

1. M bounds the absolute **ideal real** input, e bounds the discrepancy of its observed word, and rho bounds the coefficient encoding discrepancy. All are nonnegative.
2. Biases and initial accumulators must be accounted for. A Linear starts at exact +0; a bias is an explicit Constant/term, including its encoding error.
3. Every accepted intermediate is finite. A finite final mathematical max does not imply that y-x is representable.
4. A finite-word ReLU is an exact comparison/selection and is 1-Lipschitz numerically. The subtraction and final addition in x+ReLU(y-x) each retain their own roundoff.
5. All legal action outputs must bound the **same exact Q*** on the same fully specified DAG. An arbitrary network score error is not a Bellman regret certificate.
6. The certificate computations themselves must be exact or upward. Ordinary f64 subtraction/division/DP could underestimate d or L.
7. The result concerns the exact expectation on the supplied weighted DAG. It does not automatically bound an ordered-F64 DP result, an unverified physical law or real trading returns.
8. Normalization uses one exact positive b per state. No uniform relative statement is possible without a positive lower bound on b. Actual division by an uncertain b_hat is outside this implementation.
9. The implementation is pointwise and dyadic. It is not a whole input-domain proof, arbitrary rational compiler, cheap production replacement for solving Q*, or authentication of external model provenance.

## 2. Explicit machine calls and local residual gates

For binary32 and binary64 respectively,
\[
u=2^{-24},\quad\eta=2^{-150};\qquad
u=2^{-53},\quad\eta=2^{-1075}.
\]
The declared premise is RN-even with gradual underflow, FTZ/DAZ off, finite accepted results, and no fused or reassociated sequence.

Linux x86_64 MXCSR is read without modification before and after a circuit. RN mode, DAZ/FTZ and exception masks are checked. The masked exception requirement permits the planned overflow refusal to return a word instead of signaling. Sticky flags may change and are retained; mode/mask bits must remain equal.

Multiplication, addition and subtraction are separate inline-never functions, with raw input/output words and black_box at the boundary. A product returns and is recorded before its word is consumed by a distinct addition. There is no mul_add. ReLU chooses its finite word or +0, canonicalizing negative zero numerically; the original signed input word remains in the record.

This is a source-level operation contract, not a completed compiler/ISA audit. black_box is not a security sandbox or universal compiler-correctness proof. Future qualification must bind compiler, flags, source and ELF. Release LTO is explicitly false; unreviewed fast-math/target flags are not permitted.

In addition, every observed binary result is decoded by the independent integer representation and checked against the exact operation on its actual input words:
\[
|\widehat t-t|\le u|t|+\eta .
\]
This pointwise residual check does not prove a correctly-rounded operator on every possible input. It prevents a certificate from accepting a returned word that violates the very local-error premise used by propagation.

The raw return is appended before finite/residual admission. A nonfinite result therefore remains in the failure prefix. Each completed node also checks its observed discrepancy against its propagated bound. A failed prefix is not a CertifiedPoint; the result type has private construction fields.

## 3. Product and sequential sum proof

Assume
\[
|\widehat w-w|\le\rho,\quad |x|\le M,\quad|\widehat x-x|\le e .
\]
Then
\[
|\widehat w\widehat x-wx|
 \le (|w|+\rho)e+\rho M.
\]
Since the actual product magnitude is at most (|w|+rho)(M+e), one observed multiplication satisfies
\[
C=(|w|+\rho)e+\rho M+
   u(|w|+\rho)(M+e)+\eta.
\]
The implementation uses pointwise M=|ideal|. Input/Constant errors and coefficient rho are exact discrepancies of the encoded words; a supplied encoding need not be the closest word, but its complete error is charged.

For ideal s_k=sum_{i<=k}w_i x_i and S_k=sum_{i<=k}|w_i|M_i, let each term be multiplied and then added in the declared vector order. The unrounded sum differs from s_k by at most E_{k-1}+C_k. Thus
\[
E_0=0,\qquad
E_k=(1+u)(E_{k-1}+C_k)+u S_k+\eta .
\]
The first addition from +0 is included. Multiplication by 0/1/-1 and addition of zero are not optimized out of the declared calls or error accounting. An empty Linear returns +0 and makes no floating call.

For an explicit Add/Sub node,
\[
e_{out}=e_x+e_y+u(M_x+M_y+e_x+e_y)+\eta.
\]
ReLU carries the input bound by 1-Lipschitz continuity. A three-node max uses Subtract, ReLU, Add and pays both binary-operation errors. Correlation is not assumed away; triangle inequalities are conservative.

## 4. Mechanical lowering and a real limitation

The read-only adapter imports the original exact crate's Program/Node/Rat types from the fixed prior source. It preserves node order, term order, Input/Linear/ReLU and root output indices. It never calls the prior Compiler or its tests. There is no function-key activation cache.

The prior compiler expresses max with two Linear nodes and ReLU. That form remains two fully evaluated linears: it is not silently changed to the cheaper Subtract/ReLU/Add form. The latter is only produced by the new explicitly declared append_max API.

Only dyadic Rat coefficients are admitted. A non-power-of-two denominator is rejected, never rounded through float with its ideal identity lost. A source with more than 256 nodes is also refused. Supplied finite coefficient words generate explicit rho values. Original Program is a public data structure, so a caller's complete field is not authenticated compiler provenance. The later complete Q* binding independently checks the point's claimed semantics.

The public control constructs a new two-node IR fragment to exercise this adapter. It does not repeat the completed homogeneous control fixtures or claim that all programs from that compiler already fit this restricted implementation.

## 5. Strict action certificate, local regret and b

At each state, every legal action's ideal homogeneous output must exactly satisfy
\[
F_a=bQ_a^*,\qquad b>0.
\]
All states/actions bind before any action claim. The actual policy selects the maximum observed finite F word, with the smallest original action ID on numeric ties. Signed zeros compare equal. No floating normalization is executed.

For actual winner a, StrictCertified requires, for every other legal action j,
\[
\widehat F_a-\widehat F_j>e_a^F+e_j^F.
\]
Equality or an observed tie is not enough. A singleton action set is separately labeled SingleLegal; it does not invent a rival margin.

Regardless of strict-action status,
\[
d_F=\max(0,\max_{j\ne a}
 [\widehat F_j-\widehat F_a+e_j^F+e_a^F]),
\qquad
0\le\delta=V^*-Q_a^*\le d_F/b.
\]
The empty rival maximum is 0. The entire expression is computed with exact dyadics. upper_ratio is exact for a power-of-two denominator. For another positive dyadic denominator, it returns a conservative power-of-two upper bound, strictly less than twice a positive exact quotient. For example 1/(3/2) is bounded by 1, without claiming exact representation of 2/3 or an RN division. It may be too loose to be useful, but cannot lower the bound.

An uncertified action is not proof of value loss: if the ideal actions tie and the observed gap equals the pair error, strict certification fails while d and true regret may both be zero.

If a later implementation actually computes RN(F_hat/b_hat), it needs |b_hat-b|<=e_b, b_min=b-e_b>0, |F|<=M_F, and an additional upward bound
\[
\frac{e_F}{b_{\min}}
+\frac{M_F e_b}{b b_{\min}}
+u\frac{M_F+e_F}{b_{\min}}+\eta .
\]
This code does not perform or certify that division. An uncertain denominator cannot replace the exact scale of the given DAG. As b tends to zero, e_F/b can be arbitrarily large for fixed absolute error.

## 6. Nonnegative finite DAG loss, without normalization

The supplied complete legal-action graph has finite exact dyadic rewards and nonnegative exact edge weights. Every edge points to a larger state index. Duplicate edges are allowed as explicit additive weights; row sums need not equal or be below one. Fees must already be represented consistently in the supplied reward/edge law.

For the actual policy pi, P_pi is strictly upper triangular and P_pi^N=0. The exact Bellman equations imply
\[
V^*=r_\pi+P_\pi V^*+\delta,\qquad
V^\pi=r_\pi+P_\pi V^\pi.
\]
Consequently,
\[
V^*-V^\pi=\sum_{k=0}^{N-1}P_\pi^k\delta
 \le \sum_{k=0}^{N-1}P_\pi^k d.
\]
Reverse topology computes L_i=d_i+sum_j P_pi[i,j] L_j. No stochastic contraction or max(d) shortcut is used.

Independent counterexample: the root has one zero-reward edge of weight 2 to a child with terminal rewards 0 and 1. If pi chooses child action 0, delta=d=(0,1), while root regret is 2. max(d)=1 is invalid; the exact bound is L=(2,1).

To avoid certifying arbitrary scores, the minimal code computes exact Q* itself for at most 32 **public small** states and checks every ideal circuit output against bQ*. This is real computation and largely solves that small graph. It is not advertised as a cheap large-model certificate. A later version consuming previously certified Q* would require a separate source/custody gate. Graph actions and rewards are supplied data, not automatically authenticated as the external environment. has_external_model_authority is always false.

This NDU/utility statement concerns this exact known graph and the declared word-argmax policy. It does not transfer to old ordered-F64 DP, Hepta checkpoints, current live trading, or a policy that selects after another unmodeled score transformation.

## 7. Exact integers, caps and failure accounting

The certificate representation is signed magnitude in base 2^32 with a separate binary exponent: magnitude <=16384 bits and |exponent|<=32768. eta is exact; 1+2^-1075 is also representable without pretending i128 can hold its denominator. Integer left shift, addition/subtraction, multiplication and comparison check capacities. The maximum inner multiplication sum is 2^64-1, within u64. No saturating or floating fallback is used.

Capacity refusal can occur even for a mathematically computable quantity; it yields no certificate. upper_ratio can also refuse if an alignment/exponent exceeds these bounds. ReLU and signed-zero decoding use exact numeric zero while retaining raw words separately.

Work counts attempted declared operation/limb units, not all CPU instructions, allocation, cloning or output. Native operation returns, successful circuit nodes, computed exact reference actions, bound output identities, decisions and loss-recursion prefix entries are retained before later gates. Completion flags are last after fallible work. The source validator is bounded separately by 256 nodes, 32 inputs, 16 terms, 32 states, 6 legal actions and 128 total edges.

A future owner must record full setup/build/control/serialization/archive CPU and wall, final budget and official terminal status. Current DRAFT has none of those execution results.

## 8. Exactly three independent public control plans

The detailed source-derived expected counts are in CONTROL_PLAN.DRAFT.json. Expected words are literal constants and expected values follow elementary hand algebra, not a second call to the same propagated-bound formula.

1. Separate mul/sub cancellation, positive and negative minimum-subnormal ties, explicit nonzero rho/e, preserved max order and retained intermediate infinity refusal. F32 product uses p=13, F64 p=27; the fused exact expression is a different negative power of two, but no FMA is executed.
2. F32 1+2^-25 and F64 1+2^-54 each round to 1. The smallest ID then wins despite the larger ideal rival: strict action certification must fail. Also test a far gap, exact boundary equality, reused-point small b, b=0 rejection and conservative non-power-of-two division.
3. The weight-2 DAG proves why nonstochastic propagation matters. Wrong Q* binding, negative edge, first-node budget exhaustion, non-dyadic rational and integer capacity refusal have explicit retained prefixes.

These are new, unexecuted controls. The previous exact homogeneous 2/2 and 333 policy values remain prior-source evidence only. No new private array, encoder, head, training, old graph, original DP, entropy or provider request is authorized by this DRAFT.
