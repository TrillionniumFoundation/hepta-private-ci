# Source-order renewal85 input interface — DRAFT

## Status and exact change

This is a new source identity. It adds `represent85.rs` and an independent library entry; it does not change the qualified wide-dyadic core, the existing162a literal64/source_interface, c4ca law adapter, full Bellman files, or public43. It has not been compiled, formatted by a compiler tool, tested, run on a fixture, or called on private inputs. It performs no network, file, model, H, exp, optimizer or DP operation.

The new path fixes an identified source-order difference in the older reference. The162a filter computes emissions for all six slots before constructing the prior. The actual def967 renewal `NumpyPolicy.represent` constructs the prior first, advances one past tick at a time, and computes an emission only when successful history contains that due tick. Reusing the old eager helper would preserve unnecessary arithmetic and change the failure/budget prefix. The new module implements its own lazy filter. The old helper is preserved byte for byte, including its own scope limitations.

All source references and complete SHA256 values are in REPRESENT85_BINDINGS.json. That document contains85 individual output-coordinate entries, not only a dimension total.

## The original interface and order

`represent` returns the tuple **(mass33, bank9, public43)**. The separate `predict` function supplies **[public43, mass33, bank9]** to its85-to48 head input. Confusing the tuple return order with the concatenation changes the model.

The new path implements the following order:

1. Bounded metadata admission copies the actual law/controller, verifies the original33-coordinate grid, and derives the constructor's three public threshold masks. This admission performs99 finite-word comparisons and no RN arithmetic.
2. Construct the source prior with its two ordered +0.5 updates.
3. Build the successful-history dictionary after the prior.
4. For each past tick: advance mass through that tick's selected transition; when that due tick has a successful observation, construct the2x2 noise array, multiply it by confusion, select rows by coordinate>0, multiply mass by the observed column, compute exactly one contiguous33 denominator, and divide the33 words by that denominator.
5. Invoke unchanged public43.
6. Compute the learned bank, including the original current-tick forecast even when no requested horizon uses it.
7. Retain the source tuple components and copy the85 input in predict order.

No neural linear layer, tanh, sigmoid, terminal score or action selector is called.

## Field-by-field85 binding

| Input positions | Count | Exact source |
|---|---:|---|
|0..42|43|legacy36 followed by six public drives and prior distance|
|43..73|31|filtered mass at the original31 interior coordinates, in stored order|
|74|1|filtered mass at the negative endpoint, coordinate−1|
|75|1|filtered mass at the positive endpoint, coordinate+1|
|76..78|3|learned forecast at min(t+1,6), thresholds−1/2,0,+1/2|
|79..81|3|learned forecast at min(t+2,6), same threshold order|
|82..84|3|learned forecast at6, same threshold order|

The43 public entries remain the already-read source implementation:

| Public positions | Source |
|---|---|
|0,1,2|tick/6, budget/3, stored elapsed/9|
|3,4,5|stored charges, broken, pending-present|
|6|exact integer due_tick−tick, then /2; absent pending gives literal+0|
|7,8|last_symbol and stored last_reliability|
|9,10,11|latency_price, repair_price, failure_probability|
|12+4i..15+4i|duration[i]/2, reliability[i], read_price[i], read_delay[i]/2 for i=0..5|
|36..41|public drive[0..5]|
|42|public prior_distance|

Complete controller and history are retained in the input snapshot. Stored elapsed and charges are not reconstructed from tick. `history_features`'12-vector is not part of this85 interface. Future drives, durations and the known schedule are public fields; future observation outcomes, unread packet contents, hidden labels and true latent coordinates are not accepted.

## Prior and grid

The admitted source uses n_grid=31. Its linspace interior is exactly(i−15)/16 for i=0..30, followed in the model coordinate array by the two endpoints−1,+1. All grid steps and allowed distances1/8,3/8,3/4 are exactly representable.

The first source argmin is for u−distance and the second for u+distance. In this domain each has a unique zero-distance match. The corresponding direct interior indexes are:

| Distance | Positive index | Negative index |
|---|---:|---:|
|1/8|17|13|
|3/8|21|9|
|3/4|27|3|

The source indexes these31 interior positions directly into the33-vector; no+1 offset is introduced. The new module constant-folds only that proved bounded index search. It starts with33 positive zero words, then performs the two separate RN additions in the original order. This is not a claim to reproduce NumPy's allocation or argmin implementation cost.

## Lazy deployment filter

Let R denote the declared finite binary64 round-to-nearest-even operation. For selected table T at a past tick, the new reference defines each output column by

s_0=+0,
p_i=R(m_i*T_ij),
s_(i+1)=R(s_i+p_i), i=0..32.

It evaluates columns in ascending order. This is the **declared ordered33 reference**, not a proof that an installed NumPy/BLAS uses that reduction or avoids FMA. Tables and source dtype/shape/dispatch remain explicit external qualification obligations.

