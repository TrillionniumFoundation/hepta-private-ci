# Exact reconstruction without a receiver-side public database

Use the original attached-length fixed-order state-ranker request
groups from the pinned local τ² replay. The goal is deterministic
byte reconstruction at the receiver. No task label or unsent future
payload is available to the codec. No real transmission or user
traffic. Index the three simulated links by sender. Never borrow
another sender's dictionary. Add no static baseline rows.

Compare raw and independent zlib level 6 with zlib using only the
last 32768 acknowledged canonical bytes on that same link. Reset
on every new synthetic task (primary), every new trial group, or
every new frame. Never reuse history across synthetic task keys or
teachers. Under the primary treatment a single immutable benchmark
task and teacher represent one isolated simulated principal with
four repeated trials. This models explicit reuse in that same
public fixture. A task key cannot establish identity or permission
in live software. The stricter per-trial reset models distinct
sessions and does not allow this reuse. All links clear on a change
of simulated task, even if the new task sends no frame. Use only
one active synthetic principal per link at a time. Count actual data bytes,
mode and sequence headers, resets, acknowledgments, largest packet,
history hits, expansions and receiver-cache tails. Verify every
receiver-reconstructed frame and every final activated path.

Use the original task-hash and ordinal group sequence and sixteen
deterministic random permutations of groups. Reorder completed
groups only. Keep sender and call order within each group and do
not select a favorable seed. Report first occurrence and later
trials separately. Measure direct zlib, bounded history and shortest
of raw, independent and history under matched control framing.
Compare all-in to the earlier simpler independent zlib frame too.
Include five paired timing repetitions over the original schedule.
Keep physical network, user consent and unrelated preprocessing
outside the interpretation.

Model stop-and-wait on trusted local sessions only. A missing
acknowledgment cannot authorize a sender dictionary update. Reuse
a response only for the one exact pending sequence. Keep receipt
counters and a finite lifetime before sequence wrap. One retry
after missing acknowledgment must not apply the body twice. Treat
lost reference state or undecodable frame as requiring an explicit
dictionary reset and independent retry or refusal. Reject a second
failure. Probe equal-length but different prefixes with no assumed
transport protection. No live account, user content, external
communication, authorization or validation-service claims.

Each new task or stricter trial boundary explicitly resets all three
links, including dormant ones. Charge three bytes for a reset and
three for its echo per link. Per-frame mode resets only the activated
link at each frame in addition to all task boundaries. Each data
frame has a one-byte codec tag, a two-byte sequence number and a
four-byte payload length. Charge three additional three-byte
records for receiver acknowledgment, sender commit and final
receiver receipt. The sender may rely on this frame only after the
final receipt. Charge the entire attempted packet even if a reply
is lost. Stop before the 16-bit counter wraps. Measure primary
one-ack-loss, final-receipt-loss, receiver-cache-loss and repeated
failure costs per frame and retain full successful controls.
