# Census classification repair v2: static only

Prior source is retained unchanged:
writer_terminal_census.py,45014 bytes,
SHA2563b48ffbb39b521897dd8233ebb8700ff37070dd778e7b1fd43e3f0f68007b748,
Git blobff363b02c7c6c6b69f71d0f364fd8f01d2ebbecf.

New proposed source:
46043 bytes,SHA2563b5346ae3d472bb07fae95543ceab2cffd53e2c402713793ac31ecfd2b5bd0ad,
Git blob4d71d1484d1c9b1c50dee61b1bdb0339b77a1178.
Exact eight-location replacement patch:
4293 bytes,SHA2565ffbbf4ceef1423b288075f5a80401aab61ac4183ba831dbd1f0fc79d715ad65,
Git blob8ef2ea6004faee0d59fe5730da290ccb9aa5a4dc.
Both new originals were fully read back from Git and match retained text.
No ref/branch was updated by this author.

## Two independent review findings and precise repair

1. The prior proposed PTY adapter allowed missing/null identity equality.
   The new source requires both session fields to exist as nonempty strings and
   match. More conservatively, even that proposed field match now remains
   terminal_supported=false, with an explicit unqualified-provider classification.
   Actual provider terminal schema has not been independently qualified.
   The script does not certify source-copy exit from a guessed record shape.

2. Invalid receiver/source-check metadata was recorded in global problems but
   remained in the raw dictionaries; downstream local classifications could
   still say success. The new source adds explicit valid_receiver_tokens and
   valid_check_tokens. Standalone checks, intent-linked checks, successful
   receiver deliveries and the outer source-check adapter require those sets.
   A failed validation therefore propagates to the relevant unknown status.

The original source never ran and always disabled automatic/manual admission
generation. These were draft classification inconsistencies, not an observed
incorrect archive verification. The repaired source is likewise not run.

## Scope unchanged

The 749-batch inventory, original176/new2247 provenance, metadata-only checks,
15s hard CPU/256MiB/30s Python alarm, all original hashes, unknown/failed lifecycle
semantics and no-PID/no-payload/no-writer guarantees are unchanged.
No receiver/verifier/remote/model/optimizer/DP call was made.

A separate static addendum now binds the actual published10859-byte caller and
4274-byte config from commit622914d5d54edffefc03e893fb8e0d6069a41638:
SCHEDULER_SCHEMA_BINDING_ADDENDUM.md,
6978 bytes,SHA256c93fb99eaf807cfd25d011c5ed15bcf1a440fc13f1476c66cddcbc124445535c,
Git blob9f33add76f46731ca61df4116847afdcdd7a5a5b.
It corrects the provisional two-in-flight-read wording: one real failed RPC had
zero receiver calls; the next two orchestrations were rejected before any h call.
Local metadata effects remain subject to original filesystem reconciliation.

## Remaining gates

- Independent read-only review of this exact v2 difference.
- Final source AST after workspace recovery; no interpreter source invocation now.
- Versioned actual scheduler-index adapter, or carefully reviewed original-file index.
- Explicit actual source-copy provider terminal identity/schema.
- Complete byte retention, all known writer exits and no pending requests/ingress.
- Separate operator-final admission and original final verifier.
This source draft cannot satisfy or bypass these gates by itself.