If no successful observation has this due tick, the source applies only the transition. Failure probability does not rescale this conditional deployment mass. A failed read is represented by controller evolution and absence of a successful history record.

If there is a successful observation, r is taken from that exact record. The typed capsule has already required its word to equal public reliability[due−1]. Both source expressions1−r are evaluated separately. The full2x2 confusion product is computed, including the column not selected by the observation. Each cell uses two RN products and one RN add. The coordinate>0 row selection returns the complete33x2 array. Only then is the observed column used in33 in-place products.

The denominator uses the declared contiguous float64 sum33 branch: first eight values initialize eight lanes;24 lane additions process positions8..31; seven balanced merges combine the lanes; position32 is one tail add; the reduction's+0 identity is one final add. This is33 RN additions total. Exactly one denominator is computed. The source does not switch to the teacher's guard-then-second-sum policy.

A finite strictly positive denominator is required before division. A zero/impossible observation returns a typed refusal with the computed mass and zero denominator retained. It is not represented as successful NumPy NaN propagation. Each successful normalization performs33 RN divisions and preserves the resulting words; there is no additional end normalization, row-sum correction, epsilon or clipping.

## Learned forecast bank, not teacher targets

After public43 returns, the source uses horizons(min(t+1,6),min(t+2,6),6). It first calculates the current forecast m@mask. It then advances a single future vector through every remaining selected transition and saves a forecast only at a requested boundary.

Each forecast contains three full33-term mask dot products. The mask contains exact+0 or1 words for coordinate>threshold. Zero products remain in the declared reduction. Replacing these dot products with a compressed selected-coordinate sum can change F64 ordering and is not allowed.

The number f(t) of forecast evaluations is4 for t=0..3,3 for t=4,2 for t=5, and1 for t=6. Duplicate requested horizons are copies of the same saved three words: (5,6,6), (6,6,6), and (6,6,6) at the last three ticks. They are not additional transitions, dot products or normalizations.

The teacher Oracle uses a different path. Its belief helper guards one sum and then computes a second denominator. Its bank invokes teacher future_mass and compressed event sums. The older literal_teacher_terminal computes a single deadline posterior and terminal scores. None of these objects is the learned bank consumed by the85 head, and this entry has no parameter that can substitute them.

## Exact homogeneous target is a different type

A homogeneous chart has33 mass coordinates and an independent b>0. Its definition does not require b=sum(m). The source deployment input instead starts from the original prior and applies rounded transitions and per-observation divisions.

Even under an exact-real relation p=m/b, one division at the end does not in general reproduce repeated RN operations. Rounded division is not a license to commute rescaling, transitions and normalization. Failure scaling(f*T^T*m,f*b) cancels in exact ratios only under its own nonzero-b premises; finite rounding and f=0 introduce further differences. A teacher terminal posterior is only a scalar and cannot supply the missing33 words.

The public input enum therefore distinguishes SourceLaw from HomogeneousChart. The latter records its34 input words and returns HomogeneousTargetIsNotDeploymentBelief with zero new RN operations. It is never automatically normalized or projected. The successful result has private fields and no public constructor from arrays. The module computes its own filter and learned bank from one immutable law borrow.

## Same-law and state provenance

The filter result is private and stores the same borrowed LawCapsule33. The learned bank consumes only that private result. Public43 is called on that law, and its returned originating_law pointer is checked before assembly. No caller can install a mass from one law and a bank from another through this API.

These type restrictions do not authenticate an external checkpoint. decode_capsule compares embedded source pins to an expected object supplied by a separately trusted controller; the original byte authentication and parser qualification remain outside this module.

For a literal successor, SourcePins.state remains the **root input provenance anchor**. It is not relabeled as the SHA of the new Controller. This entry snapshots the entire actual current controller and all history, including elapsed, charges, terminal/submitted state and pending request. Proving a derived controller belongs to a particular source action path still requires that path and fee/outcome provenance; pointer equality or a root hash alone is insufficient. No state-reachability or original-input authority flag is raised.

The family is the admitted renewal source, not the GRU branch. Capsule bounds and causal/history validation are a stricter typed subset of arbitrary Python dictionaries. Duplicate histories that Python would collapse with last-wins are rejected by the capsule path, not silently accepted as equivalent source states.

## Signed zero and numerical conditions

Every value is transported as a u64 word. Copied public fields retain their sign bit, including−0 when admitted as numerically nonnegative. Exact integer and boolean conversion produces the source words; absent pending is+0. The unchanged public43 division preserves−0/positive=−0.

The prior starts at+0. Emission1−1 returns+0. Multiplication follows the XOR sign rule for exact zero. Addition uses the literal64 RN cancellation rule rather than replacing all zeros with one sign. A normalized−0 remains−0 under a positive denominator. Coordinate and threshold comparisons treat±0 as equal. Forecasts retain the full mask products and do not drop zero terms.

