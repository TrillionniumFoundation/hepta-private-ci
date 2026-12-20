# Joint continual study: frozen design

This protocol is fixed before development smoke or confirmation. Development seeds are disjoint from confirmation seeds. Smoke selects only the first development seed and the zero-correlation condition; it does not change the numerical protocol and cannot support a confirmation claim. No case is selected by which policy wins. The two earlier published experiments and their data remain unchanged.

## A checkable composition property

For binary logistic loss, write `ell(z,y)=softplus(z)-y*z`. Let the parent margin be `z`, and the two independently proposed changes in component margin be `u` and `v`. For any finite fixed panel define

\[
I=\overline\ell(z+u+v)-\overline\ell(z+u)-\overline\ell(z+v)+\overline\ell(z).
\]

Twice applying the fundamental theorem of calculus gives, pointwise,

\[
I=\frac1n\sum_i u_i v_i\int_0^1\int_0^1
\sigma(z_i+s u_i+t v_i)(1-\sigma(z_i+s u_i+t v_i))\,ds\,dt.
\]

Thus `abs(I) <= mean(abs(u*v))/4`. The label term cancels. This applies to both declared confirmation distributions without assuming the teacher is correctly specified. A numerical violation beyond recorded floating-point tolerance is an implementation problem, not evidence of biological superiority. Same-sign changes can add redundant confidence; opposite signs can cancel. Mixed signs across examples do not imply a fixed aggregate interaction sign.

## Failure examples and non-dominance

These are analytic examples, not selected confirmation cases. For Bernoulli labels with `p=sigmoid(1)`, the population risk is `R(z)=softplus(z)-p*z`. At parent margin 0, changes `u=v=1.5` each reduce risk, while their sum 3 increases risk. The strong sequential baseline in this study rechecks the combined objective and can reject the second change, so this example does not prove that baseline fails.

Conversely, changes `u=3,v=-2` individually increase risk while their sum 1 reduces it: an all-or-none joint proposal can pass when neither single step passes. Changes `u=1,v=-2` let sequential admission select the useful first change while joint admission rejects the pair. Neither policy dominates. These inequalities concern the Bernoulli expectation; a finite random label sample need not reproduce each inequality.

## What the gates guarantee

Both adapting arms train the same number of candidates from their own current parent pair using the same released training batch, optimizer settings and step counts. They evaluate the same four combinations on the same data. Sequential admission does not retrain its second candidate. Each accepted transition reduces the current finite-panel mixture NLL and satisfies the same absolute task-0 guard. The old panel and its initial-model anchor never change within a case.

These facts imply only a finite-panel gate property. Reusing gates creates selection bias; changing the current-task panel prevents a telescoping global-risk claim. The task-0 guard does not guarantee retention on unseen data or on tasks 1/2. Real confirmation is scored after every model trajectory and candidate pair has been sealed. Raw NLL remains unbounded and descriptive.

Confirmation checks the complete per-case seal, exact initial/history/proposal membership, current component identities and GRU optimizer identity before generating any confirmation panel. The run checks all frozen Python source hashes again before emitting its completed result. The seal is therefore checked data, not just a marker filename. These checks preserve provenance under the trusted host; they do not establish independent evaluator custody.

## Delays, task order and accounting

Warmup fits task 0. The stream is task 0, task 1, task 2, task 0, with three batches per phase. Each batch is predicted before any update at that clock; its feedback becomes available two clocks later. The final two pending batches are not flushed into training. Released training observations are actually recorded through `CellOwner.step`; adoption uses the existing `adopt` or `adopt_group`, with the unchanged observation and consumption requirements.

Each released batch uses one MEM partition and one PRED partition. Consecutive PRED episodes have explicit retained `owner.reset` boundaries and unique request IDs. The existing 128-cell capacity is unchanged. A first development smoke used one partition per episode and correctly stopped on that capacity; its failed artifacts are retained. The storage correction changes no task, seed, optimizer or gate parameter. Existing owner policy consumes all unused observations of the admitted source version, which can include earlier rejected batches; candidate training uses only the latest released batch, and consumed-observation counts are not presented as gradient-example counts.

The frozen arm shares the initial fitted models and does no subsequent candidate training. It is a practical low-cost baseline, not a claim of identical physical compute. The adapting arms have matched candidate, training-example and four-combination gate budgets. Actual dense products are counted by executed shapes; caching of component logits is identical. Parent wall/CPU, owner work, rejected proposals and confirmation scoring remain visible. Dense MAC excludes nonlinear/elementwise arithmetic, SQLite/I/O and energy. Initial fitting is performed once per case, not physically repeated for every arm.

For batch size `n`, episode length `T`, GRU input/hidden/action/output widths `d,h,a,k`, let `H=(h+a)h+hk`. The executed dense products per forward cost `n[3T(dh+h²)+H]`; one existing GRU fit step costs `n[T(6dh+9h²)+3H+1]`. The last `n` is the weighted-loss vector dot product. With direct MEM head width `f=11,k=2`, `s` SGD steps cost `(2s+2)nfk`, including the measured initial and final forward calls. Adam, clipping and nonlinear scalar arithmetic are excluded from this count. Four-combination scoring executes two pair forwards and reuses their logits; it does not charge four independent pair forwards.

At the frozen settings, each adapting arm executes 10 released-batch proposals, 80 MEM and 80 GRU update calls, 240 training examples per cell, 6,214,080 training dense MAC and 1,617,920 gate dense MAC per case. The primary denominator is the mean across phase boundaries, with introduced tasks and the two input families equally weighted within each phase; three correlation conditions are then equally weighted within each seed, and the eight confirmation seeds equally weighted. Neither the 24 conditions nor their repeated panels are 24 independent seed replications.

The implemented study exercises existing numeric operators and research-owner transitions. It does not test learned routing, physical CellSplit, serving-session migration, HIA execution, general agent tasks, or RSI. Separate-process or hidden-custodian evaluation is not claimed.

## Execution-only parallelism

The optional `--workers 2` runs independent `(seed, correlation)` cases on two
threads with one BLAS thread. Each case has its own random generators, models,
SQLite owners and output directory. Within a case the original delayed-feedback
order and every owner operation remain sequential. All training futures return
before the combined seal is written or any confirmation labels are generated.
The protocol, seeds, candidate budgets and statistical weights are unchanged.

An actual two-case regression compares serial and parallel model identities,
optimizer identities, gate decisions, pre-feedback margins, dense costs and
retained owner counts. The regression uses development seeds and generates no
confirmation panel. Per-case process-clock CPU spans overlap under concurrency;
they must not be added or treated as isolated arm CPU. Thread CPU is reported
separately, and top-level process CPU measures the aggregate process interval.
The bounded cloud runner reserves time to archive partial evidence on a timeout;
an incomplete case set cannot produce a completed scientific result.
