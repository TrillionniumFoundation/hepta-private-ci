# Exact Temporal V2 split: numerical and persistence contracts

This note proves the numerical part of a typed, full-Q61 split and states the
separate conditions needed to consume it through the existing journal and
population. Its source is `TemporalTraceConfigV2` at implementation base
`f8d3c710c68914cb44f01f45e4232b5bcf2cc19b`. Implementation, fault-injection
and publication results are reported separately; the theorem alone does not
establish them or a production cutover.

The implementation is published through `c8ed4b55da43c9161be5411b0a8474c326533a9f`. The [execution record](genesis_validation/README.md) retains the failed first build, real precision-loss mutant, 380-test passing run, post-test fix/fmt identities and cold restart across two actual OS processes.

## Stored state and actual recurrence

Let `F = 2^37`, `H = 2^27` and `L = H F = 2^64`. The stored vector is an
integer `X in [-L,L]^n`; the normalized Q24 drive is an integer vector
`d in [-H,H]^n`. The readout `trunc0(X/F)` is not the next transition's state.
A checkpoint also binds configuration, scope, objective, body, predecessor,
input, numerical sequence and last monotonic timestamp.

For positive elapsed time `Delta` and configured positive `tau`, the kernel
implements the following function coordinate by coordinate:

```text
T(X,d; tau,Delta)[i] = trunc0((tau X[i] + Delta F d[i])/(tau+Delta)).
```

The code avoids the potentially overflowing product `Delta F d`. It computes
`q,r = div_rem(tau*(X-Fd), tau+Delta)`, sets `b = Fd+q`, and corrects `b` by
one when `b` and `r` have opposite signs. This truncates the complete rational
number toward zero. The actual product has magnitude at most
`2 tau L < 2^102`, within signed `i128`; the positive denominator is below
`2^65` for the admitted clock range. Convexity followed by toward-zero
truncation preserves `[-L,L]`.

## Exact ordered partition commutes with the state transition

Let `I_1,...,I_m` be nonempty ordered lists covering every parent coordinate
exactly once. They need not be sorted or contiguous. Write `P_j` for selection
in precisely the order of `I_j`. Install `X_child_j = P_j X_parent`, with the
same `tau`, numerical sequence and last timestamp. The child receives its
own scope, next-generation configuration, body and checkpoint identity; its
predecessor points to the full parent checkpoint and its input identifies the
genesis material. Numerical equality is distinct from checkpoint identity.

**One-step identity.** At the same next clock, with actual child normalized
drive `P_j d`,

```text
T(P_j X, P_j d; tau,Delta) = P_j T(X,d; tau,Delta).
```

Both sides apply the identical integer function to identical old state,
drive, time constant and elapsed time. The state update has no cross-coordinate
sum, so selection commutes with the update and its rounding. Induction gives
the same identity at every step of any finite admitted clock/drive sequence.
It includes negative states and sub-Q24-LSB values and needs no approximation
bound or divisibility assumption.

The input premise concerns vectors after encoding/normalization: identical raw
inputs to different-width encoders do not establish it. Aggregate prediction
error, active fraction, calibrated decisions, actions and cost can change
under partition. Tests must compare Q61 coordinates under actual matched
drives and clocks rather than infer equivalence from an action label.

## Reachable projection-loss counterexample

With `tau = 86,400,000,000`, `Delta = 1`, and Q24 drive one, a trajectory
initialized at zero can reach stored values `0,1,2,3`. At stored value `2`,
the Q24 projection is zero. Re-importing that projection as state changes the
next value from `3` to `1`. This uses reachable states, not an arbitrary-state
setter. Thus a split persisting only readouts fails the continuation identity.
A real owner/population regression and a projection-loss mutant can check
that the implemented path preserves the information needed by this theorem.

## Separate durable-bootstrap obligations

1. Export the live owner's current committed, independently witnessed source.
   Pending work, superseded source operations and mismatched requests cannot
   produce fresh import authority.
2. Validate the entire target table, ordered coverage, scope/frontier, writer
   epoch, next generation, kernel/encoder compatibility, state capacity and
   next-step calibration before installing any child. Invalid later targets
   must leave earlier targets uninstalled.
3. Bind one bounded full-state first frame with a distinct genesis header.
   Legacy open must not reinterpret missing/damaged genesis as empty state.
   A digest binds bytes; it does not authenticate their source or grant runtime
   authority by itself.
4. Expose state only after the frame and independent witness agree. Cold
   reopen validates the retained frame and reconstructs the same bootstrap.
   Missing, truncated, duplicate or displaced genesis must not create usable
   empty children. Exact retries retain the original single genesis.
5. Keep numerical sequence, owner revision and shared frame sequence distinct.
   A migration observation retains its original genesis anchor after normal
   steps advance the head. Only ordinary committed child operations produce
   decision receipts.
6. Inherit the last timestamp and full state for the next ordinary step. Its
   next tick also needs a strictly later deadline: the source time must permit
   `checked_add(2)`, not merely `checked_add(1)`. Writer fencing does not prove
   monotonic-clock epoch equivalence; the host preserves that clock contract.

Cold recovery after ordinary steps must reproduce their checkpoints and
receipt history. Reopening only a fresh genesis does not exercise step/replay
integration. Header-only or torn-first-frame refusal is fail-closed behavior,
not an automatic interrupted-genesis repair protocol.

## Frozen snapshot and production cutover

A source-owned genesis freezes a witnessed snapshot without necessarily
stopping the parent. If the parent consumes later inputs, a correct child can
still lag the live parent. Production migration additionally needs a drain,
fence or catch-up protocol tied to real source and routing ownership.

This theorem covers bare Temporal V2. Mixed and role-bound kernels must
preserve their additional state and wrapper contracts. HCSN, resets,
eligibility traces and learned transition changes require their own analysis.
This result supplies one lifecycle component, not multi-generation net gain.
