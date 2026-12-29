# One explicit register-plan candidate

`MACHINE_PLAN.json` fixes one prospective v5 allocation for the already
admitted pair-numerator Core. `PROTOCOL.json` freezes the same 430 cases,
one warmup and three measured repetitions before plan admission or execution.
The new baseline and candidate must be emitted and verified in one fresh
context; the old expired context cannot supply their execution receipts.

The live intervals permit Q and p0 to share r8, w0 and p1 to share r9, and
the dead guard results and final numerator to use r12. w1, x0 and x1 occupy
r15, r13 and r14; mass uses rbx. Intervals overlap inclusively, so no input
and result of the same instruction share a physical register. r10/r11 remain
the explicit scratch registers. The selected leaf uses no returning Core
calls. The backend must independently validate these assertions.

The v5 representation can omit stack slots assigned to registers, while
preserving all input guards and required saved state. Additional callee-save
instructions and linker layout can offset that reduction. Actual final-image
refinement and the complete frozen workload are mandatory. An ordered timing
difference alone does not demonstrate an end-to-end advantage.

Only this fixed candidate is registered. A rejected plan, incomplete proof,
wrong return, trap mismatch, cost regression or inconclusive result will be
retained. There is no automatic search, source rewriting, guard removal,
production adoption or foundation-model quality claim.
