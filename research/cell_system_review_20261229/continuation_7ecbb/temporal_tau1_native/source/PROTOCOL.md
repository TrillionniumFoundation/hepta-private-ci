# TemporalTrace V2 τ = 1 feedback: frozen candidate protocol

Status: **prepared; no compilation, execution or numerical qualification performed**.
This directory is outside both the main repository and `typed-genesis-src`.
The candidate uses public `TemporalTraceConfigV2::step` through `CellKernelV1`.
Seven scalar coordinates are not the project's seven functional Cell families.
No learning, performance, Cell owner adoption, Agentd or RSI result is claimed.

## 1. Frozen question and units

Check actual kernel traces against a mode-dependent asynchronous comparison
bound for two trajectories sharing clocks, schedule, delays, graph mode and
integer external drives. Each coordinate has one width-1 kernel, generation 1,
τ = 1 μs, and a full `TemporalTraceCheckpointV2`; prediction is always zero.
All checkpoints originate from successful public `step` calls, including init.
The driver never constructs or edits checkpoint internals.

- `F = 2^37 = 137438953472` Q61 storage units per Q24 storage unit.
- `H = 8 * 2^24 = 134217728` is the legal magnitude of a Q24 drive integer.
- External `b_i(t)` is an integer in **[-8, 8] Q24 storage units**, not [-8,8]
  in real-valued amplitude. This narrower experiment domain stays fixed.
- For the selected neighbor, read the public Q24 projection and divide by 2
  using signed Rust integer division. This equals `trunc0(X_j/(2F))`.
- The drive is `clip[-H,H](trunc0(read_q24/2) + b_i(t))`. Addition is widened to
  i128 before clipping. Within this experiment's legal state and b domain,
  `|drive before clip| <= H/2 + 8 < H`; clipping is present but never exercised.
  A lemma covering a broader clipping domain is not experimental coverage of it.

## 2. Main workload: exactly 32 scenarios

Cartesian product, in the following loop order:

1. Seeds `[0, 1, 17, 97]`.
2. Maximum read delays `D = [0, 1, 3, 9]`.
3. Schedules `[sync, rr]`, with fairness B = 1 and B = 7 respectively.

Every main scenario has **420 events**. There is no search over seeds, replacement
of failed scenarios, early success criterion, adaptive stop or parameter tuning.
All seven cells begin at timestamp 1 and numerical sequence 1 in both tracks.
Set `rotation = seed % 7`, base A = `[H,-H,H-1,-H+1,1,-1,0]`, and
`A_i = base[(i+rotation)%7]`; initialize B with `B_i = -A_i`.
Each initial value is a legal **drive**, passed to `step(previous=None)`;
the corresponding actual Q61 values include both signed ±2^64 endpoints.

The graph has two modes: mode 0 reads neighbor `(i+1)%7`; mode 1 reads `(i+6)%7`.
This is graph switching among seven scalar coordinates, not Cell-type switching.

## 3. Determinism and event timing

RNG is exactly the candidate's SplitMix64 implementation, initialized to `seed`.
For every main event it consumes 15 draws: mode first (`next()%2`), then for
nodes 0 through 6, one delay (`next()%(D+1)`) and one b (`next()%17 - 8`).
All seven nodes consume draws even when inactive. D and schedule do not alter
the number or order of draws. Wrapping u64 arithmetic is intentional in the RNG.

Let `history[0]` be the actual paired initial states. Event t ranges 0 through
419; its global timestamp is `t+2`, and its pre-event state is `history[t]`.
Sync selects all coordinates. RR selects `(t+rotation)%7`.
For selected i, requested delay d chooses `history[max(0,t-d)]`.
The recorded effective delay is `t-history_index`, never greater than D.
Early clamping is equivalent to repeating the initial state for theorem indices
`-D,...,-1`; no negative array access or additional kernel call occurs.

Every active update reads only retained pre-event history. Build a separate
`next` cohort, then append it after both tracks and every active coordinate have
finished. Thus sync cannot accidentally observe an earlier update in its event.
Inactive coordinates retain their entire prior checkpoint by cloning; their
own sequence, time and digest must remain identical.

For each active coordinate and each track, use its actual checkpoint's last
timestamp to calculate `dt = global_timestamp - own_last_timestamp > 0`.
The two dt values must agree. Advance only its own sequence by one.
RR has initial dt values 1 through 7, followed by dt = 7; do not substitute dt=1.

## 4. Independent checker gates (not implemented by this emitter)

