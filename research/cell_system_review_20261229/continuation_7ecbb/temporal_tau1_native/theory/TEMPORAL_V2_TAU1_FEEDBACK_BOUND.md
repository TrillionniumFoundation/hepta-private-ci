# A conditional increment bound for the actual TemporalTrace V2 τ = 1 kernel

Status: mathematical derivation and read-only source/protocol review only. No driver compilation, kernel execution, numerical experiment, HIA execution or solver run was performed for this note. The candidate's eventual execution and independent trace checks remain separate evidence.

## 1. Exact source and scope

The inspected implementation is `codex-rs/hepta-neuron/src/temporal_trace_v2.rs`, 10,264 bytes, SHA256 `e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61`, in `/hepta-cell-audit-7ecbb5178714/hepta-private-ci`. Its public `TemporalTraceConfigV2::step`, initialization, `trace_q24` projection, frontier validation and private `integrate_q61` define this result. This is a source-byte observation, not a claim that an unspecified future repository head is identical.

The model has seven scalar coordinates, each using a width-1 bare TemporalTrace V2 kernel with τ = 1 microsecond. The seven coordinates are not the project's seven functional Cell families. There is no threshold/reset, learned encoder, Sparse mixed state, plasticity, structural mutation or production owner-adoption operation in this numerical profile.

Set `F = 2^37 = 137438953472`, `H = 8·2^24 = 134217728`, and `L = FH = 2^64`. Let `X_i` be the authoritative signed Q61 integer. The public Q24 projection is `trunc0(X_i/F)`. A unit of `X_i/F` is one raw Q24 integer LSB, not one unit of real-valued amplitude.

| Quantity | Q61 integer units | Raw Q24 LSB units |
| --- | ---: | ---: |
| Paired state error | `E_i = abs(X_i − X'_i)` | `e_i = E_i/F` |
| Uniform active-update disturbance | `R = F + 1` | `R = 1 + 1/F` |
| Uniform residual radius used by the frozen protocol | `S = 4F + 4` | `S = 4 + 4/F` |

The numerals `R = F+1` and `R = 1+1/F` express the same bound in different units. They must not be added to an error expressed in the other unit system.

## 2. Complete assumptions

Both trajectories have valid checkpoints/configurations, the same per-coordinate τ and initial last timestamp, and share the same realized update sets, global clocks, neighbor choices, delays and integer external inputs. Equality of numerical states alone does not imply equal local `dt` when checkpoint timestamps differ.

At event `t`, global clock `T_t` is strictly increasing. Each active coordinate uses its actual previous checkpoint timestamp `s_i(t)` and `dt_i(t) = T_t − s_i(t) >= 1` microsecond. The two trajectories have equal `dt_i(t)` for a matched coordinate because their initial timestamps and update schedules coincide. Different coordinates may have different `dt` values. All clocks and sequences must remain in the actual API's admitted u64 domain; an infinite theorem does not promise an infinite non-overflowing u64 run.

For an active coordinate, choose `j_i(t) != i` and an integer event delay `0 <= δ_i(t) <= D`, and apply the feedback

\[
d_i(t)=\operatorname{clip}_{[-H,H]}
\left(\operatorname{trunc}_0\frac{X_{j_i(t)}(t-\delta_i(t))}{2F}+b_i(t)\right).
\]

The paired trajectory uses the same `j_i(t)`, delay and `b_i(t)`. All active updates read the retained pre-event snapshot/history; they do not read results written earlier in the same event. Inactive coordinates retain their complete checkpoint, including sequence and last timestamp. Mere equality of an inactive numerical value is insufficient to validate the host's scheduling implementation.

Inputs and retained history must satisfy `|X_i(k)| <= L` throughout the complete initial history `k = -D,...,0`. A concrete i128 implementation safely permits `|b_i(t)| <= H`; the frozen experimental subset is `b_i(t) in [-8,8]` raw Q24 LSBs. It does not vary that domain. With legal states and this subset, the pre-clip magnitude is at most `H/2 + 8 < H`, so the experiment cannot claim coverage of active clipping even though the theorem includes it.

Every full sliding window of `B` successive events must update every coordinate at least once. This is stronger than coverage only in disjoint, aligned blocks. The existing `gain_bounds.py` checker explicitly requires the complete `D+1` initial window and tests sliding fairness. A finite observed prefix only establishes these properties on that prefix.

## 3. The actual integer update

For a non-initial active step, the exact mathematical update implemented by the Rust quotient/remainder correction is

\[
X_i^+=\operatorname{trunc}_0
\left(\frac{X_i+dt_i Fd_i}{1+dt_i}\right)
=\operatorname{trunc}_0(\alpha_i X_i+\beta_i Fd_i),\qquad
\alpha_i=\frac1{1+dt_i},\quad\beta_i=\frac{dt_i}{1+dt_i}.
\tag{1}
\]

