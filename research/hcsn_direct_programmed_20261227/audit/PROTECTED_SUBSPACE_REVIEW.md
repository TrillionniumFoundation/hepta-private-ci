# Independent review: direct-programmed HCSN semantic subspace

Date: 2026-12-27. Scope: the proposed CPU weight construction against `tools/hcsn/rsi_stem_20261227/model.py` and `config.py` in the parent's checkout at head `143a05e`. This review does not modify the repository. It distinguishes an exact real-arithmetic theorem, floating-point error bounds, an independent NumPy experiment, and claims that require further empirical evidence.

## Review outcome

The proposed construction is mathematically sound for the existing `HCSNStem`: RMS normalization is inside each residual branch, the skip path is unchanged, and the heads read the final raw hidden vector without post-normalization. The input bias must be zero or orthogonal to the semantic subspace; every residual output bias must satisfy the same condition. Setting both to zero is the simplest implementation.

The construction yields an exactly specified affine rule module in real arithmetic, together with a separately evolving HCSN representation. It is useful for deterministic contracts and preservation tests. If all tested heads read only the protected semantic subspace, their outputs do not depend on HCSN dynamics in exact arithmetic. Their success therefore cannot demonstrate a benefit from HCSN, from the large tensor count, or from increasing 0.1B to 0.5B to 1B. The dynamic representation needs its own downstream evaluation.

## 1. Exact semantic preservation theorem

Use column-vector notation; PyTorch `nn.Linear` stores the corresponding matrix with shape `[output_dim,input_dim]` and applies its transpose to row-batched inputs.

Let the raw typed input at token/event `t` be `x_t ∈ R^K`. Let `E ∈ R^(D×K)` satisfy `E.T E = I_K`. At layer `l`, write the actual model as

```
h_0,t = E x_t + a
z_l,t = HCSN_l(RMS(h_l-1,t), state_l,≤t)
h_l,t = h_l-1,t + s_l (O_l z_l,t + c_l).
```

Here `z_l,t` denotes the gated boundary vector (`mix` in the implementation). It can be nonlinear, history-dependent and dependent on all hidden coordinates. The theorem requires only that it be finite. Assume

```
E.T a = 0,
E.T O_l = 0,
E.T c_l = 0, for every layer l.
```

Then, for every input, every sequence length and every finite internal state,

```
E.T h_l,t = x_t
```

at every layer. Hence the head

```
H = B E.T,    head_bias = b
```

computes `B x_t + b` exactly.

**Proof.** The input equation gives `E.T h_0,t = E.T E x_t + E.T a = x_t`. If the identity holds at layer `l−1`, then

```
E.T h_l,t
= E.T h_l-1,t + s_l E.T O_l z_l,t + s_l E.T c_l
= x_t.
```

Induction proves the invariant. Multiplying by `B` and adding `b` proves the head result. No claim about how the nonlinear branch internally computes its finite vector is needed. ∎

Consequences:

- Arbitrary edits to `drive`, `time` and `gate` preserve these rules, as long as the output matrices/biases retain the stated constraints and arithmetic remains finite.
- Changes to the HCSN initial state, streaming history or scan order can change the complement representation while preserving the ideal affine outputs.
- The invariant applies per token to the current typed input. It does not make the protected lane a learned history representation.
- Applying RMS/layer normalization, a sigmoid, a softmax, a nonlinear export transform or clipping to the final hidden vector before this head generally breaks `E.T h=x`. The existing model's raw-head path is compatible; its optional `tanh_unit_v1` export is a different interface and must not inherit this theorem.
- An arbitrary input-projection edit requires rebuilding the decoder and structural constraints; it is not covered by the original fixed-`E` proof.

## 2. Deterministic DCT construction

For `j,k=0,…,D−1`, define the orthogonal DCT-II basis

```
Q[j,0] = 1 / sqrt(D)
Q[j,k] = sqrt(2/D) cos(pi (j+1/2) k / D), k>0.
```

