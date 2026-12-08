# Pen phase algebra and native integration

This note completes the two existing references to this pathname in the fixed
`e94e29626db3bf8acedb68d4da7fcfeb9053bb7b` audit. The algebra was already
stated in `../PROTOCOL.md`; this is a documentation repair, not a new mechanism
discovery or a new task-performance result.

## Exact leaky component

In the ideal arithmetic model, between events the phase and accumulated event
trace obey `dv/dt = drive - v` and `df/dt = -f`. At `v=1/2`, the reset is
`v <- 0, f <- f+1`. Consequently `q=f+2v` has zero jump and obeys

\[
\dot q=2\,\mathrm{drive}-q,\qquad
q(t+h)=e^{-h}q(t)+2(1-e^{-h})\,\mathrm{drive}
\]

for a held drive. Both the differential equation and cancellation hold across
every correctly resolved reset. The native readout adds `0.2*bump(2v)` to this
component. Removing that bump yields an ordinary first-order leaky filter of
the same drive. It removes the event-sensitive readout, not the nonlinear
input/price transformation which generated the drive.

This identity does not imply global analytic smoothness of the implementation:
its value tables are linearly interpolated, it has numerical clamps, and the
event-selection branch is explicit. `../PROTOCOL.md` specifies the tested
step and drive range in which at most one crossing occurs per step. The
identity is not a license to ignore additional events for other step sizes.

## Implemented consumer and remaining interface

The main snapshot `494689d10dde0883f9140b9ed6c42f1c97833fac` has an actual
native consumer, not merely a proposed interface:

- `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` parses and evaluates the fixed
  HCSNPD01 PenDigits model.
- `codex-rs/hepta-agentd/src/hcsn_pen_model.rs` validates its artifact identity
  and performs inference through the retained model.
- `codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs` owns model loading
  and cached prediction, with actor dispatch in `shared_terminal_runtime.rs`.

This consumer has a fixed sequence/width/class contract. It is distinct from
the research population-density models, a continuously moving free boundary,
and an arbitrary-modality trainable kernel. No such integration follows from
the existence of this PenDigits reader.

`TABLE_SOURCE_LINEAGE.json` pins the producer sources and
`TABLE_REGENERATION.json` records byte-for-byte regeneration of its 2,050
Float32 price-table entries. Those files establish the offline table lineage;
they do not make the phase generator identical to the financial generator.

## Verification scope

The present addition was checked against the cited protocol, the native
consumer symbols and the existing lineage records. It introduces no code,
model, deployment or performance change. Existing empirical claims remain
owned by their original result files.
