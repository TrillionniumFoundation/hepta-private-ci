# Fixed-feature Belief risk floor from the native certificate

Status: PRE_EXECUTION_PROOF. The parent has authorized one artifact-only risk and complete-support relocation audit after source/input/resource freeze. This proof authorizes no solve, neural evaluation, value DP, holdout or checkpoint change.

## 1. Frozen premise

The 50 supported state identities are unchanged. Each has native08 captured H_i in R^49 with final coordinate one, an archived original raw-own-law binary64 soft target p_i in [0,1] distinct from one half, label y_i=sign(2p_i-1), and a strictly positive exact rational coefficient lambda_i. The independently reconstructed native trace words satisfy

    sum_i lambda_i = 1,
    sum_i lambda_i y_i H_i = 0.

The H words and p words are interpreted as exact real numbers represented by binary64. This premise was independently checked from the original native JSON and original capsule, without a second solve. It is not a claim that p_i equals the native normalized-law posterior or an unknown market probability.

Source basis:
- Recovered certificate: SHA256 7eb3e3a0a4f52743114ae2881dca334de8457477f542da0ee0f0a7fce80c7318.
- Independent direct-trace witness: SHA256 33d8285a6e06958e185d85d0b9bed8ff098f11bfea2b68a06f0f6fedbe56efcc.
- Independent RESULT: SHA256 752eace3e442c8e3f6ef9c93ceadb6fcde952c420e6a61e7170ad642342b0e1d.
- Independent source commit 13870e514e3f8d008125b18203deba1c482380f8; source seal 18e6e56f078499d271f33e7ccb6e789016019dc55d3c37359c70494a6d94049d.
- Same disclosed cohort has N=59,256 distinct states; support identities are 50 distinct rows.

## 2. A soft-target distribution induced by the certificate

Define nonzero m_i=2p_i-1 and

    Z = sum_i lambda_i / |m_i|,
    beta_i = (lambda_i / |m_i|) / Z.

Every beta is a positive rational and their exact sum is one. No coefficient is fitted. Since (p_i-1/2)/|m_i| = y_i/2,

    sum_i beta_i (p_i-1/2) H_i = 0.

The final bias coordinate additionally gives sum_i beta_i p_i = 1/2. This is a deliberately certificate-induced distribution. It must not be mislabeled as the original uniform, deployment or occupancy distribution.

## 3. Exact global logistic-risk optimum on that distribution

For an arbitrary real affine logit z_i=H_i dot w and its ideal real logistic readout, define natural-log soft-label cross-entropy

    L_beta(w) = sum_i beta_i [log(1+exp(z_i)) - p_i z_i].

This is a convex differentiable function of w. At w=0,

    grad L_beta(0) = sum_i beta_i (1/2-p_i) H_i = 0.

Therefore w=0 is a global minimizer and inf_w L_beta(w)=ln(2). This conclusion allows every real w; no particular training algorithm, norm ball or local optimum is assumed. A uniqueness claim would need an additional rank argument and is unnecessary here.

An unrestricted finite lookup returning p_i has cross-entropy sum_i beta_i h(p_i), where h is binary entropy and 0 log 0 is defined as zero. Thus every affine-logit head has excess cross-entropy at least

    D_beta = ln(2) - sum_i beta_i h(p_i)
           = sum_i beta_i KL(Bern(p_i) || Bern(1/2)) > 0.

In fact this is the exact optimal excess on this reweighted support, achieved by zero logits. It is a statement about fitting the archived soft targets, not proof that zero logits improve the original model objective or any policy value.

## 4. A strictly positive exact rational lower bound

Let d(p)=KL(Bern(p)||Bern(1/2)). For 0<p<1,

    d(1/2)=d'(1/2)=0,
    d''(p)=1/[p(1-p)] >= 4.

Integrating the second-derivative bound on either side of one half gives d(p)>=2(p-1/2)^2; continuity extends it to p=0 or1. Hence

    r = 2 sum_i beta_i (p_i-1/2)^2
      = (1/(2Z)) sum_i lambda_i |m_i| > 0

is a rational lower bound on D_beta. The second expression follows by cancellation and provides an independent exact identity for an audit. No approximate logarithm is needed to certify r or its strict positivity. A proposed audit should save both formulas and require exact equality.

This does not claim that r equals D_beta; the exact entropy gap is generally larger. Optional decimal renderings must be distinguished from the exact numerator/denominator, and are not required for the proof.

## 5. Transfer to a declared finite data weighting

For any head, each per-state excess soft-label cross-entropy KL(p_s||sigma(H_s dot w)) is nonnegative. Let beta_max=max_i beta_i. Then

    sum_{all N states} KL_s
        >= sum_{support} KL_i
        >= (1/beta_max) sum_{support} beta_i KL_i
        >= r/beta_max.

