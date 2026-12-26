# Prepay the decision protocol and abstain on unresolved inputs

Use only the [frozen byte residual path](../PLAN.md), three public
exposed test replays and synthetic ties. Do not learn from these rows
or use the measured tails as future probability constraints. No ledger
transfers, actual users, payments or live tool effects.

## Model and assumptions

Derive a deterministic upper bound on the per-row interval width at
each stage using model bounds on the sender exponents and the common
coordinate half-width. Prove that ambiguity implies a small margin
when the reference probability is in the interval. Separately give
a conditional tail bound on the uncapped cost under explicit
history-conditional assumptions on small margins and extreme widths.
Include tie mass. State that a calibration average or a single exposed
test trace cannot establish the assumptions, and how the deterministic
worst case changes under repeated ties. Label arithmetic and software
assumptions. Do not use the conditional bound as a hard spending limit.

## Bounded replay

Process contiguous batches of at most 512, no borrowing between batches.
Reserve one two-bit final status per row (true, false or abstain),
35 bytes of initial data, and a packed bitmap for each of seven senders
in each round, padded to a byte per sender. For m selected first-round
uncertain rows, reserve 35m response bytes plus the next seven bitmaps
covering m positions. Include bitmaps even if no further replies are
requested. Select the largest affordable prefix of these uncertain
positions in source order. From those still ambiguous allow as many
complete 280-byte exact responses as the balance permits, again
in source order. Any unresolved request must abstain. Verify status
serialization and the two bitmap selections. For a cap below even
the initial charge, reject the batch before initiating the protocol.
Accounting assumes aligned parties and no retries beyond the specified
rounds. Missing data must not create an action.

Report each seed's exact-action agreement among emitted decisions,
coverage, abstention by class, debits, per-batch peaks, and requests at
38, 40, 48, 64 and 140 bytes per input. Primary 40-byte case must achieve
at least 99% coverage on every seed and zero emitted disagreements.
Also test the hard budget on all-equal exact ties, adversarially
repeated uncertain patterns and bursts of 64 simulated always-ambiguous
rows at the beginning or end of each complete batch. Count these as
stress cases only. Trigger, cap and status checks must be independent
of unknown future labels. No guaranteed service rate for arbitrary
workloads.
