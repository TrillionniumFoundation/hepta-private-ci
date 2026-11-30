# New graph-posterior SIGN/CONF diagnosis

This is one new evaluation on the original five parents and their original 32 GEN graphs. It is not a replay of the unavailable historical Bank83 score archives. There are no new worlds, parameters, gradients, optimizers or hidden evaluations.

The complete original protocol is authenticated first. It fixes the exact 170 input files, graph ordering, cached-H row ranges and state-order digests. Every file is hashed before any model call. The model and graph bytes actually decoded are checked again; complete input hashes are rechecked after all work. The original H words are never recomputed. Each graph's keys are independently compared with its canonical states and original state-order hash.

## Four newly computed arms

| Arm | Terminal direction | Terminal magnitude | Continuation/STOP words |
| --- | --- | --- | --- |
| KEEP | Original readout | Original readout | Original readout |
| FULL | Stored graph posterior | Stored graph posterior | KEEP |
| SIGN | FULL | KEEP | KEEP |
| CONF | KEEP | FULL | KEEP |

Each world's KEEP comes from one newly executed original `strict_scores` call on its original 4×49 head and cached H. FULL constructs `1−2p, 2p−1` from the authenticated graph's stored `posterior`. The unchanged sign-confidence core makes SIGN/CONF by swapping original terminal words, with original action-index tie priority.

All four full policies are newly evaluated: **160 readout calls / 72,374 rows and 640 ordered-F64 policy DP plus occupancy passes**. The unchanged core performs 160 exact graph validations, with zero exact policy DP. Its `saved_reports_reused` counter names the two immediately preceding evaluations in this same new process, not historical cached results.

SIGN/KEEP and CONF/FULL must preserve continuation and STOP class, complete occupancy words and total fee words. Exact stored-DAG weak nondecrease of SIGN versus KEEP and FULL versus CONF is conditional on all-state true terminal winner agreement and nonnegative graph edges. This does not assert a universal binary64-rounded inequality. All per-world negative F64 differences survive.

Each world retains raw logits, belief, posterior, all four score/action/value/occupancy/gap arrays, full reports and the structural certificate. Contrasts, both directions of the sign/confidence effects, their interaction, all negative counts and worst losses are reported per parent. Exact rational differences of recorded F64 utility words are explicitly distinguished from exact policy values.

## Independent local ownership

`owned_process.py REQUEST_PATH REQUEST_SHA` accepts the five fields documented in the protocol: schema `hepta-single-python-owned-request-v1`, source root, protocol SHA, input locator and new owned output root. The protocol must be frozen and authenticates every executed source. Child CLI is `run.py PROTOCOL_PATH PROTOCOL_SHA INPUT_LOCATOR OUTPUT/science`. Other reviewed no-spawn numerical studies may use the same owner bytes with their own frozen `run.py` wrapper and protocol.

The owner is a fresh subreaper. It uses a pidfd only for its exact scientific leader and records every actual wait4 result. `waitid(P_ALL, WEXITED|WNOHANG|WNOWAIT)` returning **None is not emptiness**; only ECHILD proves no children. Unexpected adopted children fail the no-spawn method contract, even if they later exit and all CPU is recovered. An uncertain writer prevents directory traversal and archive construction.

The source-reviewed scientific process does not fork, start subprocesses or use GPU. It runs on one permitted CPU with each named threadpool limited to one. The current Python/NumPy binary hashes, dispatch and RN/gradual-underflow capsule are predeclared and checked again after all work. The original ROG/8757 owner is unchanged and is not claimed qualified here.

Whole owner plus all waited science CPU is limited to 120 seconds; whole wall to 150 seconds. The child has 120/125 CPU limits, a 140-second external deadline, and internal 110-CPU/130-wall checks plus a 135-second alarm. Fixed cooperative output is bounded before hashing/packing to 330 files and 32 MiB in total. The complete ZIP is independently read back. The final receipt write/interpreter tail is not separately timed and original external exit 0 is additionally required. This is not an adversarial-code sandbox or a hard preemption guarantee for arbitrary owner packaging failures.

On ordinary Python failure, all completed current-arm arrays are saved. On a hard kill, only completed world files and the last fsynced WORLD_STARTED work prefix are asserted; current work after that prefix remains unknown. Full wait4 cost is still required. No failure authorizes a replacement world or automatic second attempt.

## Controls and history

Initial local qualification ran four real complete owner cases (success, exit 7, pidfd timeout, adopted live orphan) and two manufactured new-caller controls: six passed in 0.734 seconds. The orphan case observed a live-child None, recorded both wait4 CPU results, then ECHILD; its method status correctly failed. The later aggregate output-bound regression passed in 0.004 seconds and the final caller pair passed in 0.022 seconds. Original source pins for the initial six remain in `INITIAL_CONTROL_SOURCE.json`; final focused CI has its own exact source identity.

The original Bank83 replay adapter remains DRAFT and unchanged. The original 2048 fresh schedules, four code objects and blocked cloud cleanup identity also remain unchanged. This new graph-posterior diagnosis grants no production promotion or generalization claim.