A conditional source-word argument proceeds by induction over prior, past transitions, selected observations, public43 and future transitions. Its hypotheses include the declared separate RN branch, float64 operands, shape/stride/reduction assumptions, finite intermediates and positive observation denominators. Under those hypotheses each source operation consumes the same words and returns the same word; duplicate horizon copies and final concatenation introduce no arithmetic.

This proves a source-reference statement under its hypotheses, not installed NumPy/BLAS dispatch equivalence. This draft also does not prove stochasticity of the transition rows, a tolerance on row sums, exact normalization to1, model quality, inference correctness or deployment authority. Overflow, nonfinite values, zero denominator and integer/operation limits refuse with prefixes.

## Work accounting

Let t be the current tick, k the number of successful history records, p=1 when pending is present and0 otherwise, and f=f(t). The whole interface uses six transition matrix-vector operations in total: t before public43 and6−t afterward. A transition has1,089 multiplications and1,089 additions.

| Stage | RN operations |
|---|---:|
|Prior|2 additions|
|Each of k lazy emissions|2 subtractions+8 multiplications+4 additions|
|Each observed mass product|33 multiplications|
|Each single sum33|33 additions|
|Each normalization|33 divisions|
|All six transitions|6,534 multiplications+6,534 additions|
|Each of f full-mask forecasts|99 multiplications+99 additions|
|Public43|15+p divisions|

Consequently:
- additions =6,536+37k+99f;
- multiplications =6,534+41k+99f;
- subtractions =2k;
- divisions =33k+15+p;
- total =13,085+113k+198f+p, conservatively at most14,217.

The final success gate checks both RN attempted and returned deltas against this expression and checks every high-level call census. The caller's Work is cumulative and is never reset. The constant14,217 is a structural successful-call bound, not a fresh operation budget grant and not a timing measurement. Existing bit/ratio/exact-integer work remains in the caller's full Work, which must be retained on Err. Public43 has its separate nested prefix. Input copying,99 constructor-mask comparisons,33k emission-row comparisons, index construction and copies are separately disclosed, not billed as RN arithmetic.

There has been no benchmark, fixture, CPU measurement or execution. A future owner must bind an actual CPU/wall/memory/output budget; this DRAFT creates none.

## Capacity and failure prefix

The complete input snapshot has at most6,599 F64 source words:6,534 transition entries,33 coordinates,4 confusion entries,18 scalar slot words,4 scalar law words,3 scalar controller words and at most3 history reliability words. Integer/boolean/controller fields and three32-byte root pins are retained in addition. The constructor mask is99 words.

A successful call produces11+6k+f vector stages, at most33. Their primary returned words total401+141k+3f, at most836. The enforced conservative caps are48 stages and85 words per stage. The largest selected emission stage has66 words. The current reduction retains at most17 scratch words; its output vector has at most85. The complete85 candidate, three components,85 copy records, public43 prefix and caller Work are separately retained. These are logical bounds, not a measured Rust allocator/RSS or serialized-file cap.

Before each scalar call, its operator and operands are recorded. Its word or error is recorded immediately on return. During a vector operation, completed outputs, current accumulator, last product, loop location and current scalar remain available. During sum33, the eight lanes and up to nine merge/tail/identity words are saved. This does not claim a full transcript of every previously completed scalar multiplication.

Before vector finite/capacity/return gates, all computed words and a pending-return record are saved. Census distinguishes attempted, computed and returned vectors. A failure in a post-return gate cannot be reported as no computed work. Prior complete stages are never cleared. Component arrays are retained before assembly validation. Public43 failures retain that helper's original nested prefix; the parent does not pretend the helper returned successfully.

The prefix is private mutable state with a read-only view. A second call on the same prefix only marks rejected_reentry and returns PrefixReused, preserving the first result or error. A homogeneous refusal saves its own words and has no RN attempt. Scalar before/after counts and the last operation from this invocation are retained even on failure.

This is in-memory Result/prefix behavior. Allocation abort, panic, SIGKILL, elapsed-time exhaustion, original-byte fsync and whole-owner cleanup need a separately reviewed owner. This source-only library neither implements nor inherits those guarantees.

## Remaining qualification gaps

The85 source semantic implementation is now explicit and independently reviewable. Remaining work is not disguised as a passing result: Rust compilation/type qualification, narrowly necessary controls, source-to-machine arithmetic, actual NumPy dtype/stride/BLAS and sum dispatch, trusted capsule/source authentication, derived-state provenance and an execution owner are all unexecuted or external. Neural85→48→4 and terminal routes are not called here. No earlier33 homogeneous-map or43 source review is upgraded into full85 or quality qualification.
