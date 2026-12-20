# Durable evaluation risk allocation: qualification plan v1

This research host component implements allocations for the existing fresh-gate
derivation. It stores one immutable risk family and exact allocations before any
independently controlled label release. It contains no label reader, learner,
scorer, network client, production owner or execution permission.

## Conditional claim and implementation obligation

Let the family risk budget be alpha in (0,1). Round t receives
alpha_t = alpha/[t(t+1)]. Its M_t explicitly named claims each receive
alpha_t/M_t. If, conditional on prior history, each claim's probability of an
erroneous assertion is at most that allocation, the union bound gives risk at
most sum(t>=1) alpha_t = alpha. Round-to-round independence is unnecessary;
within-round conditional sampling/scoring assumptions still apply. Through T
committed allocations the exact spent amount is alpha*T/(T+1).

Commit must precede returning an allocation to the caller. An identical request
retry returns the same round; changing its plan is rejected. A panel ID cannot
acquire a second allocation in the family. BEGIN IMMEDIATE serializes new rounds.
RESERVED, UNKNOWN, HOLD, ACCEPT, REJECT and FAILED all retain their allocation.
UNKNOWN may be resolved once; a terminal result is immutable. Reporting an ACCEPT
records a caller's result, not independent validation of the numerical gate.

Panel IDs do not establish independence, candidate freeze timing or permission
to reset global risk by creating another file or renaming the family. A real
evaluation owner must retain/select the applicable family, control data release,
enforce the fixed sample count and single look, and validate the decision. Family
fields bind objective, evaluation unit, data owner and numeric profile. Each plan
binds source freeze, candidate set, profile, claims, panel and sample count. IDs
are consistency bindings, not admissions or cryptographic authentication.

## Fixed first-run qualification

Freeze ledger.py, check.py and this plan before running. Use Python 3 standard
library and a new output directory. Only tiny owned SQLite files and local child
processes are created; no confirmation data or model weights are read.

1. First allocation, exact fractions and idempotent readback.
2. Changed request bindings, reused panels, malformed family/plan and capacity
   exhaustion reject without spending a new round.
3. RESERVED -> UNKNOWN -> HOLD, terminal idempotence/mismatch rejection, and a
   separate FAILED allocation all retain spend after close/open.
4. A real child commits then exits with code 71 before returning. Parent reopen
   recovers that allocation without a second spend. This models lost reply and
   process exit, not power loss. Retain pre-reopen database/WAL/SHM snapshot.
5. Eight concurrent processes request the same allocation: exactly one round.
6. Eight concurrent processes request distinct allocations: contiguous unique
   rounds; process ordering is intentionally unspecified. Children await a stdin
   gate until all eight are alive, then the parent releases all gates.
7. Reopen after all children; independently recompute exact alpha*T/(T+1) and
   SQL row counts. Frozen sources do not drift. No model/native/label calls.
8. A separate family with alpha=1/(10^80-1) has a legal 80-digit input
   denominator. Derived round denominators grow to 81 digits and remain exactly
   auditable; the family input parser's width is not a derived-budget limit.
9. Two additional children return fixed invalid JSON without touching any database.
   Both exit before parsing. The expected first parse failure must preserve both
   original stdout/stderr pairs and complete process records. There are 17 ledger
   child processes plus these two collection controls, 19 total.

Parent CPU is capped at 60 seconds, every process address space at 512 MiB,
child waits at 20 seconds, and SQLite busy waits at ten seconds. Failures and
original stdout/stderr are retained. Never overwrite a failed first run.
WAL/FULL and process checks establish observed local semantics; distributed
replication, power loss, database replacement, production use and independent
label custody remain separate work.