Consequently the full disclosed cohort's uniform mean KL regret is at least

    r_uniform = r/(N beta_max) > 0.

This is a valid lower bound on the original full uniform mean fitting regret against these archived targets; it does not relabel beta as uniform. It may be numerically small and need not explain the measured model's actual error. No value is asserted until the fixed artifact computation is frozen and run.

For another fixed normalized nonnegative weighting mu, define

    c_mu = min_{i in support} mu_i / beta_i.

Then sum_s mu_s KL_s >= c_mu r. If any support has zero mu, this argument gives the trivial bound zero. A candidate-dependent occupancy is not a fixed mu; a uniform positive lower bound would need to be established separately over that policy family. Nothing here lower-bounds root utility regret or rules out continuation improvements.

## 6. Limits that remain explicit

The argument fixes the captured native H. It does not prevent body changes, skip inputs, nonlinear readout extensions, or a different physical model from improving representation. It concerns ideal real affine logits and logistic arithmetic; the existing exact certificate does not exclude arbitrary binary64 reductions that exploit rounding. It uses original archived raw-law soft targets, not an unqualified native-normalized target substitution.

A positive uniform KL floor does not compare the current checkpoint with edited/trained candidates, prove an economic payoff defect, or imply that every further training step is wasted. It identifies a specific approximation limit for the fixed-feature real affine-logit family.

The risk calculation consumes the already audited50-word/label/coefficient witness and the fixed N. The separately defined terminal relocation reads the existing complete native/capsule cohort. Both perform only artifact parsing and exact rational arithmetic. Source and input hashes, exact formulas, resource limits and exclusive output are frozen before the single audit.

## 7. Complete native terminal-only relocation, separately gated

This second question is independent of the risk floor. Preserve all 50 original supported H words, labels and lambda coefficients. Search the entire already disclosed 128-world native08 trace/capsule join for a terminal-only destination with bit-exact H49 and the same original archived label. The key intentionally excludes legal mask: the readout is a function of H, while every destination must independently satisfy mask[0]=mask[4]=mask[5]=true and mask[1]=mask[2]=mask[3]=false.

For each original support choose the lexicographically first (world ordinal, original state index) eligible destination. Count every eligible match, but do not change a support, coefficient or label and do not search a new combination. Different supported rows may share a destination if their H and label are identical; all 50 coefficients remain in the exact sum. Preserve every missing support.

Verify the destination's actual archived terminal payoff words as (0,-m,+m) at actions (0,4,5), with m!=0 and sign(m)=y. The numeric payoff words, not a channel nickname, define the proof. Require exact dyadic equality of the negative/positive pair and exact zero STOP. Those are the original raw-payoff graph's values; no native normalized payoff substitution is allowed.

Only if all50 are found does the same exact dependence apply to the relocated terminal states. For any ideal real affine logit z=H dot w and an ideal odd strictly increasing terminal map f with f(0)=0, scores (0,-f(z),+f(z)) and STOP-first tie selection, choosing the best terminal direction at every destination would require y_i z_i>0 for every support. The exact nonnegative dependence forbids this. At a failed row the policy either submits the wrong direction, with regret 2|m_i|, or chooses STOP at zero, with regret |m_i|. Thus the maximum terminal-state regret is at least min_i |m_i|>0 across these selected destinations.

The statement is conditional on the ideal readout and actual raw payoff contract; it excludes no arbitrary F64 head program, does not constrain normalized-law regret, and is not a root-value lower bound. If any support lacks a destination, the full-support transfer is NOT_ESTABLISHED; no subset certificate or terminal-policy impossibility is claimed. The risk-floor calculation may still independently succeed.

## 8. One bounded artifact-only execution

The concrete audit authenticates all257 capsule members and all128 original native08 trace files, reconstructs all59,256 state identities and masks, and independently rechecks the fixed50 original words/labels against the already audited witness. The only new arithmetic is exact Fraction rescaling and multiplication/summation. There are zero new solves, optimizers, neural or readout forwards, Bellman DPs, checkpoint modifications or worlds.

The result separates the risk proof from full-support terminal transfer. Complete private witnesses retain every coefficient, beta, source row, destination or missing flag; public output contains only approved aggregate counts and scalar bounds. Exact rational values are authoritative; approximate decimal summaries cannot determine acceptance.

All source, input, resource and one-attempt identities are frozen before execution. Failure prefixes are retained. The original native strict-word mismatch versus NumPy is not altered, and no fresh512/final1024 data is accessed.
