# Prospective validation scale and the cost of learning from more users

This is a design calculation under explicit sampling assumptions. It contains no
new user observations, training results, or retrospective confidence statement
about V1–V4. The input parameters below are hypothetical engineering choices.
The [calculator](prospective_budget.py) writes all 18 gain and six retention
designs to [prospective_budget.json](prospective_budget.json).

## 1. A useful update needs a positive gap after costs

Use the fixed-epoch objective and paired independent cluster gains from
[Circuit organization theory](CIRCUIT_ORGANIZATION_THEORY.md). Condition on all
information available before the current validation look. Freeze the parent,
candidate, sample size, task-cluster definition, outcome scoring, resource caps
and the way costs enter the objective. Let each new paired cluster have gain
`D_i` in the known interval `[-b,b]`, with iid conditional distribution and mean
`mu`. Costs of required inference, routing, verification, communication and
failures must be represented in that definition or charged separately.

Let the deterministic nonnegative transition charge be `A`, and let `eta>0` be
the minimum accepted gain. The true net slack is

\[
g=\mu-A-\eta.
\]

If `g<=0`, increasing the sample count cannot make the candidate truly satisfy
the acceptance objective. A lucky empirical acceptance is precisely the risk
the validation rule must control. More replicas of the same observations do
not increase the independent sample count. A gain bound inferred only from
the observed extrema is not the required known bound.

At look `t>=1`, with `K_t` frozen candidates and lifetime error budget `delta`,
allocate `alpha=delta/[t(t+1)K_t]` to each candidate. The two-sided radius is

\[
r_n=b\sqrt{\frac{2\log(2/\alpha)}{n}}.
\]

Accept only if `mean(D)-r_n-A >= eta`. The simultaneous validity argument is
the conditional union bound in the organization note. It controls erroneous
acceptance across all declared looks/candidates; it does not supply the data,
source permissions, truthful costs, or owner adoption.

## 2. A sufficient sample count for a stated chance of accepting a useful update

Suppose, as a prospective design assumption, the candidate's true slack is at
least some given `g>0`. For a specified per-candidate miss probability `beta`,
the one-sided bounded-sample inequality gives

\[
\Pr\!\left(\overline D<\mu-b\sqrt{2\log(1/\beta)/n}\right)
\leq\beta.
\]

On the complementary event, the acceptance lower bound exceeds the threshold
whenever

\[
b\sqrt{2/n}\left(\sqrt{\log(2/\alpha)}+
\sqrt{\log(1/\beta)}\right)\leq g.
\]

Therefore the sufficient integer design is

\[
n\geq\left\lceil
\frac{2b^2}{g^2}
\left(\sqrt{\log(2/\alpha)}+\sqrt{\log(1/\beta)}\right)^2
\right\rceil.
\]

This establishes conditional acceptance probability at least `1-beta` for
that candidate, if its true slack meets the assumption. It is not a claim
that the observed V4 accuracy gain equals a true population slack. It also
is not an optimal sample-size lower bound: the bounded-only inequality is
conservative, and additional valid variance/distribution information may help.
`beta` here is per candidate/look, not a lifetime guarantee that every useful
proposal will be accepted. A simultaneous power statement needs another
allocation; it must not reuse the same `beta` silently.

For illustration, set `delta=.05`, `beta=.2`, `b=1`, `K_t=4`:

| Validation look t | Assumed true slack .05 | Assumed true slack .10 | Assumed true slack .20 |
| ---: | ---: | ---: | ---: |
| 1 | 10,778 fresh clusters | 2,695 | 674 |
| 10 | 15,455 | 3,864 | 966 |
| 100 | 20,399 | 5,100 | 1,275 |

The units are frozen independent task/source clusters, not translations,
tokens, devices, repeated executions, or claimed account IDs. `b=1` is a
hypothetical normalized utility range. Actual unbounded runtime/cost or a
different horizon can invalidate it; hard execution caps or a justified
alternative tail model are required. These rows are design examples, not
predictions of user growth or a request to run that many redundant tasks.

If `A` is estimated rather than deterministic, its uncertainty consumes a
separate bound and risk allocation, or must be included in the joint paired
quantity. Treating unavailable teacher acquisition cost as zero changes `g`
and does not satisfy the stated full-cost objective.

## 3. Zero observed retention failures still leaves positive risk

For iid Bernoulli cluster-level retention failures, if all `n` observations
have zero failures, the one-sided upper bound at allocated error `alpha` is

\[
p_{upper}=1-\alpha^{1/n}.
\]

It follows from `Pr(no failures)=(1-p)^n` and is positive for every finite n.
To make that upper bound at most an allowed `epsilon>0`, the sufficient count is

\[
n\geq\left\lceil\frac{\log\alpha}{\log(1-\epsilon)}\right\rceil.
\]

| Allocated alpha | 10% failure upper limit | 1% | 0.1% |
| ---: | ---: | ---: | ---: |
| .05 | 29 zero-failure clusters | 299 | 2,995 |
| .00625 | 49 | 505 | 5,073 |

These are separate endpoint allocations, not permission to spend the full
gain budget again on retention. Defining a cluster-level failure as “any task
in this cluster regressed” differs from per-request regression probability;
the endpoint must remain explicit. Finite panels cannot establish exactly
zero population failure probability. The typed patch instead supplies an
exact numerical preservation identity on its declared inactive domain; its
semantic relationship to a desired protected domain still needs evidence.

## 4. Consequences for Cell growth and useful-work accounting

More users help when they add independent, relevant tasks and feedback, or
reduce actual execution cost. User count alone establishes none of these.
Validation burden grows with the number of inspected proposals, while small
net improvements can require many independent clusters. An organizer should
therefore screen redundant candidates using development evidence, freeze a
small candidate set, and reserve fresh validation data before observing it.
Screening on development data is legitimate; calling reused development
results independent validation is not.

Exact execution-equivalence optimization can remove a quality-estimation
question for its proven function and domain, but it still needs complete
cost measurement and correct deployment binding. Direct weight programming
can remove a fit loop; it cannot remove the evidence needed to establish that
the programmed function is useful on the intended population.

The current controlled V1–V4 work and native Circuit studies retain their
descriptive results. None of the hypothetical counts in this note is added
to the recorded experiment count or claimed as independent-user evidence.
