# Read complete original ScaleNet checkpoints before planning edits

The original `full` and `noprice` selected checkpoints have now been read as
complete files and independently checked against the compiled native layout.
This closes a byte-identity/readability gap. It does not establish a task-quality
gain or connect this research model to the separate Laya/mmBERT HeptaTrader model.

`PUBLIC_SUMMARY.json` retains source and checkpoint hashes, descriptive geometry,
the exact scope of the measurements and the failed first native invocation.
`analyze.py` is the unchanged source used for the completed 30-tensor audit.
The complete private reproduction package has 203 members, 9,190,370 bytes and
SHA256 `ff500d2995da4efb9c885ef6efe9a21d0e451286b3b075ad1636b5c332a54f01`.
Private checkpoint/source-data bytes and operator locators are excluded here.

## Actual observations

Both PTs contain 30 tensors, 1,047,612 finite F32 words, 17 trainable tensors
(1,000,244 words) and 13 buffers (47,368 words). All six 16-by-64 readout heads
have full row rank. The native reader validated the complete original files,
all 36 archive members each, and the four selected storage layouts. A separate
NumPy read-only pass checked every tensor and made ten SVD calls. No model,
gradient, optimizer, GPU ablation or task-quality evaluation ran.

Every learnable tensor differs between the two separately trained parents. This
is not a same-parent price-channel ablation. The shared projection and the
selected buffers are identified in the result. Head norms and singular values
alone do not identify a harmful parameter defect.

The first native invocation failed because the downloaded ELF had mode 0644.
Its original unknown-cleanup receipt remains in the private package. The exact
same executable bytes in an independent 0755 copy then completed both read-only
inspections. This did not change native code or grant mutation authority.

## Source-level consequences

The source identified by SHA256
`434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb`
computes a tick's output mark before updating its physical state. For a causal
cell, the last valid tick's newly advanced live/refractory/fire state therefore
has no path to that tick's output or to the masked readout. Earlier physical
state and pre-mark equity/loss terms still affect outputs. Induction through
the two causal cells preserves this last-advance invisibility. A readout-only
weight edit cannot add the missing computational dependency.

The source's `center` buffer is set at initial CCA; subsequent optimization can
change body features. Center/whitening mismatch is a specific hypothesis for a
future same-parent experiment, not a measured failure of these weights.

For `normalize(W(x-c), eps)`, a positive scalar multiplying the entire matrix
preserves ideal normalized output when neither version activates the epsilon
floor. F32 rounding requires a real check, and arbitrary row-wise scaling is
not an invariance. Thus large whole-head norms alone are not a diagnosis.

The source training masks contain only 15 one-tick examples among 30,000 rows
(0.05%). That narrow special case alone cannot account for a broad task-quality
gap. The mask audit decoded a literal data container without executing source or
reading held labels/scores; the original one-off shell calculation is not
advertised as a standalone reproduced program.

## Remaining experiment

Recover and bind the selected run's original outer wrapper/config before model
execution. On a single fixed parent's cached training features, predeclare KEEP,
CENTER_ONLY, CCA_HEAD_ONLY, CENTER_PLUS_CCA and a matched head-GD baseline; then
score the frozen held set once. These are proposed arms, with zero executions so
far. They cannot answer the separate Renewal Belief/Q/NDU task or prove trading
profit. The complete sources, exact cost scopes and original failures remain
available in their respective evidence packages.