Equation (1) is a mathematical identity, not an instruction to implement `dt * F * drive` in i128. At a valid extreme clock interval that product can overflow. The actual implementation forms `tau * (old - drive)`, divides by `tau + dt`, adds the quotient to `drive`, and corrects by one when the base and remainder have opposite signs. It therefore truncates the complete convex combination. It is not `old + trunc0(delta)`.

Initialization is separately `X = F * drive` with no prior checkpoint. The convex combination of two values in `[-L,L]`, followed by truncation toward zero, remains in `[-L,L]`; clipping gives a legal drive. Thus the admitted numerical box is invariant for every successful update, and holds preserve it.

For positive integer divisors, `trunc0(trunc0(X/F)/2) = trunc0(X/(2F))`, by Euclidean division of `abs(X)` and then restoring its sign. Therefore the frozen driver's public `trace_q24()` followed by signed `/2` implements exactly the feedback above; it does not introduce two independent rounding errors.

## 4. Quantization and clipping

For arbitrary real `u,v`,

\[
|\operatorname{trunc}_0(u)-\operatorname{trunc}_0(v)|
\le |u-v|+1.
\tag{2}
\]

If `u,v` have the same sign, the two fractional errors differ by less than one. If they have opposite signs, each truncated magnitude is no larger than its original magnitude, so the distance cannot increase. This second case is essential: the difference of the two truncation residuals across zero can approach two, so a universal residual-difference bound of one would be false. Equation (2) concerns the output distance and remains valid.

Clipping to the same real interval is 1-Lipschitz, and the common `b_i(t)` cancels before clipping. Consequently,

\[
|d_i-d_i'|\le \tfrac12 e_{j_i}(t-\delta_i)+1.
\tag{3}
\]

Apply (2) to (1), divide by `F`, and use nonnegative `α_i,β_i` and (3):

\[
e_i^+\le \alpha_i e_i(t)+\tfrac12\beta_i e_{j_i}(t-\delta_i)
+\beta_i+\frac1F.
\tag{4}
\]

Equivalently, in Q61 units, the exact integer inequality that an independent trace checker can verify is

\[
2(1+dt_i)E_i^+\le 2E_i(t)+dt_i E_{j_i}(t-\delta_i)
+2dt_iF+2(1+dt_i).
\tag{5}
\]

No floating point is needed to check (5). The feedback truncation's additive term cannot simply be discarded: source states `2F` and `2F−1` have error `1/F` in Q24 LSBs but feedback values 1 and 0. These source states are reachable from actual initialization drives 2 and 1 followed by 37 common `dt=1, drive=2` steps. This auxiliary reachability observation is not an executed graph trial or a claim that the frozen 32 scenarios reach that pair.

## 5. Common gain and delayed asynchronous bound

For every admitted active local interval `dt_i >= 1`,

\[
\alpha_i+\tfrac12\beta_i=\tfrac12+\tfrac12\alpha_i\le\tfrac34=q,
\qquad \beta_iF+1\le F+1=R.
\tag{6}
\]

Thus the common weight vector is `(1,1,1,1,1,1,1)`. The self coefficient uses current state (delay 0); the distinct neighbor coefficient uses its recorded delay. Changing which neighbor is selected does not change (6). This is a parameterized family of actual gain rows, not the fixed row `(1/2,1/4)`. Inactive coordinates obey the separate hold rule; their identity rows are not asserted to have sum at most `q`.

Use Q61 units for the remainder. Let `S = R/(1−q) = 4F+4` and `Z_i(k) = max(E_i(k)−S,0)`. Equation (4) and (6) imply for every active coordinate

\[
Z_i(t+1)\le q\max_{\ell,\,r\in[t-D,t]}Z_\ell(r).
\tag{7}
\]

Set `M0 = max_{i,k in [-D,0]} Z_i(k)`. With all initial delayed entries included, the window maximum never exceeds `M0`. During the next `B` events every coordinate updates at least once, so every current `Z_i` is at most `q M0`; subsequent updates remain below this same value while older history is still visible. After a further `D` events, the entire delayed window is at most `q M0`. Repeating this argument gives, at state index `k >= 0`,

\[
E_i(k)\le S+(3/4)^{\lfloor k/(B+D)\rfloor}M0.
\tag{8}
\]

An event with index `t` produces state index `k=t+1`. Delays and `B` count events; local `dt` counts microseconds. Unbounded elapsed clock gaps do not invalidate (6), provided the actual API still admits the timestamps. A different local `dt` for the two paired trajectories would invalidate this derivation.

