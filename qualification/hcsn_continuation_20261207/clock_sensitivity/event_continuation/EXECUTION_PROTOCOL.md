# Frozen actual-input mechanism experiment

Start from the existing complete base capsule, manifest
`910c965c03a231921e319efd5eb4333b7d67492eb317111e5141ebd329b75c56`,
external integrity anchor
`c818150a6a6f30e5f8facee7bdfd399bec0e4e57e9e09c59fd9984ed8cf4d40d`.
Its 8 existing contexts are seeds 860201/860203, HCSN/ordinary linear and
25/12.5 ms model clocks. The batch contains the same four exposed TRAIN rows.
No old completed scientific experiment is rerun, and no additional independent
population is claimed.

Preserve the first 40 input frames exactly. Replace frames 40–42 by the fixed
inputs `(0.25,1,0,0,0)`, `(0,0,0,0,0)`, `(0,0,0.75,1,0)` for every row. Write the
entire canonical event stream, source pins, initial history and all three prefix
digests before the first model process. Keep the original episode and member
roster bound independently of each following request.

Run four fresh positive workers: advance to 1.05 s, cold read at 1.05 s,
continue that state to 1.075 s, and directly advance the initial state to 1.075 s.
The cold read and segmented/direct endpoints must match all 264 arrays and
48 readout arrays bitwise, with identical shape/dtype. A's new write must retain
B's previous bytes at the first endpoint; B's following write after cold restore
must retain A's new bytes. This is stateful input processing, not readout learning.

Seven negative workers must reject before any kernel attempt: changed consumed
frame, changed episode, changed member order, wrong start clock, unaligned end,
same-clock rehashed coordinate change, and the old V1 loader consuming a new
schema. Completed replay must return the original receipt; pending work must
remain UNKNOWN/readback-only. These add two further fresh OS processes and
zero numerical steps, for 13 spawned processes in total.

All positive comparison work is charged: 24+0+12+36 = 72 engine steps,
72+0+36+108 = 216 kernel calls/attempts. These are zero-fit mechanism steps,
not samples of system utility. Report every worker duration, state count,
kernel time, source/restore/save/read cost and full process logs. Preserve a
failed run before any correction. The runtime stays the independently pinned
ROG Python/NumPy/CPU environment; changing it would invalidate the inherited
numerical source qualification. Current authority remains DENY_ALL/HOLD.
