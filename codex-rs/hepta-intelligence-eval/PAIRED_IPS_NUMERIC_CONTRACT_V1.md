# Paired cluster IPS: numeric contract before native qualification

## Observed integration point

At hepta-private-ci fc25f48fb7797d66fcecfbccae9b50f191fd65dd,
hepta-intelligence-eval/src/product_runner.rs checks that candidate and baseline
rows use matching decisions, actions, logging probabilities and finalized
outcomes. It then evaluates their temporal holdouts separately and passes two
marginal intervals into MetricGateV1. This conservative interface does not carry
a confidence interval for the paired contribution difference. The new stage
below is prospective and is not connected to product promotion.

A fixed-tree keyword search is only bounded search evidence. It cannot prove
that no sampler exists elsewhere, under another name, or outside this tree.

## Frozen probability and observation contract

Let Q=2^32. Complete logging, baseline and candidate probability vectors have
nonnegative integer numerators m,b,c summing exactly to Q. Target support lies
within logging support. Before holdout outcomes are observed, freeze D in [0,Q]
and require for every legal action and every context in the intended population:

    |c_a-b_a| Q <= D m_a.

The exact projection already implemented supplies this inequality when actually
used with the genuine logging vector. Checking only observed rows does not
prove a population-wide constraint. A digest or a declared propensity does not
prove that the real action was sampled with that probability.

For one finalized normalized reward Y in [0,1] and actual chosen action A, set
X=((c_A-b_A)/m_A)Y. Then X is in [-d,d], where d=D/Q. Under consistency, correct
logging probabilities and conditional no-confounding, E[X|context] equals the
candidate-minus-baseline conditional reward. This is one-decision IPS. It is
not a trajectory-value, SNIPS, DR, calibration or model-quality result.

Both contributions must use one event: decision/action identity, chosen action,
complete support, logging vector, finalized reward, time, watermark and outcome
evidence agree. Separately qualified prediction-model inputs may differ;
paired IPS does not use them. Existing point-core validation and support floors
remain required for both target policies.

The estimand concerns the stored Q32 reward and the row-weighted, prespecified
sampling design. An earlier utility transform, another deployment population,
or a multi-step return needs its own identification and error analysis. The two
policies may be fitted jointly; their fitting must be independent of the entire
evaluation cohort under the stated conditioning.

Exact normalization also gives sum(c-b)=0 and sum(abs(c-b))<=D. Positive
probability mass is therefore at most floor(D/2), so the absolute true expected
reward change is at most d/2. A five-percentage-point true improvement requires
d>=0.10 under this envelope. This necessary feasibility bound does not guarantee
power, and does not reduce the sampled contribution range [-d,d]. Decreasing
D narrows the confidence radius while also restricting the achievable update.

## Independent-cluster inequality

Condition on independently fitted policies and all prespecified design facts.
Independent clusters g contain fixed n_g observations, total n; dependence
within a cluster may be arbitrary. Let S_g=sum_{i in g} X_i/n. Its range width
is at most 2d n_g/n. Independence concerns real clusters, not chosen labels.

Here is the exponential-moment argument. For a variable Z in [a,b], every
exponentially tilted distribution retains that support. Since (Z-a)(b-Z)>=0,
Var(Z)<=(EZ-a)(b-EZ)<=(b-a)^2/4. For its centered log moment-generating
function phi, phi(0)=phi'(0)=0 and phi'' is the tilted variance. Integrating
twice bounds phi(lambda) by lambda^2(b-a)^2/8. Multiply exponential moments
of independent cluster sums, use Markov's inequality and minimize over lambda.
Applying both signs gives

    Pr(|mean(X)-E mean(X)| >= t)
      <= 2 exp(-n^2 t^2 / (2d^2 sum_g n_g^2)).

The D=0 case is identically zero. A union bound over M prespecified comparisons
with paired family error budget alpha therefore gives radius

    r = 2d sqrt(log(2M/alpha) sum_g n_g^2 / (2n^2)).

