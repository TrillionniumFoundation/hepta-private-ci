# Lossless patches relative to the pinned public simulator

Freeze the attached-length protocol of direct_compose_needed in the
training-fixed sender order for the majority, error-before-majority
and state ranker choices. Reuse only public simulated held candidates.
Do not transmit real user or tool contents. Keep original metadata,
canonical raw lengths, activation order and exact state query choices.
Compression is applied only after a sender is asked to return its
canonical sparse final state. Receiver reconstruction must be byte
identical to the complete earlier canonical payload. No approximation,
no substituted labels and no changes to the selected candidate.

Compare raw bytes, zlib level 6, a reversible changed-record patch
against the fixed typed public database, zlib level 6 of that patch,
and the shortest of the four including codec selection cost. Report
frame headers, worst individual frame, aggregate protocol bytes,
query counts, reversal frequency and model choices. Raw requires no
added length when its canonical size is already known. Other fixed
formats carry a four-byte length. Mixed selection carries a mode byte
plus any required length. Test record insertion, nested objects, list
order, repeated elements, scalar types, floating point signs, empty
states, changed field sets and invalid reconstructions.

A sender uses a patch only under an explicit common release profile
and receiver database match. All peers already have the public
simulator for the earlier work. Count both conditional preinstallation
and a separate cold receiver needing the full pinned public database.
Charge handshake and per-message overhead independently. Model missing
receiver data with a known compatible common representation as raw
fallback. Reject a mismatched simulator profile before committing
a state. For an undecodable or byte-inconsistent payload reserve an
explicit rejection and at most one raw retransmission. A second failure
blocks the decision. Count these attempts without crediting failed
work. Report independently the trusted local matching assumptions
and that no transport integrity mechanism is being evaluated.

Time parsing and index construction, encoding and full reconstruction
by CPU and monotonic clocks in the same process. Separate deterministic
accounting from noisy measurements. Use seven balanced repetitions
per domain, each containing the entire state-ranker request workload
without deduplicating calls. Compare single-run and 10- and 100-run
amortizations, and report the break-even transfer rate when the
additional CPU cost is positive. Exclude model execution, fitting,
physical transfer and unrelated process startup. Publish only
aggregates. No external requests or approval of business actions.
