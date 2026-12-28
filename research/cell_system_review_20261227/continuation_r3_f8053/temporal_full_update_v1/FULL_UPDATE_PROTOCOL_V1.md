# Complete-gradient constrained native update, v1

## Status and chronology

This new protocol is formed after the complete 37,212-coordinate credit qualification and before any full-update model, candidate or native measurement. The earlier `update_v1` protocol and its 8,320-coordinate results are unchanged. The full-credit designs and thresholds are unchanged. No ordinary runtime integration, online RTRL, full-history derivative, autonomous deployment or RSI result is claimed.

The update reuses the qualified full-network continuous reverse derivative evaluated with the existing Q40 arithmetic. It does not differentiate integer rounding, replace credit with a local neuron score, reconstruct gradients from NDU numbers, or change fixed-point format.

## Objective, mask and candidate

For a fixed initial state `s`, reset/event sequence `x` of length `1 <= T <= 16`, and all seven four-coordinate targets `y`, use

\[
L(\theta;s,x,y)=\frac1T\sum_{t=0}^{T-1}\frac12\|h_t(\theta;s,x)-y_t\|_2^2.
\]

The residual multiplier is the exact binary64 constant clarified in full-credit v1. The scalar/RMS formulas, canonical parameter order, state order, reset rules and one final division by T remain unchanged. Initial state may be any state admitted by the original `[0,Q]` bounds. It is a fixed boundary condition; no parameter dependence of earlier history is claimed.

Let M select every weight coordinate and the six drive/time/gate bias blocks. For Q=`2^40`, native mean-gradient words G and integer rate `0 <= r <= Q`, the sole candidate rule is

\[
\theta'_i=\theta_i-\operatorname{trunc}_0(rG_i/Q)\quad(i\in M),\qquad
\theta'_i=\theta_i\quad(i\notin M).
\]

Words represent real parameters divided by Q. No projection, extra clipping, normalization, per-block rate, gradient replacement or silent mutation is permitted. The complete proposal must pass the original admission unchanged.

There are 36,608 weights in 16 blocks and 604 biases. Six drive/time/gate bias blocks contribute 384 writable coordinates. Input bias (64), two output-projection biases (128) and seven head biases (28) stay fixed at zero: 220 coordinates in ten blocks. Thus the ambient derivative has 37,212 coordinates/32 blocks, while this update can write 36,992 coordinates/22 blocks. Actual changed-coordinate counts are recorded separately for every block and step.

## Same-objective comparison and restart state

The candidate request copies every original initial-state word, reset flag, feature and target exactly. Only parameter words change; the candidate's internal header is normalized to full-credit version 5. Both before and candidate run the original complete forward/reverse pipeline. Consequently the candidate must also pass all original primal, scalar-partial, 4,096 adjoint, 65,536 accumulated-gradient and guarded RMS-division checks. Matrix/state admission is unchanged.

The separately named `fresh_restart_state` output is 256 words equal to `Q/2`, for a later parameter version. It is never substituted into either side of the current objective comparison. For the non-half-state control, rate zero preserves parameters and objective exactly, while the separately labelled restart state retains its documented half value. Old terminal state and old boundary adjoint are not silently assigned to new parameters.

## Frozen rates and selection

The complete ascending grid is `0, 1/4096, 1/1024, 1/256, 1/64, 1/16, 1/4, 1`; exact integer words are in `UPDATE_DESIGN.json`. The five old rates remain. Three smaller rates are added before this protocol's first freeze because output-projection matrices now become writable and their original row-L1 cap is only 0.009. This rationale uses admission, not any full-update outcome.

Execute all eight rates for each of the two frozen ordinary 16-event episodes. Retain every result. Rate zero requires exact parameter identity, zero changed coordinates and identical Q40 loss. A positive rate requires at least one changed coordinate and `old_loss-new_loss >= 32` Q40 units. Candidate admission and post-reverse guards precede this unchanged 32-unit acceptance rule.

For each ordinary episode, select the first native-accepted positive rate in the fixed descending order `1, 1/4, 1/16, 1/64, 1/256, 1/1024, 1/4096`. Run exactly one follow-up with its selected new parameters, the same selected rate, and the same original state/events/targets. If no positive candidate is accepted, retain an unavailable-follow-up failure; introduce no unregistered rate. Later reference or interval failures remain failures and cannot hide native-accepted candidates or change selection.

## ABI and ownership

