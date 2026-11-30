# Fixed local causal probes of the original full cell

This draft adds a source-only experiment component. It has no original checkpoint, data, financial quote, provider, or execution authority. A future owned driver must bind those inputs and the complete budget before running it.

For each of three views, the component calls the original feature method once on the fixed 32 training indices. It temporarily captures both cells' original series inputs and five-part returns. Each captured cell is then evaluated independently with three interventions: add 0.5 to the physical half at the last tick; add 0.5 at tick 0; or change only the reset distribution from index 4 to weights 63/64 at index 4 and 1/64 at index 5. The reset probe reuses the captured original initial live, refractory, last-mark and fire tensors.

The original recurrence emits the mark before its same-tick transition. The last-tick probe must preserve every mark, the first-tick probe must preserve mark 0, and the reset probe must preserve the first two marks. Later mark changes are reported conditionally. Only a measured final-state word change establishes a nonempty intervention; an unchanged final state is explicitly inconclusive.

The per-model allowance is three original feature calls, six baseline series calls and eighteen extra series calls. The intended model width is 346 and the sequence has eight ticks. Each extra call uses one original captured cell input; this does not propagate an altered first-cell output through the second cell or assert an end-to-end quality change. No readout or gradient is evaluated.

Completed raw inputs, outputs and comparisons enter the caller-owned prefix before synchronous emit. Failed calls remain attempted work. All temporary methods, hooks and reset words restore in finally, followed by full-model F32 word comparison. Unexpected mutation is restored and rejects the phase. Callback acknowledgment is not a durability receipt; the actual owner must serialize and retain the prefix.

## Manufactured controls

The five controls execute the previously public original feature and series definitions with manufactured width-2 buffers, data and parameters. They cover the three timing constraints, a no-hit inconclusive case, reset-output sink failure, rejection of fused execution, and full-state restoration after injected mutation. These controls use a manufactured normal CDF and do not reconstruct the private financial bank or claim original checkpoint qualification.

The API is `causal_probe(model, sets, *, work, prefix, emit, budget)`. The outer caller supplies an eval model under no-grad, source-authenticated fixed indices and a synchronous budget check. Body CPU/wall and operation prefixes are reported; whole-process setup, serialization, provider and cleanup costs remain the future driver's responsibility.
