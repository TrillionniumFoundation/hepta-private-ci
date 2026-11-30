# Two PRICE-layer exclusion in an explicit real/hybrid family

## Result and scope

For the 32 retained historical PRICE training rows, the current model classifies 1 row correctly. All 31 currently incorrect targets are unreachable in the enlarged mathematical family defined below. Each excluded row has at least one competitor with a strictly positive certified score gap over every allowed edit in that family.

This is an exact bound on a stated real/hybrid problem. It is not a uniform certificate for the original binary32 GPU kernels, a claim about held-out data, or a claim that the entire model cannot be repaired. The cached LayerNorm inputs, frozen biases, unedited hidden coordinates and original parameter anchors are part of the contract.

The same completed diagnostic localizes two previously observed ACT envelope violations before GELU: the original pre-GELU and post-GELU stored words are identical at each violating coordinate, while the pre-GELU value is already outside the ideal real-linear confidence box. The original GPU/head outputs were captured earlier; this diagnostic did not execute a new neural forward.

## Enlarged family

Let W1 be the stored parent first-layer effective matrix and w3 the stored parent final row. Treat their finite binary32 words as exact dyadic real values. Let lambda be the exact binary64 value of the Python literal 0.005.

The first four rows may receive an arbitrary real perturbation Delta W1 satisfying
\[
\|\Delta W_1\|_F\leq\lambda\|W_1\|_F.
\]
The rank-2 factor restriction is relaxed. The last row may independently receive any real perturbation delta w3 satisfying
\[
\|\delta w_3\|_2\leq\lambda\|w_3\|_2.
\]
The original coupled global norm budget is also relaxed. Thus exclusion in this family covers its smaller coupled real-domain subset; it does not certify the stored floating implementation of that norm.

For every option, the input to W1 is the original cached LayerNorm output. The first four hidden coordinates use exact real GELU. The other 764 hidden coordinates remain their original stored binary32 activation values. First-layer biases remain fixed and the common final bias cancels in score differences. Cross-option coupling is further relaxed to independent scalar intervals.

## First-layer intervals

Decode every finite binary32 word as an integer times 2^-149. Then the exact linear preactivation center c has unit 2^-298, including the fixed bias shifted by 149 bits. If S1 is the integer squared norm of the full parent W1 and Su is the integer squared norm of an option input, define
\[
R=\left\lceil\sqrt{\lambda_n^2 S_1 S_u/\lambda_d^2}\right\rceil,
\qquad\lambda=\lambda_n/\lambda_d.
\]
The code uses integer `isqrt` and verifies both ceiling inequalities. Every editable real preactivation lies in [c-R,c+R] times 2^-298.

For all real t,
\[
\operatorname{ReLU}(t)-2/5\leq t\Phi(t)\leq\operatorname{ReLU}(t).
\]
For positive t, t times the Gaussian upper-tail probability is at most the density at t, which is at most 1/sqrt(2*pi)<2/5; negative t follows by symmetry. This argument does not assume GELU is monotone.

Consequently, an interval [lo,hi] is enclosed by
\[
[\operatorname{ReLU}(lo)-2/5,\operatorname{ReLU}(hi)].
\]
The implementation stores these endpoints as integers in units 1/(5*2^298).

## Final-layer exclusion

For a fixed competitor and target, form a box for d=h_competitor-h_target. The four edited coordinates use the interval differences; the other 764 coordinates are fixed. Let
\[
g=\min_{d\text{ in box}}w_3^T d,\qquad
M=\sum_j\max(|d_j^{lo}|,|d_j^{hi}|)^2.
\]
The minimum g is the sum of per-coordinate endpoint minima. For every allowed final-row edit,
\[
(w_3+\delta w_3)^Td
\geq g-\lambda\|w_3\|_2\sqrt M.
\]
Hence a target cannot win against that competitor if
\[
g>0,\qquad g^2>\lambda^2\|w_3\|_2^2 M.
\]
Both predicates are evaluated by exact integers. Positivity is checked before squaring. Equality is not an exclusion certificate. In the common integer scales, all powers of two and factors of five cancel from the squared comparison; no float tolerance is substituted.

Every option/competitor and all 32 rows were processed. The public CSV records every row's classification flag and retained private witness hash. The private per-row witnesses contain the actual vectors and exact integers and are intentionally not published.

## Completed validation and work

The unchanged owner authenticated the original row/rank mask from a pinned PROFILE AST, verified earlier complete source/head receipts and exact activation identity, and rechecked source/input versions at completion. The original first four observed activations lie in all computed outer boxes; that observed membership does not prove a uniform counterfactual floating bound.

Completed work: 896 exact PRICE partial dots, 688128 scalar products, 224 integer square-root ceilings and 192 exact margin comparisons. ACT localization used 514 partial/full exact dots, 395272 scalar products and two independent Fraction dots with 1544 products. The run decoded 1135116 stored binary32 words. There were zero new encoder calls, complete head calls, Torch imports, gradients, optimizer steps or parameter edits.

The retained qualification includes 12 exact binary32 decode cases, 3 nonfinite refusals, 6 independent Fraction predicates and 10 independent square-root ceiling controls. Recorded CPU was 0.467145168 seconds and wall time 0.517966655 seconds.

## Publication and limits

`owner.py` and `integer_reference.py` are byte-for-byte copies of the completed sources, not a rewritten experimental method. The original protocol is retained unchanged. The public result projection retains counts, domain, claim boundaries and diagnostic flags while omitting private vectors, raw checkpoints and host paths. Source and private-input commitments appear in `EVIDENCE.json`.

The original execution requires separately retained private `FROZEN_INPUTS.json` and its bound artifacts. This publication cannot independently reconstruct the actual row witnesses without those inputs and does not pretend to do so. No additional diagnostic run or synthetic model experiment was performed for publication.

Edits to the encoder, LayerNorm, biases, other hidden rows or a larger budget are outside this exclusion. So are changing representation, varying the data distribution, and relying on floating cancellation paths not covered by the declared hybrid domain. The separate RowLoRA counterexample demonstrates why materialized BA alone cannot close that floating-path gap.