Take `E=Q[:,:K]`. Choose nonnegative, small spectral values `lambda_l,j` with `lambda_l,j=0` for `j<K`, and set

```
O_l = Q diag(lambda_l) Q.T.
```

Then `E.T O_l=0` and `||O_l||_2=max_j lambda_l,j`. Orthogonal drive/time/gate matrices are optional engineering choices; their orthogonality is not part of the semantic-preservation proof.

If all remaining eigenvalues at a layer equal `alpha_l>0`, use

```
O_l = alpha_l (I_D − E E.T).
```

This generates the same operator using `O(D²K)` work instead of a generic `O(D³)` multiplication. It has rank `D−K` and can still be stored and executed as a complete dense `D×D` tensor. With nonconstant spectra, a DCT/IDCT transform along an array axis can construct the operator without generic cubic multiplication. Reusing a basis or formula must be reflected in the independent-design-coefficient accounting.

Small positive spectral values limit residual magnitude. They do not establish contraction of the full residual network: the identity skip, nonlinear feature map and dependence of rates on hidden features remain present. Bounded state and bounded residual magnitude are the claims established below.

## 3. Bound for the existing frozen Erlang branch

The implementation clips its channel functions `call`, `put` and `hit` to `[0,1]`, uses a sigmoid gate, and chooses durations in a positive finite interval. On a frozen-rate interval, its mathematical affine map solves

```
da/dt = 1/2 − (1/2 + p) a
db/dt = beta [−b + (3 c + 9 q + 4 p a)/16],
```

where `c=call`, `q=put`, `p=hit`, and `beta=3/4`.

For `a=0`, the derivative is `1/2>0`; for `a=1`, it is `−p≤0`. For `b=0`, the derivative is nonnegative; for `b=1`, it is nonpositive because `(3c+9q+4pa)/16≤1` whenever all four quantities lie in `[0,1]`. Thus `[0,1]²` is forward invariant for the exact frozen-rate flow. Composition over intervals preserves the invariant, assuming the initial state is legal.

The implementation's boundary readout is `6(b−3/8)`, so

```
−9/4 ≤ boundary ≤ 15/4.
```

Multiplication by a sigmoid gate therefore gives

```
||z_l,t||_∞ ≤ 15/4,
||z_l,t||_2 ≤ (15/4) sqrt(D).
```

If input bias and output biases are zero, `||O_l||_2≤alpha_l`, then

```
||h_L,t||_2 ≤ ||x_t||_2 + (15/4) sqrt(D) Σ_l |s_l| alpha_l.
```

For `s_l=L^(−1/2)` and a common `alpha`, the additional term is `(15/4) alpha sqrt(DL)`. At fixed depth this bound is uniform in sequence length, given bounded inputs and legal states. Hidden vectors are recomputed from each token's input; only the bounded Erlang state crosses token boundaries.

The real-arithmetic flow bound is not an unconditional floating-point theorem. The code uses a cubic Taylor expression for `(1−exp(−g))/g` when `|g|<1e−4`. Its omitted remainder is at most `exp(1e−4) (1e−4)^4 / 120`, approximately `8.3342e−19`, before the other bounded factors. Rounding and parallel composition must still be qualified. For a finite-precision semantic bound, use the actual measured maximum branch-vector norms or a rigorously inflated interval bound.

The reviewed source is specifically `input_conditioned_frozen_erlang_v1`. These equations do not establish a general Brownian first-passage solver, arbitrary moving-boundary solution or sample-path spike simulator.

## 4. Finite-precision accumulation bound

### 4.1 A bound that includes stored-weight defects

Use the actual stored arrays interpreted as real numbers. Let `A` be the stored input projection, `C` the intended stored semantic decoder (normally `A.T`), and let `O_l`, `c_l`, `a` be the stored matrices and biases. Let the computed hidden vectors satisfy

