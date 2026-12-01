# Fixed four-task arithmetic and counterfactual proof

Status: source proof for a new public finite fixture; no forward, Boolean-label or writer execution.

## 1. Parent construction and common outer layers

Let P select coordinates [2,0,1] and C select [1,2,0]. Let D have rows
e1-e2, e2-e1, e1-e3, e3-e1, e2-e3, e3-e2.

Parent A has W1=P, W2=D P^-1; parent B has W1=P, W2=D C P^-1. The first bias and middle bias vanish. On nonnegative binary inputs ReLU(Px)=Px.

The original readout is (-1,-1,0,0,0,0,1) in row0 and (1,1,0,0,0,0,0) in row1. It therefore returns (1-s,s), with s=XOR(x1,x2) for A and s=XOR(x2,x3) for B.

Within each encoding, both parents use exactly the same first-layer permutation and same transported original readout. Their middle matrices differ only by coordinate/permutation structure. D and DC have the same full multiset of entries: six +1, six -1 and six0. First-layer/zero-bias/readout transport also preserves their parameter-word multisets. No scale or arbitrary nonlinear coordinate transform is used.

For encoding (A_j,B_j), W1'=A_jP, W2'=B_jW2 A_j^-1, V'=VB_j^-1. Permutations commute with ReLU. This is an exact rational construction; the F32 claim below separately proves representability of the operations.

## 2. Counterfactual necessity of reading the changed middle layer

For the same encoding, h2,B(x)=h2,A(Cx). A fixed common readout F would thus obey fB(x)=fA(Cx).

The target is t(x)=XOR(x1,x3), with the declared physical input and output meanings. If F solved both tasks on all8 inputs, then t(x)=t(Cx) throughout the domain. At x=(0,1,0), Cx=(1,0,0), and the two target values are0 and1. This contradiction holds for any common readout function, not only the restricted linear one.

It excludes a fixed middle-blind head across the counterfactual pair. It does not certify which internal reasoning process an editor used, and it does not exclude an editor using an already known family-specific compiler.

## 3. Independent target and transparent compiler

The Boolean oracle uses bit inequality directly, not matrix weights. The target table is built once; each parent table is built once.

The compiler verifies the shown W1 is a nonnegative permutation with zero bias, computes shown W2*W1, and locates the rows e1-e3 and e3-e1. For binary a,b,
ReLU(a-b)+ReLU(b-a)=1 if a differs from b and0 otherwise.
Giving these two features weights -1 in output0, +1 in output1, with biases1 and0, attains the requested logits. Its constructor reads neither the secret reviewer identity nor the canonical encoding key. The evaluation still independently checks it over all8 inputs.

The compiler is specifically designed for this restricted architecture and target family. It is not evidence of a generic compiler or a fair specification-vs-examples training comparison.

## 4. Allowed coefficient grid and parameter words

Every allowed dyadic coefficient with reduced denominator at most256 is exactly q/256 for an integer q. Absolute coefficient at most16 is equivalent to |q|<=4096. Zero uses canonical +0; negative-zero JSON numbers are rejected.

For q!=0, let L be the binary bit length of |q|. The normal binary32 exponent is L-1-8, and the mantissa is
|q| * 2^(24-L) - 2^23.
Here1<=L<=13, so the exponent is between-8 and4 and all calculations are exact bounded integers. This constructs the exact parameter word without casting or performing a model forward. The canonical storage is little-endian row-major W1,b1,W2,b2,readout, totaling50 words=200bytes.

## 5. Exact arithmetic transfer on the complete domain

All inputs and W1 coefficients are0 or1; W1 is a permutation. First-layer preactivations and activations are therefore0 or1. Every effective middle row is a difference of two distinct physical inputs; its preactivation is in{-1,0,1} and ReLU output in{0,1}. The implemented small dense loop may transiently encounter other small integer partial sums, all bounded by3.

The readout multiplies six such hidden values and one constant1 by coefficients q/256. Each product is exact on the 1/256 grid. A partial sum of at most7 terms has integer units n=256s with
|n|<=7*4096=28672<2^24.
Every integer of that size, scaled by2^-8, is exactly representable in normal binary32 or zero. Each multiplication and every addition therefore has an exactly representable result. With RN binary32, no rounding error occurs at any stage. There is no overflow, nonzero subnormal or underflow. Fixed multiplication and addition order initializes accumulators to+0; ReLU explicitly returns+0 on nonpositive input. Signed zero cannot affect the functional equality criterion.

This is stronger than merely bounding the final logit, because it bounds every intermediate product and partial sum. It covers every legal submitted coefficient vector on the fixed domain, including incorrect candidates; it does not rely on a preferred baseline head. The exact evaluator checks the binary hidden range and every partial-sum bound while performing the planned forwards.

The transfer claim is conditional on actual use of the specified binary32 operations and rounding. It is not an observed hardware F32 call, does not certify a TF32/stochastic-rounding path, and does not generalize to other input domains or nonlinear encoders.

## 6. Budget, scoring and limitations

Four tasks times eight inputs times parent/candidate/baseline is96 planned exact forwards when all candidates are well formed. A malformed reply or abstention contributes no candidate forward and is a failure, giving64+8v completed forwards for v valid candidates. The24 Boolean labels are computed once, not once per encoding.

Each full forward has9 first-layer products,18 middle-layer products and14 readout products:41 total, with41 additions and9 ReLU operations. Thus96 forwards use at most3936 of each product/add and864 ReLU operations. Four compiler matrix compositions use216 products and216 additions; they are not omitted from cost. Byte encoding, JSON parsing, hashing and source/prompt creation are extra real work and are recorded separately, with unknown CPU explicitly null.

Complete finite-domain correctness is the primary claim. The four deterministic coordinate encodings/counterfactuals are not independent random worlds. No fresh-distribution success rate, financial benefit, original Hepta repair, secure information isolation or proof of an editor's private reasoning follows.
