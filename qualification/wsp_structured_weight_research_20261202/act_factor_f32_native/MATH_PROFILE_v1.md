# Fixed-representation ACT profile with bounded F32 LoRA factors

This is a new research profile. It makes no change to the deployed candidate
filter, adapter, source, or production pointer. It is not a theorem about all
Laya weights, all representations, all PyTorch backends, or the previously
implemented ideal real-GELU interval profile.

## Bound inputs and interpretation

The input consists of the complete original five-tensor ACT slice, the current
six-tensor adapter, the scorer-only parent adapter, source witnesses, the exact
42 retained feature files, and a separately pinned capture of 42 by 256 F32
hidden words. The current ACT has rank-one A of shape 1 by 64 and B of shape 2 by
1. The reviewed resident source selects columns 0 through 63, in that order.
The upstream source defines Linear(772,256), GELU(approximate="none"), then
Linear(256,2). The feature masks have seven valid tokens and their last input
coordinate is the original F32 encoding of 7/255.

The capture runs only that fixed small head on the original act_input rows.
It saves preactivations, H256, base and current ACT readouts, and the original
saved ACT readouts for comparison. It is a new CPU backend observation; equality
with an older wheel is measured and never assumed. No backbone is loaded and
no autograd or optimizer runs. The capture binds H to inputs through the named
producer and execution receipt. The mathematical verifier treats the resulting
H words exactly; it does not independently execute or prove the GELU producer.

For each row h, let P select its first 64 coordinates. F16 base W and b are
interpreted as their exact F32 casts, hence as exact real dyadics. A candidate
has finite F32 A and B with exact Euclidean/Frobenius norms at most one. This
cap is a new interface constraint, not a property inferred from a small BA.
Every captured coordinate must satisfy |h_j| <= 2^32. Out-of-domain inputs are
rejected, not clipped. Input bytes retain signed zero identity while real
arithmetic treats its two encodings equally.

## Numerical expression profile

Each candidate readout must implement the following real expression with F32
rounding (or a more accurate operation satisfying the same bound):

    y_r = sum(j=0..255, W_rj * h_j) + b_r
          + B_r * sum(j=0..63, A_j * h_j)

The allowed expression uses each term once, permits any addition tree and
fused multiply-add, and has at most 644 rounded primitive operations per
output. The conservative accounting is 513 for the 256-term base dot plus
bias and possible output cast, 129 for the 64-term inner dot and possible
output cast, one for multiplication by B_r, and one for the final addition.
An algebraically different implementation, reduced-precision matmul,
additional transforms, or unbounded primitive count is outside this profile.

Every primitive must satisfy round-to-nearest-even with gradual underflow:

    |fl(z) - z| <= u |z| + eta,
    u = 2^-24, eta = 2^-150.

The proof assumes this expression-level conformance. Setting a PyTorch flag,
checking four scalar probes, hashing shared libraries, or observing 42 output
rows does not prove all code in an opaque BLAS/GELU backend obeys it. This
remaining conformance obligation is reported explicitly. The GELU error itself
does not enter this fixed-H theorem: all downstream claims are conditional on
the captured F32 H, with scorer and upstream representation fixed.

## Finite intermediates

The complete admitted base tensors contain only finite F16 words, so
|W_rj|, |b_r| <= 65504 < 2^16. With |h_j| <= 2^32, a sum of absolute base
products plus bias is less than 2^57. The two factor norm caps imply each
factor word has magnitude at most one. The inner dot has absolute sum at most
64 * 2^32 = 2^38, and multiplication by B does not increase it. At most 644
roundings inflate these bounds by less than 1/(1-644u) < 2, with negligible
bounded underflow terms. Every exact operand sum/product presented for
rounding is below 2^59, far inside the finite F32 range. The argument applies
to the allowed expression; it does not silently bound unrelated backend
implementation transformations.

## Exact forward-error bound

Put K=644, gamma=K*u/(1-K*u), and epsilon=K*eta/(1-K*u). For each row obtain an
integer-grid upper bound H >= ||Ph||_2 by exact sum-of-squares and exact square
comparisons, and compute the exact dyadic

    U_r = sum(j=0..255, |W_rj h_j|) + |b_r|.

