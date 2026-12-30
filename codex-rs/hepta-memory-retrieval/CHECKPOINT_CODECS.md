# Bounded Memory checkpoint codecs

This restoration keeps graph bytes, historical Recall archives and current typed
Recall bytes distinct. Content digests identify bytes supplied by an existing
owner; decoding does not establish owner freshness or grant write authority.

| API | Value | Wire schema | Limit |
| --- | --- | --- | --- |
| `encode_engram_checkpoint_v1` / `decode_engram_checkpoint_v1` | current `EngramSnapshotV1` | original `HEPTA-ENGRAM-CHECKPOINT-V1\0` | 1,048,576 bytes |
| `encode_recall_checkpoint_v1` / `decode_recall_checkpoint_v1` | `LegacyGeneratedRecallV1` | original `HEPTA-RECALL-CHECKPOINT-V1\0` | 524,288 bytes |
| `encode_recall_checkpoint_v2` / `decode_recall_checkpoint_v2` | current `GeneratedRecallV1` | `HEPTA-RECALL-CHECKPOINT-V2\0` | 524,288 bytes |

## Historical Recall V1

The original archive stored a sorted list of contradiction group digests, with
no polarity. The current runtime stores proposition digests with explicit
Supports/Opposes polarity and uses the newer recall-packet digest domain. A group
digest cannot supply the missing information.

The V1 codec therefore returns explicit `LegacyGeneratedRecallV1`,
`LegacyRecallPacketV1` and `LegacyRecallSelectionV1` values. Their field layout,
logical V1 digest framing and historical validators are retained independently.
They can be inspected and encoded back to the original bytes. There is no
conversion into a current Recall value, no guessed polarity, no recomputation of
an old logical identity under a new domain, and no fallback from the V2 reader.

The original branch's root V1 codec function names are retained, but their
argument/result type is now the explicit legacy type. This is a deliberate
source-level distinction required by the already changed current Recall type;
it is not claimed to be an unchanged Rust signature. Current producer and
persistence callers must explicitly use the V2 functions.

The shared generator-receipt and engram-resource validators are byte-identical
to the historical implementations. Historical engram receipt validation is
isolated under the legacy Recall value; it does not replace the stricter current
runtime validation. In particular, accepting an archive is not admitting its
engram receipt for current execution.

## Current values

The graph field layout and digest framing remain V1. Graph decoding still runs
the complete current `EngramSnapshotV1` validator, including its current resource
bounds. The unchanged wire schema does not promise that records rejected by
later logical validation will be admitted.

Current Recall encoding writes each proposition digest and polarity explicitly.
The complete current generated-recall validator runs after bounded serialization
and after decoding. Its generation, candidate count, generator-completeness evidence,
canonical ordering, engram and digest checks remain in place. Authority remains
DENY_ALL. Unknown tags, wrong schema, trailing bytes and wrong owner-provided
content digests are rejected. Collection counts never reserve an unchecked
allocation; the original 32,768 element cap and overall byte limits are retained.

## Integration and verification

These codecs do not migrate a database or refresh a recovery witness. An owner
may retain an old V1 archive for inspection. Producing a current V2 checkpoint
requires its normal current source and authority path; reading old bytes alone
is insufficient. Existing database migration versions must not be overwritten.
The Memory state/persistence and migration integration is a separate source
stage and is not claimed complete by this codec package.

The original graph corruption/length tests and complete selected/abstained tick
round-trip assertions are retained. The latter explicitly exercise V2 for the
actual current producer. Additional tests pin the original V1 byte fixture,
retain both current polarities, reject cross-schema fallback and distinguish
historical archive validation from current execution validation.

Run the repository's original gate on the complete composed source:

```sh
just test -p codex-hepta-memory-retrieval --locked
```

Source review and private patch checks do not imply that this gate, the strict
compiler gate or a platform test has run.
