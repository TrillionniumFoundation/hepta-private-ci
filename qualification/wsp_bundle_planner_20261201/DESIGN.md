# Bounded bundle planner v1 — DRAFT interface and proof obligations

## Scope

A standalone standard-library Rust research module. The module can materialize four byte images from frozen parent-relative replacements. Only one closed public ReLU fixture can produce AcceptedRestored. It has no MCP registration, session capability, model loader, provider, arbitrary external verifier, publication or adoption interface.

All candidate construction and quality execution are currently NOT_RUN. The uncertain local source-write attempt is not an execution source. The immutable Git texts and their pins are authoritative for this draft.

## Minimal API

- prepare(Input, &mut Work) -> Result<Plan, Failure>
- Plan::case(KEEP/A/B/AB) and Plan::prefix(): read-only retained bytes/census.
- Attempt::new(Plan, &mut Work): consumes the non-Clone plan and creates a bounded isolated copy.
- Attempt::run_public_fixture(FixtureMode, &mut Work): source-owned evaluator only.
- Attempt::reconcile(): read-only current phase/reason/cleanup flag. No retry or repair.
- No constructor for a Runtime candidate, certificate or publication grant exists.

Plan fields are private and no deserializer exists. Input is untrusted data: matching observed_parent against expected_parent verifies exact declared words, not caller identity. A future actual-input owner must authenticate source, complete parent, layout, protected mask, method, limits and semantic attempt before calling it. Current executable accepts no external inputs or CLI arguments; the fixed public fixture supplies all of them.

## Frozen composition

A/B consist of absolute (index, before, after) replacements. All before words refer to the same full parent. Within and across patches there must be no repeated index. All new words must be finite binary64 encodings; old/new signed-zero words remain distinct because comparisons are bitwise. No floating arithmetic occurs in this planner.

Images are copied independently: KEEP=parent; A=parent with A; B=parent with B; AB=parent with A union B. Protected words are compared in every completed image and again before evaluation. No score is an input to prepare; all four images exist before evaluation. Thus a neutral or negative A score cannot prune B or AB.

The generic byte planner does not enforce an original Q147 radius, model schema or financial objective and cannot certify such admission. The closed fixture admits only a three-word image [-1,-1,7], protected mask [false,false,true], and source-defined +/-1 operators. It never produces a real-model candidate. Any actual Hepta adapter would need its original complete gates as additional mandatory conditions, with a separate source review; this draft does not add that adapter.

## Counts and retained prefixes

Hard structural bounds: parent 1..1024 words, each patch 1..128 replacements, their disjoint union at most 256. At most four retained branch images. Maximum logical work allowance is 100000. Each fixed control supplies its predeclared allowance.

Work counts are defined checked operations: explicit word comparison/read, word copy/replacement, source arithmetic and evaluation/final-check admission. They are not CPU instructions or an exhaustive count of allocation, mask indexing, serialization, hashing or loop overhead. The future outer owner must measure all CPU/wall and output costs. Attempted work is charged before the limit check; completed work increments only after admission. Nothing refunds these counts.

A failed prepare retains completed and partially materialized branch images with stage, parent/replacement progress and counts. Attempt evaluation retains each successfully returned exact output immediately. It does not replace unreturned output with zeros. Initial parent-copy failure may omit the duplicate partial parent copy: complete immutable input parent already exists, no edited image was produced by that copy.

Known completion or failure copies every sandbox word from the retained parent and compares all words. This bounded compensation is reserved separately from the exhausted ordinary work allowance; actual compensation writes/reads are counted and are included in the future owner CPU/wall. Counter/restore failure gives UNKNOWN, not success.

## State and evidence

Ready -> Running -> AcceptedRestored / RejectedRestored / FailedRestored / Unknown.

All terminal states refuse run_public_fixture again on the same handle. Unknown retains the original images/prefix and does not assert cleanup. Reconcile never runs the evaluator or mutates bytes. These are in-memory properties only: a new process could create a new handle, so this module alone does not prove global semantic once-only. The required external owner must claim the fixed identity durably before dispatch and prohibit new-identity replay after UNKNOWN. No filesystem journal or crash recovery is implemented or claimed here.

AcceptedRestored means the fixed synthetic fixture's final AB improved its declared loss and its isolated sandbox is back at the exact parent. No active model ever receives these images. All branches remain immutable evidence. Final AB is predeclared, not picked after looking at the four scores. A real final held-out test and publication decision are outside this module.

## Three necessary controls, not yet run

1. Complementarity and retention. Frozen x=1,2, parent (-1,-1), independent analytic expected outputs (0,0),(0,0),(0,0),(1,2), loss sums 5,5,5,0. Check the four independent images, neutral A retention, exact I=5/2, full success compensation and no completed-handle replay.
2. Mandatory input/plan gates. Five fixed refusals: wrong parent, protected address, overlap even with identical target, infinite replacement, incorrect before word. Sixth fixed subcase exhausts logical work at 20, after KEEP was completely materialized. No quality call may occur; preserve its exact completed prefix.
3. Whole compensation and UNKNOWN. Exactly four predeclared attempts: final rejection, known failure after A, simulated unknown after A, ordinary budget exhaustion at 91. Known cases restore the entire parent and keep earlier hypotheses; unknown does not claim restoration; all refuse rerun without further work. The fixed 91 prefix includes setup and exactly two returned branch evaluations.

The complete suite has five legitimate fixture attempts (one in control 1, four in control 3), six preparer refusal subcases, 14 completed branch evaluations, 28 exact evaluations of the two-layer public scalar mechanism if it reaches all planned sites. These are explicit work, not zero model computation. They are unrelated to the previous event-memory, coupled-DAG guard, old four guards or private Hepta studies; those controls are not rerun.

The public scorer uses checked i128 on +/-1 and x=1,2. This is not a qualification of IEEE floating network execution. Root-cause localization, sampling uncertainty, real checkpoint generalization and production behavior remain untested.

## Proposed execution envelope — not yet frozen or launched

One lightweight rustc compilation and one process containing exactly the three controls, standard library only; no cargo workspace rebuild. Proposed caps: compile 20 CPU seconds / 30 wall seconds, controls 5 CPU / 8 wall seconds, complete owner 30 CPU / 45 wall seconds, 512 MiB memory, 1 MiB streams and 64 MiB disk admission. Compilation/version/setup, control CPU, cleanup, archive and outer waited costs must be separately retained without double counting. No rerun after failure or unknown.

No owner/workflow is active in this draft. Its implementation, source-bound request, exact toolchain and unique dispatch gate must be reviewed before execution. Thus no claim of full-envelope or durable once-only qualification accompanies the present source review.