Then every allowed candidate satisfies

    |computed_y_r - real_y_r| <= E_r = gamma*(U_r + H) + epsilon.

Proof: write each rounded primitive as z*(1+delta)+e with |delta|<=u and
|e|<=eta. Expand the allowed arithmetic expression along its paths. A real
base monomial or LoRA monomial meets at most K factors (1+delta), whose product
differs from one by at most gamma. Every additive error traverses only
addition and, possibly, one multiplication by B_r; |B_r|<=1. Consequently all
additive errors sum to at most epsilon. The absolute real monomial sum is
U_r + |B_r|*sum|A_j h_j| <= U_r + ||A||_2*||Ph||_2 <= U_r+H.
The inequalities (1+u)^K<=1/(1-Ku) and
(1+u)^K-1<=Ku/(1-Ku) follow from Ku<1. FMA removes roundings and is covered by
the conservative count. This argument also covers a more accurate primitive
only when it satisfies the stated bound and the operation-count constraint.

## Two different centers

Let C=BA be the unrounded exact real product, supported only on P. The two
families must be reported separately:

* Original center C_ref=0, R=||W||_F/200.
* Current center C_ref=B_current A_current, R=||W+C_ref||_F/200.

Each family restricts ||C-C_ref||_F <= R in addition to both factor caps. A
verifier may replace R by an independently calculated upper norm cap, because
this enlarges the certified set. It must compute both the center and its
radius from the bound weights. It must never substitute a caller's margin,
norm, hidden norm, center, or certificate result for these computations.

Compute the center margin exactly:

    M_ref = ((W_0-W_1) + (C_ref,0-C_ref,1)) dot h + b_0-b_1.

The row-difference perturbation has norm at most sqrt(2)*R. Thus

    computed_y_0 - computed_y_1
      >= M_ref - (99/70)*H*R - E_0-E_1.

99/70 is a strict upper bound for sqrt(2). A strictly positive exact bound
certifies action index 0 for every candidate in that particular family at
that captured row. A nonpositive bound is INCONCLUSIVE, not evidence that a
flip exists. The original and current centers, their margins, and their
radii remain separate even if both verdicts happen to agree.

## Stored matrix and deployed norm-report boundary

The deployed source forms its effective matrix by rounded F32 B@A and F32
index_add into W, then computes norms and a square root in floating F64.
That is not identical to the exact real BA sphere above. This first profile
does not claim that its ball is equivalent to the deployed norm_report.

A possible later bridge is independently typed. For rank one define
D(C)=RN32(W+RN32(BA)). On the 128 editable entries,

    ||D(C)-(W+C)||_F
       <= u*||W_P||_F + (2u+u^2)*||C||_F + sqrt(128)*(2+u)*eta.

The factor caps imply ||C||_F<=1. An exact stored-matrix ball with center
D(C_ref) and radius R_D therefore implies an exact unrounded ball of radius
R_D+E_matrix+E_ref around C_ref, where E_ref can be calculated exactly from
software-RNE reference words. This bridge still would not prove equivalence
with the current floating F64 acceptance filter without a separate bound on
that filter. It is described here for audit, not silently enabled in v1.

## Qualification and cost boundaries

Freeze source and input pins before capture. Prefer an independent private
Kaggle CPU job. An already observed AI395 CPU environment is a fallback, not
an additional capture. Capture budget is 30 process CPU seconds and 90 process
wall seconds, excluding cloud queue/provisioning. If capture fails, keep its
partial receipt and reconcile its job identity before considering a new run.
No output-dependent loosening of factor/coordinate bounds, arithmetic scope,
or capture controls is permitted.

After capture, compare an exact Python Fraction implementation and a bounded
Rust integer/rational implementation on all 42 rows and both centers. Test
typed rejection of wrong source/input/capture bindings, wrong extent,
nonfinite words, excessive factor norm, coordinate limits and noncanonical
metadata. Small synthetic controls should include an inconclusive margin and
signed-zero identity. Neither the 42 retained rows nor successful rejection
controls establish out-of-sample model quality or a useful edit. They can
establish that searching this stated ACT-only family cannot change the action
on these fixed representations, avoiding wasteful search inside that family.