```
hhat_0 = A x + a + e_0
hhat_l = hhat_l−1 + s_l (O_l zhat_l + c_l) + r_l.
```

`zhat_l` includes all branch rounding, nonlinear evaluation and dtype conversion. `r_l` contains only the output-matrix evaluation, residual multiplication and residual addition error. This separation is useful: exact orthogonality would remove every finite branch error regardless of how it arose.

Define

```
epsilon_A = ||C A − I||_2
eta_l     = ||C O_l||_2
kappa_l   = ||C c_l||_2
M_l       ≥ ||zhat_l||_2.
```

An exact telescoping identity gives

```
C hhat_L − x
= (C A−I)x + C a + C e_0
  + Σ_l s_l C O_l zhat_l + Σ_l s_l C c_l + Σ_l C r_l.
```

Consequently,

```
||C hhat_L−x||_2
≤ epsilon_A ||x||_2 + ||C a||_2 + ||C||_2 ||e_0||_2
  + Σ_l |s_l| (eta_l M_l + kappa_l)
  + ||C||_2 Σ_l ||r_l||_2.                         (FP1)
```

This bound correctly includes the fact that casting a DCT basis and output matrices to float32, float16 or bfloat16 destroys exact orthogonality. It grows with depth through a sum; it does not require a Lipschitz bound on the entire HCSN branch. State errors can affect `M_l`, but do not otherwise multiply the semantic error recursively.

### 4.2 Conservative output-arithmetic bound

Assume normal floating-point arithmetic with unit roundoff `u`, no overflow/underflow, and `n u<1`. Define `gamma_n=n u/(1−n u)`. A standard dot-product rounding expansion gives an entrywise error bound for the computed output affine map:

```
|fl(O z+c)−(O z+c)| ≤ gamma_(D+1) (|O| |z| + |c|).
```

Suppose the implementation then rounds multiplication by the stored scalar `s`, and finally rounds addition to `h`. Set

```
rho_D = (1+u)^2 gamma_(D+1) + 2u + u².
```

Expanding these three operations and using the triangle inequality gives

```
|r_l| ≤ u |hhat_l−1| + |s_l| rho_D (|O_l| |zhat_l|+|c_l|).   (FP2)
```

Take the Euclidean norm and insert this into (FP1). Fused operations or higher-precision accumulation may improve the bound. Reduced-precision multiplication, accumulation, storage conversion and accelerator-specific math must be reflected in the actual operation model; no float32-accumulation assumption should be inferred from the storage dtype alone.

For the final stored head `H`, define `F=H−B C`, and let its stored bias be `bhat`. If head evaluation error is `e_H`, then

```
yhat−(B x+b) = B(C hhat_L−x) + F hhat_L + (bhat−b)+e_H.
```

Therefore

```
||yhat−(B x+b)||_2
≤ ||B||_2 epsilon_sem
  + ||F||_2 ||hhat_L||_2 + ||bhat−b||_2 + ||e_H||_2,        (FP3)
```

where `epsilon_sem` is the right side of (FP1). The head error can be bounded by the same dot-product formula. This accounts for rounding during construction of `B E.T`; checking only `E.T O_l` is insufficient.

These are analytic bounds under explicit arithmetic assumptions, not measured errors or universal fp16/bfloat16 guarantees. Numerical qualification should report both actual errors and the defects `C A−I`, `C O_l`, `H−B C` in the deployed dtype. A coordinatewise maximum is not a spectral norm and must not be substituted without a dimension factor.

### 4.3 Classification margins

For a declared discrete rule implemented by `argmax(Bx+b)`, let the ideal top-logit margin over the runner-up be `m(x)`. If the largest absolute output error is less than `m(x)/2`, the predicted class is unchanged. Ties require an explicit tie rule. A near-zero regression error alone does not prove exact classification on inputs arbitrarily close to a decision boundary.

## 5. Parameter-field constrained edits

The construction gives a concrete, limited role for a parameter-field methodology: choose the smallest or smoothest parameter change satisfying authored boundary/interface constraints.

