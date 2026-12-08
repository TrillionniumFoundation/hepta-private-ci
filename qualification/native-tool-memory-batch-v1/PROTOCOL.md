# Explicit public Tool Memory batches — PRETEST

## Concrete bounded-source gap

The native shared Replay scope allows at most 16 grants across all owners.
The original 14 individual Tool observations plus the new five-call task would
need 19 grants if represented independently. The existing native request codec
correctly requires every complete prior body/window in the current source set.
Passing only the five new bodies to a child with a complete prior would bypass
that current-source rule. The rule and the global 16-grant bound stay unchanged.

## Closed content contract

`hepta.public-tool-exposure-memory-batch.v1` contains only `schema` and an ordered
`bodies` array. Each entry contains the complete original `body_utf8` and its
`body_sha256`. The byte representation is canonical JSON plus one newline, at
most 64 KiB including that newline, with one to 32 distinct complete bodies.
Every member must independently pass the original strict V2 exposure parser.
Nested batches, duplicate bodies, ambiguous JSON, private fields, digest changes,
empty arrays and over-limit content are rejected. Conflicting variants with the
same original source ID remain distinct complete bodies. UNKNOWN remains present.

The wrapper preserves member order and all original source, request, world,
episode and context identities. A wrapper digest is a Memory content identity;
it must never replace a member's source ID or create an extra observation.
The existing child projection still sorts/deduplicates exact body bytes as
before. Full wrapper bytes and all actual Memory/citation/grant metadata remain
in the owner proposal, signed freeze and complete transition proof.

Only explicit proposal V3 can expand batches. V1/V2 proposals remain single-body
content and reject batches, even if an outer document is rehashed. V3 requires
the complete original Artifact lineage and exact separate counts for Replay
grants, body copies and unique bodies. The ten-file producer and all child
request/output schemas stay byte-compatible. No original record is rewritten.

## Required next actual-owner stage

An explicitly new batch reception must append every complete member as its own
FileObservation SourceDraft in original order and retain every returned citation.
One Memory body stores the complete wrapper and cites all member SourceDrafts;
no citation digest or model summary replaces those originals. A single actual
Replay grant covers that exact Memory revision. Revoking that grant or changing
that current Memory revision makes every member unavailable through the batch.
The next current-source admission must fail when any required prior body/window
is absent. No individually revoked old grant may be silently repacked or renewed.
Any new reception/authorization is a distinct explicit owner transaction.

For the concrete continuation, retain the complete 14-body prior, all prior
windows and their ancestry, then admit five complete new observations under an
explicit fresh batch grant. Native source scopes must cover both current grants,
and the new stage window requires its own original intent/attempt join. Same
text, a wrapper, or an old read never supplies fresh tool authority or a goal
label. A future all-source size/count limit remains an explicit bounded failure.

## Validation and scope

This phase adds only a content codec, complete Dataset/history joins, and narrow
data tests using existing original public bytes and disclosed synthetic mutants.
It runs no Rust test, child, signer, tool, fit, forward or cohort. Tests remain
PRETEST until the parent's unique frozen-source gate. Real batch reception,
withdrawal, cold replay and continuation are separate required owner stages.
Old 14-grant execution evidence is unchanged. Independent science N is zero;
historical native execution custody is false; GoalError labels are zero;
DatasetSnapshotV3 and adoption are not granted.
