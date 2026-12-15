# Statistical scope of bounded Cell-tree growth

This note treats a Cell circuit as a finite, explicitly restricted decision
tree. Internal nodes use axis-aligned comparisons on observable features;
leaves use fitted affine action heads. Birth/split/prune searches this specified
family. The family already supplies a routing language, allowed observations,
split rules, maximum size, and leaf-fitting rule. Learning a member of it is not
a demonstration of spontaneous neural organization or a general foundation
model. A strong fixed scheduler using the same observable cues belongs in the
comparison even when it beats the learned tree.

The results below are conditional mathematical guarantees. They do not certify
that an implementation has independent users, fresh data, trustworthy source
attribution, measured network costs, or unbiased real-world rewards. The
experiment's source and recorded results determine which conditions actually
hold; a theorem alone does not grant model activation or useful-work credit.

## 1. Separate proposal, selection, qualification, and final reporting

Four roles are distinct even if a research experiment uses only three of them:

| Role | Permitted use | What it can establish |
|---|---|---|
| Proposal/training groups | Fit leaf heads; generate split thresholds; choose a finite candidate family | Candidate construction |
| Development/selection groups | Select among candidates, tune a declared penalty, prune, choose a scheduler | Development performance; repeated adaptive selection needs correction for inferential claims |
| Fresh qualification groups | Compare frozen candidates with frozen references under a declared multiplicity budget | Conditional population improvement for the tested distribution |
| Final test groups | Report the already frozen procedure once | An independent estimate; a table of pointwise intervals is not a familywise qualification gate |

Repeatedly reusing development labels is allowed for model development. It
cannot simultaneously be described as a sequence of independent improvement
tests. A final test remains independent if no test labels, test errors, or
test-selected settings influence proposal, growth, pruning, baselines, or the
choice of which runs to report. Changing the algorithm after seeing test
results changes their role to development; an independent final estimate then
requires new test groups.

The sample unit is an independent generated user/episode/source group. For
group g, first average bounded per-row losses within that group; then average
the resulting group losses. Arbitrarily correlated rows within a group do not
increase the independent sample count. Equal group weights estimate the
average-group risk, which need not equal a row-weighted population risk when
group lengths differ. IDs and nonoverlapping row ranges do not by themselves
prove independence. For this synthetic setting, independent random streams
and separately drawn group-level variables supply the modeling assumption.

## 2. Declared benchmark protocol: finite-horizon empirical Bernstein gate

The circuit-growth benchmark declares 20 problem seeds and three scenarios,
each (seed, scenario) treated as a separate study. The scenarios are a
piecewise task, a piecewise-to-linear change after four rounds, and a linear
task with noise. Within a study there are eight rounds and at most four leaves.
Each policy retains a tree topology whose leaf heads are refitted from a
rolling two-batch training window. The permitted proposals use axis-aligned splits at training
quantiles and subtree pruning. This is a deliberately specified tree prior.

For each round, the adaptive policy selects one proposal using training data;
the random policy selects one at random; and the no-prune policy selects one
using training data with pruning disabled. These three proposals and their
three corresponding refitted-parent references are frozen before the fresh
qualification labels. The qualification window has 2,048 newly generated user
groups with eight rows per group. The three comparisons share these groups,
which is allowed, and the window is not reused for a later round. A policy
without a valid proposal makes NoUpdate; its reserved error allocation is not
reassigned after observing another policy's results.

The implemented loss first clips each coordinate's squared error to [0,1],
averages the two coordinates, then averages the group's eight rows. Thus each
group's loss lies in [0,1]. This is not the same objective as clipping only
after taking the whole-group MSE. For each proposal let D_g be
refitted-parent clipped loss minus candidate clipped loss, and define the
unbiased sample variance

\[
s_D^2=\frac{1}{G-1}\sum_{g=1}^{G}(D_g-\overline D)^2,
\quad G=2048,\quad \alpha=\frac{0.05}{8\cdot3}.
\]

The appropriate width-two empirical Bernstein radius and net lower bound are

\[
b_{\rm EB}=
\sqrt{\frac{2s_D^2\log(2/\alpha)}{G}}
+\frac{14\log(2/\alpha)}{3(G-1)},\qquad
L_{\rm net}=\overline D-b_{\rm EB}-0.025\,[N(c)-N(p)].
\]

The mathematical gate accepts only if L_net > 0; the code uses the stricter
research threshold L_net > 1e-10. The variance must be calculated across the
2,048 group differences with denominator G-1, not across 16,384 rows and not
with denominator G.

