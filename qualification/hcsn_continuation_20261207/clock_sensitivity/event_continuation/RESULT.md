# Complete new-event continuation: mechanism qualification

The prefrozen source `405512725b21c87ca0cba9f4e6e33e061ed96d1c` passed
one newly authored development intervention. The original fixture-only contract
was not changed. The new event schema retains full FP64 input bytes, member and
episode identity, the complete consumed prefix, and the original complete state.
The numerical authority remains **UNANCHORED / DENY_ALL** and HCSN utility
remains **HOLD**.

## Observed result

Eight existing contexts (two old seeds, HCSN and ordinary linear, two physical
step sizes) received three new 25 ms input frames after their saved 1 s state.
The first frame wrote A=0.25, the second was silent, and the third wrote B=0.75.
A cold process resumed before the third frame. Unwritten B remained byte exact
during the first write; the new A remained byte exact during the later B write.

| Comparison | Full state arrays | Readout arrays | Result |
|---|---:|---:|---|
| Save and cold read at 1.05 s | 264 | 48 | All shape, dtype and bytes identical |
| Segmented 1→1.05→1.075 s versus direct 1→1.075 s | 264 | 48 | All shape, dtype and bytes identical |

These are **624 array comparisons**, not 624 independent tasks. The four positive
workers used 72 numerical steps and 216 attempted/completed kernel calls in
total. A further seven negative workers used zero kernel calls: changed consumed
history, changed episode, changed member order, wrong starting clock, unaligned
target clock, changed coordinates at the same physical clock, and loading the
new profile through the old V1 loader. The last rejection is recorded separately
from the six entries in `RESULTS.json.rejections`.

Two additional OS processes checked durable receipt replay and pending UNKNOWN.
The completed duplicate returned the original receipt without recomputation;
pending remained `UNKNOWN / READBACK_ONLY`. Thirteen actual spawned PIDs are
retained, including the new process that returned the old receipt's PID.

## Cost and evidence

Original durable job: `1a254ba0558-e37d-1b3d7`, exit 0. Launcher wall time was
2.975910535 s; the nested qualifier reported 2.858590244 s. These overlap and must
not be added. Kernel time was 0.040890014 s; restore 0.516798604 s; advance
0.053684988 s, including kernels; save 0.048334606 s; read 0.012725353 s. The
parent high-water RSS was 39,176 KiB and the largest child high-water RSS was
64,120 KiB; their sum is not a measured simultaneous peak. There were zero fits
and zero new population parameters.

The complete archive is 2,036,589 bytes, SHA-256
`72373120bdc5dd226777d3fcfec4001e2ea58146ca6873dfff5cbf7d80d8ed39`.
All 96 original members were recovered and independently checked against the
complete byte-size/SHA index. It retains all source, requests, operation ledgers,
full inputs, four full output states, readouts, malformed negative state and
worker logs. Archive construction cost 0.060514786 s and no model steps.

## Remaining boundary

This closes appendable-input and preserved-history execution for this qualified
research profile. It does not establish new-task learning, native Dataset
provenance, live owner permission, system-level benefit, structural net gain or
recursive improvement. The existing original six-seed clock result stays at five
observed plus one UNKNOWN, with no new execution of that missing provider job.
The next experiment must compare real labelled readout updates, retention and
future inputs with matched initial states and explicit update/QR costs.