Input header: `[6,T,64,2,32,28,37212,40]`, then the same full-credit parameter/state/events/targets payload and one rate word. Maximum input: 38,453 words = 307,624 bytes. Foreign input/output are distinct live ranges. The existing wrapper rejects mutable overlap before Core; numeric pointer guards do not establish provenance or liveness.

Output: 118,147 words = 945,176 bytes.

| Half-open word interval | Meaning |
|---|---|
| `[0,80677)` | Exact before full-credit output, normalized version-5 header |
| `[80677,117889)` | All 37,212 candidate parameter words |
| `[117889,118145)` | Separate fresh half restart state |
| `118145` | Candidate Q40 objective |
| `118146` | Actual changed count, ordinary integer |

The frozen full-pipeline scratch starts at word 80,677, so a candidate trailer cannot overlap it. Use three separate owned buffers: before work 651,784 bytes, candidate input 307,616 bytes, post work 651,784 bytes. Peak owned bytes: 1,611,184. Each allocation and foreign range is below the existing 1 MiB per-range ceiling. After the before pipeline finishes, `before[DY]` may hold the changed count; it lies outside the published prefix. Candidate/post work stay private. Publish all output only after acceptance. Normal returns end loans and drop owners; original allocator, abort and trap assumptions remain.

Core status: 0 accepted; 1 invalid input/admission/rate/extent; 2 before-forward guard; 3 before-reverse guard; 4 candidate parameter admission; 5 finite-step acceptance decline; 6 post full-pipeline guard. A post failure is mapped to 6 without weakening its underlying guard. Existing foreign ABI failures occupy the high 32 bits; overlap is `4 << 32` without entering Core.

## Fixed qualification roster

1. Two ordinary frozen episodes times eight rates: 16 calls.
2. The other eleven previously qualified full-credit valid inputs, at zero rate: six other primary inputs, the first-reset alternate-state replay, four all-reset components. These check exact retained full-credit compatibility.
3. One explicitly new boundary control: `mixed_4` events/targets with the frozen alternate initial-state vector, at rate zero. Candidate evaluation must preserve this non-half boundary.
4. Two selected follow-ups, or explicit unavailable failure records.
5. Four deterministic refusals: original 8,428 hidden-adjoint witness before updating; out-of-admission proposal; positive-rate zero-gradient control; post-reverse witness. Expected statuses: 3, 4, 5, 6. Exact sparse assignments are in the design and derivation.
6. Fourteen malformed controls: version, T=0, T=17, target Q+1, state -1, short input, long input, short output, rate -1, rate Q+1, nonzero frozen input bias, parameter 8Q+1, parameter INT64_MIN, rate INT64_MIN. Each returns 1 and preserves output.
7. Two valid-allocation ABI controls: identical input/output starting address and partial overlap eight bytes later. Each returns `4 << 32` and preserves the whole owned allocation. They are memory-contract checks, not training samples.

There are 50 native calls when both follow-ups exist, otherwise 48 or 49 plus explicit missing-follow-up failures. Retain all requests, outputs, ABI allocation images, source snapshots, native artifact, reference arrays, refusals, costs and resource receipts. Transport i64 words only as original binary bytes or decimal strings.

## Independent checks and qualification

Compare every accepted output completely against the arbitrary-integer reference: before credit, all 37,212 candidate coordinates, restart state, objective, changed count. Check all 220 frozen coordinates and report actual changes in every block. For the thirteen existing valid inputs, compare the complete before prefix to retained full-credit bytes. Candidate reference bytes for rejected calls are labelled reference-only; unchanged native output does not expose an internal proposal.

Independently evaluate the original continuous objective on every native-accepted positive endpoint pair, including the selected follow-ups, with exactly the same state/events/targets. Use the existing outward interval objective with unchanged precision setting 80, eight frozen binary64 constants and 64-term remainder construction. Preserve all results and full 37,212-coordinate endpoints. Require `before_lower-after_upper > 0` for every positive native-accepted step. Zero-rate checks verify complete parameter/objective identity. This separate certificate is mandatory: the native 32-unit gate is not by itself a proof of continuous decrease. Any failed/unresolved interval is a blocker; no rate or endpoint is omitted and the native selector is not changed.

Reuse the unchanged derivative evidence: 912 full and 384 head FD rows. This protocol claims no additional FD rows. Count native update calls, reference calls, interval evaluations, build time, transport and evidence review separately. Prefer official Colab/Kaggle admission; retain refusals and accurately label ROG fallback when unavailable without credentials, TLS or account changes. Scientific execution awaits actual preregistration publication and root review.