**Constant and direction check.** Apply Maurer-Pontil Theorem 4 to
Z_g=(1-D_g)/2 in [0,1]. Its one-sided bound on E[Z]-mean(Z) uses
sqrt(2 s_Z^2 log(2/alpha)/G)+7 log(2/alpha)/(3(G-1)).
Since s_Z^2=s_D^2/4 and E[Z]-mean(Z)=(mean(D)-E[D])/2, multiplication by two
gives exactly b_EB above. This transformation supplies the required lower
confidence bound on E[D], including the constant 14. The original theorem is
for independent, identically distributed observations; here those observations
are complete generated user groups, conditional on the frozen models and
study history. [Primary theorem](https://www.learningtheory.org/colt2009/papers/012.pdf).

**Per-study guarantee.** Conditionally on history, each of the three frozen
comparisons in each round fails its stated bound with probability at most
alpha. The union bound over eight rounds and three policies is 24 alpha=0.05.
Hence, with probability at least 0.95 within one study, every accepted
structural proposal has positive conditional expected improvement in
clipped-MSE-plus-0.025-per-leaf relative to its corresponding current refitted
parent. The three policies need not be independent. Their next-round choices
may depend on previous-round outcomes because the next qualification window
is fresh. The conditional argument integrates over that history.

This is a research decision inside the synthetic benchmark. It neither invokes
nor replaces the Chain qualification gate, and does not authorize rewards,
consensus changes, or production model activation. The mathematical guarantee
is for the stated loss and bound; ordinary floating-point evaluation is not
itself a proof of conservative directed rounding at a decision threshold.

This guarantee does **not** assert any of the following:

- A 95% simultaneous claim over all 60 (seed, scenario) studies. That requires
  an additional predeclared study-level error allocation.
- Improvement over the previously installed head before the current rolling
  refit. The refit itself is outside this structural proposal gate.
- Improvement over the initial model, fixed scheduler, or oracle phase
  schedule. Those references need their own allocated tests for such a claim.
- Monotone raw MSE or accuracy. Clipping changes the evaluated loss, and the
  leaf penalty allows a declared accuracy/complexity tradeoff.
- Old-task retention or cross-task generalization. No retention gate is
  declared. After the change to a linear task, independent old-piecewise and
  changed-axis tests must expose their own errors rather than be averaged into
  the new-task result.

Static comparisons use the same current training window and four-leaf ceiling:
one pooled affine head, a fixed four-region x0/x1 zero-threshold scheduler, and
an explicitly oracle-informed phase schedule. The oracle knows the generator's
partition and switch time and uses four leaves in the piecewise phase and one
in the linear phase. It is a strong reference with extra generator information,
not a proved population optimum or an online discovery algorithm. The fixed scheduler must remain in the results
even if the adaptive policy does not surpass it.

The final 256 fresh user groups with eight rows each are a separate reporting
sample. Final tests, changed-axis stress tests, and old-task retention reports
do not participate in proposal or gate decisions. Their seed-level descriptive
intervals are separate from the per-study gate guarantee. Reopening the gate,
changing the penalty, or selecting a different protocol after inspecting these
results would invalidate their original final-test role.

The source's `run_study` completes all `prepare_round` calls and stores model
digests before creating the role-3 qualification data. Training uses role 2;
final current-task, old-piecewise, and changed-axis panels use roles 10, 11,
and 12 only after all eight rounds. `SeedSequence` includes seed, scenario,
role, and round. `gate` averages each consecutive eight-row user before using
`np.var(..., ddof=1)`. The round-4 checkpoint is deep-copied and compared with
the final model on the same new old-piecewise panel. These code paths implement
the stated split under the synthetic generator's independence assumption;
they do not authenticate real source independence.

The `old_piecewise_task` panel is a forgetting comparison for
`piecewise_to_linear`. For `linear_noise_control`, the policy never learned a
piecewise phase, so that same named panel is an unseen-task stress test rather
than evidence of forgetting a previously learned capability.

For this declared alpha and G, log(2/alpha)=log(960)=6.86693328446. Even zero
sample variance leaves a positive radius 0.01565495294; variance 0.001 gives
0.01824454548 and variance 0.01 gives 0.02384396358. Therefore an apparent net
gain of 0.01 cannot pass this gate even with zero observed variance. NoUpdate
is retained when evidence is insufficient. The variance-sensitive theorem is
a valid predeclared alternative to Hoeffding; choosing whichever bound passes
after inspecting results would need its own simultaneous error accounting.

An independent local arithmetic check called the implemented `gate` on 2,048
synthetic constant-output groups with zero input/targets. It obtained:

| Fixture | Mean loss improvement | Leaf-penalty change | Net lower bound | Decision |
|---|---:|---:|---:|---|
| One leaf, baseline bias 0.5, candidate bias 0 | 0.25 | 0 | 0.2343450471 | accept |
| One leaf, baseline bias 0.1, candidate bias 0 | 0.01 | 0 | -0.0056549529 | NoUpdate |
| Four zero-output leaves pruned to one leaf with bias 0.1 | -0.01 | -0.075 | 0.0493450471 | accept |

These are arithmetic fixtures, not additional problem seeds or evidence of
learned growth. The third result deliberately confirms that the declared
complexity objective can accept a small predictive-loss increase.

An independent read-only audit of the completed development artifacts
(seeds 7011 and 7013, three scenarios) checked 144 recorded learner rounds:
74 actually evaluated frozen proposals, 28 acceptances, and 116 NoUpdate
outcomes including training-screen/no-proposal rounds. Every saved Bernstein
radius, net lower bound, and decision matched a separate arithmetic
recalculation. Every installed-model digest selected the candidate on acceptance
and the refitted baseline otherwise. Each study retained 19 distinct
role/round data fingerprints, and the completed-run source hash matched the
reviewed driver. The closest saved lower bound was 0.00918228310 from the
acceptance threshold. This is an implementation consistency review, not proof
of empirical coverage, independent physical users, or a directed-rounding
certificate. Development results do not constitute the separate final-seed
evaluation.

## 3. A finite candidate guarantee with fresh windows

Let H_(t-1) contain all information exposed before qualification window t.
Conditionally on this history, freeze:

- a finite candidate list F_t with M_t members;
- R_t references supporting the intended superiority/retention claims;
- S_t prespecified evaluation strata and their improvement/retention floors;
- the group aggregation rule, loss range, group count per stratum, and cost caps.

Every candidate, reference, threshold, and fitted coefficient is fixed before
the window's labels are revealed. Previous windows may influence the next
candidate list. Its size K_t = M_t R_t S_t is known before the current window;
if some comparisons are omitted, use the actual prespecified comparison count
instead of this upper bound. Selectively omitting a reference after seeing its
results is not permitted. A claim of superiority over the strong fixed
scheduler needs that scheduler as a reference; a parent-only gate does not
establish this stronger claim. The preceding benchmark uses three specified
proposal/parent pairs, not every possible candidate/reference pairing.

Within stratum s, suppose n_(t,s) new groups are independent conditionally on
history and have the same target group distribution for that stratum. Let
loss(f,g) be in [0,1]. For candidate c and reference r define

\[
D_{t,c,r,s,g}=\ell(r,g)-\ell(c,g)\in[-1,1],\qquad
\mu_{t,c,r,s}=\mathbb E[D_{t,c,r,s,g}\mid H_{t-1}].
\]

Positive mu means lower candidate loss. Choose a total error budget delta in
(0,1) and allocate

\[
\alpha_{t,c,r,s}=\frac{\delta}{t(t+1)K_t},\qquad
b_{t,c,r,s}=\sqrt{\frac{2\log(1/\alpha_{t,c,r,s})}{n_{t,s}}},\qquad
L_{t,c,r,s}=\overline D_{t,c,r,s}-b_{t,c,r,s}.
\]

**Proposition 1.** With probability at least 1-delta, simultaneously for every
window and declared comparison, mu_(t,c,r,s) >= L_(t,c,r,s). A selection rule may
therefore choose any candidate whose lower bounds exceed all its prespecified
floors. On this event, every selected candidate meets those population floors
for that window's conditional evaluation distribution.

**Proof.** Given history, each D lies in an interval of length 2. Hoeffding's
moment-generating-function bound gives
E[exp(lambda(D-E D)) | history] <= exp(lambda^2/2).
Independence, exponential Markov, and minimizing over lambda give

\[
\Pr(\overline D-\mu>u\mid H_{t-1})\le e^{-n u^2/2}.
\]

Substituting b bounds the failure probability for one comparison by alpha.
The conditional union bound over the history-measurable K_t comparisons is
delta/[t(t+1)]. Integrate over history and union-bound over t. The telescoping
sum sum_(t>=1) 1/[t(t+1)] = 1 completes the proof. Choosing a candidate after
seeing the simultaneous bounds adds no further selection error. Comparisons
may share groups and be mutually correlated; independence between comparisons
is not used. Independence of the groups within a comparison is used. QED.

The same allocation and conditional union-bound argument can use the
empirical Bernstein radius from Section 2 when its conditional i.i.d. group
assumption holds. Only the one-comparison concentration step changes. The
eight-round benchmark uses its declared finite-horizon allocation rather than
claiming that an unbounded stream was tested.

A fresh qualification window can evaluate only the development-selected winner
(M_t=1). The development search may then be adaptive and large: its outputs
are part of the past history, and the fresh groups are independent of it. A
window that evaluates all M_t candidates and chooses its own winner must pay
for M_t. Neither design may pick a winner using a window, then retroactively
pretend that only this winner was ever tested on that window.

The index t counts every exposed window, including rejected candidates and
NoUpdate outcomes. It is not reset at a successful split, a new leaf, or a new
parent. Separate studies or benchmark seeds need a separate declared study
budget if one lifetime/familywise claim is intended; for example,
delta_s=delta_lifetime/[s(s+1)] followed by the allocation above. Per-seed 95%
claims do not automatically become one 95% claim over 20 seeds.

### Distribution and stopping conditions

The distribution may change between windows: Proposition 1 then certifies
only the current conditional distribution, not arbitrary future users or old
cohorts. Retention populations need their own prespecified comparisons. Offline
action imitation also does not establish closed-loop agent performance under
states induced by the candidate's own actions.

The group count must be fixed before examining this window's losses. Repeated
peeking until a bound passes is not covered by a fixed-size calculation. One
simple conservative extension is to allocate an additional factor
1/[n(n+1)] over every possible group-count look n and union-bound over n as
well. The models remain frozen during those looks. A properly specified
confidence-sequence procedure is another option; ordinary pointwise bounds do
not become such a procedure by changing their label.

## 4. What if one development window is reused adaptively?

A second valid route is uniform control over a complete finite class fixed
without that window's labels. It is more expensive than charging only a small
list proposed independently of the window.

Suppose there are d allowed feature coordinates, at most B thresholds per
coordinate in each reachable region, and at most L leaves. Set S=dB. Thresholds
may be derived from proposal data by a fixed region-specific quantile rule;
that rule and the proposal data are frozen before development labels. For each
reachable leaf region, suppose its head is a deterministic function of proposal
data and the region, or is one of at most H such prespecified fits. Then a
simple upper bound on the number of ordered binary trees is

\[
|\mathcal F|\le\sum_{\ell=1}^{L}
 C_{\ell-1}S^{\ell-1}H^\ell,
\qquad
C_j=\frac{1}{j+1}{2j\choose j}.
\]

There are C_(ell-1) full ordered binary-tree shapes, S choices per internal
split, and at most H choices per leaf. Empty regions, minimum-support rules,
and a depth limit can only reduce this upper bound. A unique deterministic
leaf fit gives H=1. History-dependent fitting with multiple possible outcomes
in the same region requires those alternatives to be counted; the uniqueness
assumption cannot be silently retained.

For illustration only, S=18 and H=1 give bounds 19, 667, and 29,827 for L=2,
3, and 4 respectively. These are not claimed as the implemented experiment's
candidate counts.

**Proposition 2.** For n independent development groups and a class F frozen
independently of them, with probability at least 1-delta,

\[
\sup_{f\in\mathcal F}|\widehat R(f)-R(f)|\le
\epsilon=\sqrt{\frac{\log(2|\mathcal F|/\delta)}{2n}}.
\]

Consequently, every adaptively chosen pair f,p in this fixed class obeys

\[
R(p)-R(f)\ge\widehat R(p)-\widehat R(f)-2\epsilon.
\]

**Proof.** Apply both one-sided Hoeffding inequalities for losses in [0,1] to
every class member, then union-bound over 2|F| events. The pairwise statement
subtracts the two uniform inequalities and therefore remains true even when
the same labels adaptively choose both f and p. QED.

This covers arbitrary development search, including a sequence of splits and
prunes, only when every eventual model lies in the originally covered class.
Counting just the proposals actually tried after inspecting this same window
is not sufficient: their definitions may already encode information from the
labels. Continually inventing new thresholds, losses, stopping rules, or
hyperparameters from those labels changes the covered class. The strongest
simple separation is unrestricted development followed by a genuinely fresh,
frozen-candidate qualification window as in Proposition 1.

## 5. Complexity penalties, pruning, and cost are different claims

A deterministic model-size penalty can be handled exactly. For a declared
penalty rho and leaf count N(f), let

\[
J(f)=R(f)+\rho N(f).
\]

The improvement lower bound is

\[
J(p)-J(f)\ge\overline D-\rho[N(f)-N(p)]-b.
\]

Subtracting a fixed constant does not enlarge the random-variable range, so b
is unchanged. This may justify pruning under the chosen complexity objective
while allowing an explicit accuracy tradeoff. It does not prove an accuracy
increase. Accuracy-retention floors, if required, remain separate comparisons.

Leaf count is a structural penalty, not measured joules, money, network bytes,
or latency. If a utility instead includes input-dependent measured cost, its
full per-group range must be bounded before choosing a concentration radius.
For reward in [0,1] and cost in [0,C], utility reward-beta*cost lies in
[-beta*C,1]; its paired difference has range length at most 2(1+beta*C), so the
safe Hoeffding radius is multiplied by 1+beta*C. Reported cost counters without
an execution/sampling trust assumption do not establish actual expenditure.

## 6. Insufficient power must remain NoUpdate

At a required floor eta, certification needs mean(D) > eta+b. Even positive
empirical improvement can be far smaller than b. A failed gate means that the
available evidence did not certify the stated floor; it does not prove the
candidate is useless or that a superior tree does not exist. Increasing cells
or repeating correlated rows does not increase n.

For delta=0.05, the first window, two references, and one stratum:

| Frozen candidates M | Per-comparison alpha | Radius with 64 groups | Radius with 256 groups | Groups needed just for radius < 0.05 |
|---:|---:|---:|---:|---:|
| 1 | 0.0125 | 0.370052 | 0.185026 | 3,506 |
| 16 | 0.00078125 | 0.472844 | 0.236422 | 5,724 |
| 64 | 0.0001953125 | 0.516627 | 0.258313 | 6,833 |

These arithmetic examples follow the stated conservative bound; they are not
experiment results or instructions to enlarge a particular run until it
passes. Having radius below a target effect is necessary for useful precision,
not a power guarantee. In particular, when the strong fixed scheduler already
has low error, the largest possible accuracy improvement may be small.

For a candidate with true gain eta+gamma, a sufficient condition for passing
one comparison with probability at least 1-beta is

\[
\gamma>
\sqrt{\frac{2\log(1/\alpha)}{n}}
+\sqrt{\frac{2\log(1/\beta)}{n}}.
\]

The second term bounds downward fluctuation of the empirical gain. Equivalently,
n > 2(sqrt(log(1/alpha))+sqrt(log(1/beta)))^2/gamma^2 suffices for that one
comparison. Multiple required comparisons need their own power accounting.
This is an analysis, not a license to change alpha, the candidate set, the
baseline, group definitions, or the floor after inspecting failures.

When b >= 1-eta, no observed mean in [-1,1] can pass the strict floor at all.
Keeping the parent and reporting NoUpdate is then the mathematically required
outcome under this gate. Development-level improvement may still be reported
with its separate status. A tree-growth benchmark can therefore demonstrate
finite-family search behavior while leaving qualification unclosed.

## 7. Sources and status

The conditional finite-window, finite-tree counting, and power calculations
above are explicit derivations for this research protocol. They are not claims
that a new statistical method or a new neural architecture has been proved.

- Wassily Hoeffding, **Probability Inequalities for Sums of Bounded Random
  Variables**, *Journal of the American Statistical Association* 58(301),
  13-30, 1963. [Publisher/DOI](https://doi.org/10.1080/01621459.1963.10500830).
  The bounded independent-sum inequality supplies the concentration step;
  the conditional union-bound allocation is derived above.
- Cynthia Dwork et al., **Generalization in Adaptive Data Analysis and Holdout
  Reuse**, *NeurIPS 2015*.
  [Official proceedings](https://proceedings.neurips.cc/paper_files/paper/2015/hash/bad5f33780c42f2588878a9d07405083-Abstract.html).
  This primary paper explains why adaptive holdout reuse needs additional
  control and develops reusable-holdout techniques. No claim is made that the
  experiment implements its differential-privacy mechanism.
- Andreas Maurer and Massimiliano Pontil, **Empirical Bernstein Bounds and
  Sample Variance Penalization**, *COLT 2009*, Theorem 4.
  [Official proceedings paper](https://www.learningtheory.org/colt2009/papers/012.pdf).
  The benchmark's width-two lower bound is the explicit transformation shown
  in Section 2; its finite-horizon conditional union bound is derived here.