Root's independent integer checker must reconstruct all selections, RNG draws,
source indices, delays, reads, drives, clock and sequence advances from the
frozen protocol. It must check every row, including unchanged inactive states.
Use exact decimal integers, never floating point or JavaScript Number for Q61.

1. Verify each actual kernel update with an independent signed-integer formula:
   `X_new = trunc0((X_old + dt * F * drive_q24)/(1+dt))`.
   Initial `X = F * initial_drive`; inactive states hold exactly.
2. With `E = |X_A-X_B|` in raw Q61 units, check each actual active update:
   `2(1+dt) E_new <= 2 E_old + dt E_neighbor_delayed + 2 dt F + 2(1+dt)`.
3. The corresponding nonnegative row coefficients are
   `alpha=1/(1+dt)` and `beta/2=dt/(2(1+dt))`.
   Their sum is at most 3/4 for dt >= 1, with common weight vector all ones.
   The uniform disturbance bound is `R_Q61=F+1`, so `S_Q61=4F+4`.
4. Inspect every full sliding B-event window for fairness and every recorded
   effective delay for the D bound. Windows do not wrap around the trace.
5. Let `M0=max_i(max(E_i(0)-S_Q61,0))`. For every actual state index k from
   0 through 420 and every coordinate check
   `E_i(k) <= S_Q61 + (3/4)^floor(k/(B+D))*M0`, using integer cross-products.
   Post-event row t corresponds to state index k=t+1, not k=t.

Reject missing/extra/reordered rows, absent scenarios, altered initialization,
invalid decimal values, inconsistent trace digests, impossible source indices,
bad held states, mismatched paired dt, or any failed inequality. A successful
emission manifest alone is **not** an independently checked result.

## 5. Separate reachable negative control

File `negative-fixed-gain-rr-dt7.jsonl` is separate from the 32 main scenarios.
It has seven events, D=0, RR offset 0, mode 0 always, and b=0 always.
Initialize A from `[16,0,0,0,0,0,0]`, B from all zeros at timestamp 1.
Event 0 leaves A0=8F; events 1 through 5 leave their selected cells zero.
At event 6, cell 6 reads cell 0 and uses actual dt=7, yielding error `7F/2`.

The invalid fixed row `(self=1/2,neighbor=1/4)` plus `R_Q61=F+1` would bound that
error by `3F+1`, which is smaller by `F/2-1`. The checker must witness this
specific failed fixed-row inequality while the correct dt-dependent local and
global bounds still pass. This is a counterexample to the substituted local
coefficients, not a counterexample to the common q=3/4 theorem.

## 6. Output, counts and provenance

Each scenario emits one initial JSONL row and one row per event. Event fields
include selected coordinates, mode, all seven requested delays and external b,
selected source/history indices, effective delays, paired read/drive/dt arrays,
clipping indicators and the complete paired after-state observations.
Each track's state lists all seven Q61 values, own sequences, last times and
actual checkpoint digests. Q61 values and other large/i128 constants are encoded
as decimal **strings**; bounded clocks, indices, counts and Q24 drives are safe
small JSON integers. Checkpoint digests are hexadecimal strings.

- Main: 13,440 events, 13,472 JSONL rows, 448 init kernel calls and
  107,520 event kernel calls (53,760 paired coordinate updates).
- Negative control: 7 events, 8 rows, 14 init calls and 14 event calls.
- Total: **33 JSONL files, 13,480 rows, 107,996 actual kernel calls**.

The program accepts exactly one new output-directory argument; an existing
directory is rejected. Files use create_new. Limits are 128 KiB per JSON line,
4 MiB per trace, and 64 MiB total, including a reserved 64 KiB manifest budget.
A failure leaves bounded partial files and exits with an error; it must not be
relabeled a completed workload. The manifest is written last, after counts,
file byte identities and flush/sync operations. It records every trace digest,
the running executable digest, workload parameters and status
`trace_emitted_not_independently_checked`. It does not write a proof/learning pass.

Before execution, retain `FREEZE.json`, this protocol and the exact candidate.
Root must bind the eventual build to its exact repository/source manifest,
locked dependencies, compiler, host resource contract, command, binary digest,
stdout/stderr and exit status. `HEPTA_SOURCE_REVISION` may be embedded at compile
time; `not_embedded` is not evidence of a revision. Source freeze and raw outputs
remain separate from the independent checker result. No execution is authorized
by this preparation document alone; root requested review and freeze first.
