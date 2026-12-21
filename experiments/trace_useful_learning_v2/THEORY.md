# Context versions and source-bound online learning

This note supplies the version-transition argument referenced by
[NATIVE_CONTEXT_FILTER.md](NATIVE_CONTEXT_FILTER.md) and specifies the remaining
connection between observed trajectories and numerical learning inputs. The
filter and ridge/artifact adapters already exist on the research branch; the
row-admission contract below is a proposed integration contract, not an implemented
capture, training-permission or installation service.

Source inspected for this note: `69be5a4083944f4bed5c1cc6077933b006afd23b`.
The established fixed-feature regression and distributed-statistics results remain
in [the V1 theory](../trace_useful_learning_v1/THEORY.md).

## 1. What a context posterior summarizes

For fixed ordered heads `f_0,f_1`, common Gaussian variance `sigma^2`, symmetric
context-switch probability `q`, exogenous visible features and equal initial prior,
the native filter implements

\[
 z_t=T_q(z_{t-1})+L_t,
 \qquad
 T_q(z)=\operatorname{logit}\{q+(1-2q)\operatorname{sigmoid}(z)\},
\]
\[
 L_t=\frac{\|y_t-f_1(x_t)\|^2-\|y_t-f_0(x_t)\|^2}{2\sigma^2}.
\]

Thus `z_t` is a sufficient filtering state for *this fixed probabilistic model*.
It is not a model-independent encoding of the observations. Predicting the next
event uses `T_q(z_t)` before combining the two next-event head outputs, as the
native `predict_next` method already does.

All statements assume the supplied targets have the declared numerical meaning.
A teacher action, a Bernoulli label and an independently observed numerical return
do not become interchangeable because each can be represented by a scalar.
The Gaussian likelihood is a specified observation model, not a calibration
claim for arbitrary language or agent outcomes.

## 2. A complete native state can lose information needed after a head edit

**Proposition.** There is no universal deterministic conversion from the existing
`TwoCellFilterStateV1` and a new pair of heads to the posterior obtained by replaying
the complete old observation history under those new heads.

**Proof by construction.** Use one feature, one output, `q=0`, `sigma=1` and equal
initial probabilities. The old heads are the distinct constant functions
`f_0(x)=-1` and `f_1(x)=1`; the new heads are `g_0(x)=-x` and `g_1(x)=x`.
Their values and coefficients are exactly representable in the native Q24 bounds.
Use the same deterministic feature sequence for both histories:

| Event | Feature `x` | Target in history A | Target in history B |
| --- | ---: | ---: | ---: |
| 1 | 1 | 1 | -1 |
| 2 | -1 | -1 | 1 |
| 3 | 0 | 0 | 0 |

For the old heads, each log-likelihood ratio is `-2y`, so both final log odds are
`-2 sum(y)=0`. Both histories contain three observations. Give their identical
third event the same request, input, feature, target, sequence and profile identity.
The final event digest is then identical without any collision assumption.
Consequently every field in the exported native state is identical: old profile,
observation count, last event digest and posterior log odds.

For the new heads, the log-likelihood ratio is `-2xy`. Replaying history A gives
`z_A=-4`, while history B gives `z_B=4`. At the next feature `x=1`, the predictive
means are respectively

\[
 1-2\operatorname{sigmoid}(-4)=\tanh(2),\qquad
 1-2\operatorname{sigmoid}(4)=-\tanh(2).
\]

Their approximate values are `0.9640275801` and `-0.9640275801`. Identical input
states cannot be deterministically converted to two different correct answers.
This proves the proposition. The argument does not require degenerate identical
old heads, floating-point saturation, unknown feature likelihoods or a head-ID
collision. The old model merely discarded an observation interaction that the
new model needs.

The information-loss result concerns exact reinterpretation of historical data.
A fresh filter with an explicit prior remains a valid *new* process; it should
not be described as exact replay or preservation of the old posterior's meaning.
Keeping both old and new immutable versions is also valid when future requests
select the appropriate version and maintain separate recurrent states.