This is Hoeffding's bounded independent-sum argument applied to cluster totals,
not a new concentration theorem. Reference: W. Hoeffding (1963), Probability
Inequalities for Sums of Bounded Random Variables, Journal of the American
Statistical Association 58(301), 13-30, DOI 10.1080/01621459.1963.10500830.
The implementation-specific probability range and rounding analysis below
are the new contract.

Cluster sizes must be fixed beforehand or conditioned upon while preserving
the stated assumptions. Optional stopping, post-outcome cluster splitting,
choosing D from observed differences, shared-training leakage and uncounted
adaptive comparisons do not satisfy this fixed-horizon theorem. A separate
absolute-quality floor needs its own allocated error budget; the paired
family budget cannot be spent a second time on that gate.

The retained point-core support/ESS checks may reject a dataset. The probability
that a returned interval misses is still bounded by the original concentration
failure event. This is unconditional control for the prespecified design, not a
claim of conditional coverage among only the accepted datasets.

## Exact Q32 center and outward radius

For stored reward numerator y in [0,Q], compute each contribution numerator
directly as RNE((c_A-b_A)y/m_A), with signed i128 and ties-to-even rounding.
Report RNE(sum of those numerators/n). Separately rounded candidate and baseline
weights, followed by subtraction of rounded IPS reports, are a different
finite arithmetic operation and are not substituted here.

Each first rounding has error at most half a raw unit; averaging preserves
that bound. Final rounding adds at most another half unit. Thus the center's
distance from the exact empirical mean is at most one raw Q32 unit.

Use x=ceil(2,000,000 M/alpha_ppm) and L=ceil(log2 x). Since x>=2,
L>=ln(2M/alpha). Set

    N=(2D)^2 L sum_g n_g^2, H=2n^2,
    R=ceil_sqrt(ceil(N/H))+8.

The existing outward radius helper provides the eight-unit guard, exceeding
the proved one-unit rounding requirement. Hence [center-R,center+R] contains
the real-valued interval. At D=0 all contributions and rounding errors vanish,
so [0,0] is exact. For nonzero D the frozen envelope remains in force even
when every observed difference is zero.

With n<=1,000,000, D<=Q, M<=1024, alpha_ppm>=1, L<=31. The numerator is below
2^66*31*10^12 < 2^111, within u128. Signed contribution products are bounded
by Q^2 and sums by nQ, within i128. Checked operations remain in the code.

## Prospective implementation and validation

The smallest native stage adds a private child module beneath existing cluster
confidence, explicit exports and tests. It returns unchanged point-core results
for both policies, the directly rounded paired point, its interval and
non-authorizing evidence. It checks exact distribution sums, complete pairing,
all legal-action bounds and exactly one assignment per observed decision.
ProductEvaluationRunnerV1 and MetricGateV1 remain unchanged in this stage.

Before qualification, cover a hand-computed point; signed sub-unit rounding;
zero-D identity; nonzero frozen envelope despite zero observed differences;
mismatched events/actions; exact-sum refusal; unchosen-action bound violations;
and row/action ordering invariance. An independent rational oracle must check
outward arithmetic at boundary values. Numeric fixtures are synthetic, not
task-return or model-quality observations.

The public hand-computed case must check both interval sides against independent
integer inequalities with D=Q/4, n=2, sum(n_g^2)=2 and L=6. This checks the new
call site's range/logarithm plumbing, beyond the existing helper's arithmetic.
The 27 helper cases use L in {5,6,31}, including the accepted domain endpoints.

Later product integration needs an explicit paired-relative metric alongside
an absolute-quality interval, both bound to the same frozen cohort. It must
retain real holdout access, sampling provenance, task-cost accounting and
subsequent authorized use. A paired interval must not be encoded as a fake
absolute candidate or baseline interval.
