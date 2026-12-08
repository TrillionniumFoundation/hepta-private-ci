# Complete kinetic state owner: PRETEST

The two source modules preserve the complete original fast, refractory, slow
and recurrent eligibility arrays at the one-second cut. A third eligibility
axis is zero only because the derivative is conditional on that carried cut.
The original 26-component head remains a separately named legacy observation;
the new read has 226 actual aligned state coordinates and all three derivatives.
No new full head is fitted or silently stored in the old head schema.

The actual kernel references are checked, not merely their metadata: model
geometry and parameter objects must still reference stamped arrays, the clock
dictionary must reference its complete stamped arrays, and the domain/physical
clock/backend/axis metadata and all static bytes are rehashed. Every live state
array has an exact roster, dtype and shape; the complete consumed input prefix
is preserved. A failure makes the context unusable for subsequent advancement.
This is local numerical integrity, not native CURRENT or a security boundary
against arbitrary Python code already executing in the same process.

All returned kernel arrays are retained before postchecks. Failed kernels keep
their actual elapsed wall/CPU, input state, and any preceding returns. Transition
counters distinguish the scheduled stage bound from completed-kernel stages;
the exact number of internal transitions in a failing original propagate call
is not instrumented and is not claimed to be zero. Nested wall/CPU timers are
not additive independent costs. The eventual run timer charges the whole job.

The state provides original-cut restore, checked-prefix advance, read, and a
complete snapshot with origin/current arrays. This source phase has not decoded
an NPZ or executed a model. A durable cold codec, actual separate-process restore,
mechanical negative cases, fixed finite differences and frozen trial budget
remain to be implemented and reviewed before numerical execution.