### Special cases where a conversion is possible

An unchanged transition law, initial prior and complete likelihood-ratio function
permit reuse. Under the symmetric transition model, exchanging both context
labels permits `z -> -z`, provided the ordered heads and all associated semantics
are exchanged too. These are mathematical conditions to verify, not reasons to
infer compatibility from equal dimensions or generation numbers.

For `q=0` and a fixed shared feature vector `v` including bias, richer statistics
can support new affine heads. Let `W_s v` be the output mean and retain

\[
 G=\sum_t v_tv_t^\top,\qquad H=\sum_t y_tv_t^\top.
\]

With common variance, the exact final log odds under any compatible head pair are

\[
 z_n=z_0+\frac{\operatorname{tr}((W_0-W_1)H^\top)}{\sigma^2}
 +\frac{\operatorname{tr}(W_1GW_1^\top-W_0GW_0^\top)}{2\sigma^2}.
\]

This follows by expanding the squared residuals; the `sum ||y_t||^2` terms cancel.
It is a result for a static latent context. The current filter does not retain
these matrices or expose a state-import operation.

For `q>0`, aggregate moments generally discard necessary order. Two likelihood
sequences `(a,0)` and `(0,a)` have the same sum but final log odds `T_q(a)` and `a`.
For `a>0` and `0<q<=1/2`, these differ. For example, `q=1/8,a=2` gives approximately
`1.2985913167` and `2`. Equal multisets of observations therefore do not generally
permit exact replay of a switching-context model.

A feature-version change also needs its own derivation. If the *actual* new
augmented features satisfy `v'=A v` with a known fixed matrix, then
`G'=A G A^T` and `H'=H A^T`. An arbitrary new tokenizer, nonlinear encoder or
normalization has no such automatic conversion. Retaining old moments does not
recover information that the old representation discarded.

## 3. Version transitions in the current implementation

The native profile binds the ordered head digests, learning contract, generation,
noise, hazard and observation cap. `TwoCellContextFilterV1` has no setter or wire
restore, so a caller cannot transplant the returned state into a different head
pair through the present API. That behavior is consistent with the proposition.

The host should make a head/encoder transition explicit:

1. Freeze the complete candidate, its actual parent and semantic profile.
2. Choose either a new prior/reset, authorized ordered replay, or a separately
   justified sufficient-statistic conversion with an exact compatibility rule.
3. Create a separate candidate state. Keep it apart from the active parent's
   recurrent state, cache, feature batch and in-flight work.
4. Evaluate the complete policy, including the chosen state-transition procedure.
   A head-only loss improvement does not evaluate a changed recurrent policy.
5. Hand qualified immutable bytes to the existing selection/installation owner.
   Preserve the predecessor needed for rollback and bind restored state to it.

Replay must exclude withdrawn observations and use permissions valid for the new
training purpose and parameter target. If exact authorized replay is unavailable,
record that limitation and reset or reject the proposed transition. Resetting a
posterior alone does not remove withdrawn data from already trained parameters;
the artifact lineage and withdrawal owners still have their separate work.

## 4. From a captured trace to an admitted numerical row

`HeadStatisticsV1` binds sample identities, the numerical learning contract and
exact moments. `CellHeadRidgeLearnerV1` consumes that immutable snapshot and
`CellRidgeArtifactV1` connects its output to the actual artifact owner. A numerical
snapshot digest identifies the supplied solver input. It cannot establish who
authorized its raw source or how a feature/target was constructed.

The missing integration should use existing source, Replay and artifact owners.
The following fields describe the required relation; they are not new authority
objects implemented by this note.