With `E` fixed, a residual-output edit is structurally admissible if

```
E.T DeltaO_l = 0,   E.T Deltac_l = 0.
```

It can be parameterized as `DeltaO_l=P Z_l`, `Deltac_l=P v_l`, where `P=I−E E.T`. To retain the symmetric spectral family, edit only complement spectral coefficients or a symmetric complement block; arbitrary `P Z_l` preserves the semantic invariant but need not remain symmetric or positive semidefinite.

For an affine-rule change `B→B+DeltaB`, set `DeltaH=DeltaB E.T` and update the head bias explicitly. Protected rows of `B` remain unchanged. This writes the requested rule into weights directly, with no dataset optimization, but only implements the rule provided.

More generally, vectorize an affected parameter module as `theta`. Let `F DeltaTheta=g` collect linear edit constraints and invariant-preservation constraints. Let

```
M = mu I + kappa L.T L,    mu>0,
```

where `L` is an explicitly specified parameter-graph difference operator. The minimum-energy field edit

```
min 1/2 DeltaTheta.T M DeltaTheta, subject to F DeltaTheta=g
```

has solution

```
DeltaTheta = M^−1 F.T (F M^−1 F.T)^+ g                    (PFT1)
```

when the constraints are consistent. Equivalently, consistency requires `g` to belong to the range of `F`. The positive-definite metric makes the feasible minimizer unique. Formula (PFT1) follows by whitening with `M^(1/2)` and applying the minimum-norm pseudoinverse solution; redundant constraints are allowed. Use sparse linear solves or a local null-space basis rather than allocating a billion-dimensional dense matrix.

This formalizes a smooth, local or least-change extension of known constraints. It does not determine missing semantics: the graph, positive metric and target constraints must be supplied and justified. Endpoint input/output pairs generally leave many function behaviors unidentifiable. A minimum-energy convention selects one candidate; its held-out behavior remains an empirical question.

## 6. Exact primitives worth compiling now

The following are genuinely compatible with protected affine heads or an explicitly declared discrete decoder. None requires claiming a trained language model.

| Primitive | Construction | Domain and caveat |
|---|---|---|
| Unit conversion and calibration | `y=a x+b` | Units and valid range belong to the schema; floating-point qualification still applies. |
| Resource balance | `remaining=budget−spent`; multiple balances via a sparse `B` | Correctness is arithmetic over trusted quantities, not a prediction of future cost. |
| Conservation/consistency residuals | `r=A x−b` | A downstream threshold can flag violations only with an explicit tolerance. |
| Known additive utility score | `score=w.T x+b` | Authored utility functional; not inferred global NDU, causal value or optimal control. |
| Differences and linear trend contrasts | `x_now−x_previous` when both are supplied | The protected lane does not obtain the previous value by itself. |
| Typed factual table | One-hot key to one-hot value, using columns of `B` | Only enumerated symbolic keys; open-text parsing and unseen entities require separate capability. |
| Finite-state transition table | One-hot **joint** `(state,event)` key maps to next-state logits | Concatenated independent one-hots do not represent every arbitrary state–event interaction. |
| Boolean NOT | `1−x` | Exact real arithmetic on `x∈{0,1}`. |
| Boolean AND / OR | Two affine logits followed by declared argmax; e.g. AND compares `x1+x2−1.5` to `0` | Boolean domain with nonzero margin. The argmax is part of the output contract. XOR is not affine-separable on raw two-bit inputs. |
| Finite role dispatch | Authored affine scores or a one-hot dispatch table | Legal-mask application and tie-breaking must be explicit. This is policy programming, not policy discovery. |
| Known relation composition on a finite domain | Explicit incidence/transition matrices, applied as declared successive operations | Composition needs an actual execution step; a single fixed affine head does not implicitly iterate. |