The frozen driver's early read clamp `history[max(0,t−d)]` is equivalent to a mathematical extension in which every initial history entry at `-D,...,-1` repeats the actual state at 0. It introduces no additional kernel calls. Under that specific extension, `M0` can be computed from the one emitted initial row. An unrelated application must supply or prove its own full initial history rather than silently use this simplification.

For synchronous events `B=1`; for the frozen fixed round-robin schedule, including its seed rotation, every sliding seven-event window covers all coordinates, so `B=7`. Arbitrarily permuting each aligned seven-event block would not establish the same sliding-window condition.

Optional stronger analytic center: retain the coupling between `β_i` and the additive term rather than maximize them independently. Since `β_i >= 1/2`, `S* = 2F+4` satisfies `(α_i+β_i/2)S* + β_iF+1 <= S*`, because the difference is `1−2β_i <= 0`. The same excess/window proof gives (8) with `S*` and its corresponding `M0*`. This is a separately derived tighter condition; it does not alter the frozen protocol's `S=4F+4`, its acceptance rule or any already frozen input. No trace has been evaluated against it in this review.

## 6. Reachable counterexample to fixed coefficients

Initialize actual kernels at clock 1: trajectory A from legal drives `[16,0,0,0,0,0,0]`, B from all zeros. Take round-robin order `i=t mod 7`, clock `t+2`, neighbor `(i+1) mod 7`, delay 0, and common external input 0.

Event 0 uses `dt_0=1` and zero neighbor input, leaving `X_0=8F` in A. Events 1 through 5 leave their selected coordinates zero. At event 6, coordinate 6 has not updated since clock 1, hence its actual `dt_6=7`. It reads coordinate 0, receives drive 4, and reaches `X_6 = trunc0(7·4F/8) = 7F/2`; B remains zero.

The falsely fixed row `(1/2,1/4)` and even the valid uniform disturbance `R=F+1` would give `E_6^+ <= (1/2)·0 + (1/4)·8F + F+1 = 3F+1`. The actual mathematical result `7F/2` exceeds it by `F/2−1 = 68719476735`. The correct local coefficients are `1/8` and `7/16`, whose sum is `9/16 <= 3/4`. This legal seven-event construction refutes only the substituted fixed row; it does not refute (4), (6) or (8). It has not been executed in this review.

Taking the independent coefficient maxima `(1/2,1/2)` instead would be sound but lose the strict row-sum bound. The α/β coupling is what preserves the useful common gain.

## 7. Actual-kernel experiment gates and minimal interface

The inspected candidate is `/tmp/hepta-temporal-feedback-7ecbb/temporal_feedback_tau1.rs`, 12,176 bytes, SHA256 `c05b94183a0f6ed4e75a17d3a985babd906eb0f4d2be69474c790623e686db25`. Its protocol is 8,809 bytes, SHA256 `b8a95b5ad2eca6f76f6b54e0696dc574ec528ec747ef7ea2444415bcf0df59f5`. Static review found no substantive discrepancy with the numerical, initialization, pair-clock, hold, delay or old-snapshot assumptions above. This is not a compile or execution result.

Keep the frozen `temporal_feedback_tau1 NEW_OUTPUT_DIRECTORY` interface. It rejects an existing directory, writes bounded new trace files, and writes its manifest last. Bind execution to the exact driver/source/dependency/compiler/host/command/binary identities. A source revision string alone does not authenticate source bytes. Its current one-argument interface is sufficient for a single fixed protocol; any later configurable CLI needs a distinct frozen protocol identity.

The independent checker should reconstruct initialization and all PRNG-derived schedules/inputs; parse Q61 as arbitrary-precision decimal integers; verify source/read indices, effective delays and `dt`; independently recompute the full convex-combination result, sequences, complete holds and checkpoint digests; check (5), all complete sliding fairness windows, and every state's rational bound (8). It should check the negative control's exact failed fixed-row inequality separately, reject missing/extra/reordered observations, and preserve any incomplete or failed run without relabeling it as complete.

The planned workload is 32 scenarios × 420 events, with 107,968 actual `step` calls including paired initialization if fully completed. The separate seven-event negative control adds 28 calls, for a planned total of 107,996. These are source-derived planned counts, not observed executions in this note. The finite `GainBound` API admits at most 64 declared modes; an unbounded `dt` family should be covered by the analytic row condition, or a bounded experiment by exact deduplicated realized rows. Do not force every observed interval into the old two fixed matrices.

Even a successful actual-kernel run would establish this bounded scalar feedback experiment and its independently checked finite traces. It would not establish production encoder gain, seven-family integration, HIA execution of a full graph, persistent distributed scheduling, reset/mixed-mode stability, learner improvement, successor adoption, task value or RSI net benefit.