| Layer | Required immutable binding | Required owner check |
| --- | --- | --- |
| Observed record | Source owner, record ID/revision, episode/event order, teacher version, actual captured content reference | Capture is genuine within the admitted source scope; completion is not a success label |
| Replay use | Existing grant/policy revision, allowed purpose and parameter target, source cut and withdrawal frontier | Actual owner admits this record for this training use at the consumption boundary |
| Feature row | Stable row ID, source-record references, encoder/tokenizer/preprocessing version, normalization, feature schema | Pinned feature construction runs on admitted bytes; derived features inherit source restrictions |
| Target row | Target schema/units, action ordering, label-production version, evidence owner and source references | Teacher imitation, user correction and independent outcome labels remain distinguishable |
| Numerical shard | Contract, disjoint row identities, row-admission manifest, exact moments and aggregation rule | Every included row has a complete admitted source relation; omissions and duplicates are rejected |
| Candidate artifact | Actual parent bytes/generation, numerical snapshot, source lineage, full encoder/head/router/state profile | Existing publisher verifies the parent and current withdrawal state; later selection is explicit |

The row-admission manifest should retain a bounded mapping from each included row
to the necessary source references and feature/target producer versions. It can
keep private source bytes with their owners and publish only authorized immutable
references. An opaque identifier or summary is not itself a permission grant.

For a shard with rows `I`, let `S(i)` be all data sources actually used to construct
row `i`, including its target. Let `S_parent` be the verified parent's lineage.
The derived artifact's required dependency closure is

\[
 S_{child}=S_{parent}\cup\bigcup_{i\in I}S(i),
\]

alongside the numerical snapshot and producer identities. If the implementation
stores a dataset identifier instead of enumerating these sources, the source owner
must resolve that immutable dataset to its member sources and propagate withdrawal
through that relation. A hash of a moment matrix must not silently replace that
relation. The existing V2 artifact limit of 64 distinct dataset inputs remains a
real bound; compaction needs an admitted lineage-preserving dataset mechanism.

Admission should use a frozen source cut and revalidate at fitting/publication and
current use as required by the existing owners. If a withdrawal arrives between
validation and publication, the candidate must fail current admission or be made
unavailable through the owner's existing invalidation transaction. Retry of a
historical publication acknowledgement is a historical fact, not fresh permission
to load or execute the artifact.

For distributed merging, disjointness means distinct underlying admitted rows,
not simply different machine-local IDs. Repartitioning or retrying the same row
must preserve its identity. Semantic near-duplicates and multiple identities under
one controller require additional contribution policy; numerical equality or a
content identifier alone does not decide fair reward.

## 5. Evaluation and concrete completion conditions

The [closed-loop simulator protocol](closed_loop/PROTOCOL.md) correctly separates
teacher-state agreement from student-induced state distributions and compares
each complete candidate with its actual installed parent. Its exhaustive 697-task
population supports claims about that specified finite environment. It supplies
no evidence of real trace permission, hidden teacher states, language-model
representation learning, independent participants or public-network reward.

The source-to-row integration closes only when one reproducible run demonstrates:

- Real observed records and the existing Replay owner produce every numerical row
  used by the fitter, with reconstructible producer versions and source membership.
- A withdrawn ancestor, a changed encoder/action schema, a duplicate source row and
  an interrupted publication each take the intended existing rejection/recovery path.
- The actual artifact owner publishes and cold-loads the successor bytes, and its
  current source checks remain effective after restart and a later withdrawal.
- A separate complete-policy evaluation supports any claimed useful update, with
  matching data/resource budgets and retained rejected candidates.
- Selection and installation use the qualified actual parent/candidate pair; a
  model switch resets or replays recurrent state according to a recorded rule.

The algebra above was checked with direct scalar calculations: both old histories
produce log odds zero; the new histories produce `-4` and `4`; the ordered-hazard
example gives the two distinct values stated above. These checks substantiate the
counterexamples. They do not execute or qualify the proposed source-admission
contract, and this document changes no production code or runtime authority.
