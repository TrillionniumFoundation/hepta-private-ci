# Commit a common-direction cache until this wave's reply

Test whether an explicit, current receiver decision can avoid the unseen
state in [the rolling comparison](../direct_cache/README.md). Keep the
original star roles, seven uploads and seven direction deliveries, 12 public
streams and all eight starts. No new tasks. Old quotes, nominal ledger and
model choices remain unchanged. Charge all incremental application bytes.

## Decisions

Every owner uploads the same absolute summary. At upload time each remote
can mark the preceding common direction as held through the next direction
delivery. A remote with a missing, expired or wrong-wave base must decline.
Count the extra state at both ends. The current root also needs the preceding
direction locally. No transfer of its predecessor's upload summaries.

* Replay absolute-only and optimistic downlink difference controls.
  Optimistic always assumes the other end still has the previous copy.
* Primary policy uses a distinct upload opcode to signal a held copy for
  the immediately preceding wave in a trusted ordered session. The header
  width is fixed. Compare an explicit one-byte version field charged even
  when the receiver declines or wave one has no base.
* Compare holding a copy without a declaration by sending an optimistic
  difference with a fixed 24-byte savings threshold. Other differential
  policies use the one-byte threshold. Always compare full framed lengths.

The decision uses only the current root's local base and actual received
messages. No external loss flag or future confirmation. For each policy
reuse one encoded absolute and at most one encoded difference among the
seven outgoing envelopes. Use the existing Python codebook for validation.
Verify all normalized frames, original model and installation records.

## Loss and repair

Normal, and pre-declaration loss of the previous common direction at the
first two non-root recipients on waves 2 and 4. The latter matches the
direction component of the previous loss panel. Include a root-only loss
on the same waves to test that a new root can decline compression without
its local copy. Stress the premise by deleting the first two recipients'
held copies after the upload and before direction delivery on waves 2 and 4.
In that case count the actual additional request and absolute repair.
Incomplete repairs, wrong versions and missing installation echoes fail
closed. Include a synthetic partial-wave accounting test with no model
credit or installation after failed restoration. No assumption of a
successful transaction on restart.

## Report

Under truthful, honored declarations, prove or refute a per-link bound
against absolute coding. Count any additional bytes, repairs, attempted and
successful differential deliveries by stage, all prefix balances and
unfunded suffixes. Demonstrate whether the policy still changes when the
root changes every time. Use in-memory complete frames, measure preparation,
upload and direction CPU and wall time separately from audits. Use two
independent full launches and compare non-timing results exactly. Bind the
program before measuring the archive. This tests causality and byte costs
under explicit state retention, not a memory lock across machines.