Do not count a product, logical conjunction, elapsed timer or external state lookup as computed by this network when it has already been supplied as an input feature. Nonlinear operations can be added as separate HIA primitives or additional explicitly compiled circuits, but that extension must be documented and tested rather than attributed to the current invariant-head theorem.

## 7. Independent numerical probe

The plain and primary-runtime Python environments available to this reviewer did not have PyTorch. No actual `HCSNStem` PyTorch forward was executed by this reviewer. An independent NumPy implementation copied the reviewed model's channel formulas, bounded durations, exact frozen-rate map, sequential scan, RMS normalization and gate; this probes the math and numerical claim, not framework interoperability.

Probe: `D=128`, `K=12`, `L=8`, two batches of 13 events, typed test inputs uniform in `[-2,2]`, fixed test seed 103, deterministic DCT drive/time/gate matrices scaled by 0.2, residual operators `0.05(I−EE.T)`, and three authored sparse affine rules. No weight fitting, gradient step or optimizer was used. The initial state was also changed from `(0.5,0.5)` to `(0.1,0.9)`.

| Check | float64 | float32 |
|---|---:|---:|
| Maximum affine-rule absolute error | 2.220446049250313e−15 | 3.3355742701246527e−7 |
| Maximum protected-projection absolute error | 2.4424906541753444e−15 | 1.6146038683828579e−7 |
| Full hidden L2 change after changing initial state | 0.13355383790991016 | 0.13355382480711878 |
| Maximum rule change after changing initial state | 8.881784197001252e−16 | 4.76837158203125e−7 |
| Stored `E.T E−I` spectral norm | 7.198183637449735e−16 | 3.422854533141617e−8 |
| Stored `E.T O` spectral norm | 3.5432114029095523e−17 | 2.0512155114802376e−9 |

Observed internal state values remained between approximately `0.2203` and `0.7914` in the baseline probe. These small-scale results do not qualify the full 0.1B/0.5B/1B runtime, GPU numerics or HIA parity; those need the parent's independent execution evidence.

## 8. Acceptance criteria and reporting

Required construction checks:

1. Declare the input schema, `K`, all affine rules, output units and discrete decoding rules before evaluating.
2. Verify every input/output bias and every residual-output constraint in stored precision. Audit complete matrices or use an analytic construction bound that includes cast/rounding errors.
3. Verify every named tensor is materialized with expected shape/dtype, finite values and actual checkpoint bytes. No random-init tensor may remain without explicit disclosure.
4. Record CPU construction, zero optimizer steps and zero backward passes separately from evaluation hardware.
5. Compare rule results to the independent symbolic formula on held-out typed inputs and decision-boundary cases.
6. Change/reset internal states, ablate the dynamic branch and alter complement weights. Rule invariance should remain; the dynamic representation should change where designed.
7. Validate streaming/chunking and scan agreement at realistic lengths, in the deployment dtype.
8. Verify HIA matches the selected operator equations and raw-head contract; serialization alone is not a native runtime implementation.

Parameter accounting must list separately:

- Physical stored scalar entries and checkpoint bytes.
- Independent mutable tensor objects and tensor aliasing.
- Entries executed by the inference graph.
- Entries with an actual causal effect on each tested readout under allowed edits.
- Explicit numerical design coefficients and deterministic formula structure.
- Independently authored facts/skills and held-out measured competencies.

If every guaranteed readout is `B E.T`, the protected tasks have the compact equivalent `Bx+b`. Running a billion-parameter complement around that computation does not change the function. This equivalence is a useful baseline and must be stated when reporting the large checkpoints. It neither prevents the complement from being a candidate state representation nor proves it is useful. A meaningful HCSN advantage needs independently specified temporal, event-driven or cross-cell tasks whose outputs depend on that representation and improve against the compact baseline.

The justified deliverable is a directly programmed HCSN architecture and fully materialized checkpoints with explicit, verified primitives. Calling it a trained general foundation model, claiming scaling improvement, or claiming RSI closure requires additional evidence beyond this theorem and construction.
