# What can be confirmed using the next application message?

Continue the [eight-process synthetic test](../direct_flight_rank/PLAN.md)
with the same 576 barriers, seven preconnected local links, setup,
shutdown, per-day truth and earlier verified changes. Compare
explicit two-byte receipts to combining them into the next valid
message on that same link. Reuse the one-byte type descriptor and
two-byte current sequence. This assumes a fixed common clock,
pre-negotiated codec, reliable ordered links, exactly one search
batch per sequence and per-link stop-and-wait semantics. No
third-party settlement, asynchronous consensus, retry-in-place,
reconnect, delayed application or evidence of model quality.

* Root emits the reply for n only after accepting the upload for n.
  A peer counts its upload confirmed only after validating and
  installing the matching reply. The root transmitting a reply does
  not itself confirm receipt.
* The peer emits upload n+1 only after installing reply n. A root
  counts its previous reply confirmed only on acceptance of that
  next upload or the explicit final two-byte echo after the last
  installed reply. Close is not an echo. No extra upload at the end.
* Preserve separate attempted, applied, confirmed, pending and
  interrupted counts on both sides. Disallow stale sequences,
  out-of-order messages, duplicate application, incomplete frames,
  and missing or wrong terminal confirmations. Abandon on a fault.
  Never equate proposed or delivered rows with confirmed service.

Exercise all prefixes of the clean message order and actual local
stream failures. Report exact payload and confirmation lengths,
including final completion and setup. In completed runs verify
all endpoint states and compare the full accounting of paired
protocols. Re-run explicit and combined in the same experiment for
legacy records, ten-bit changes and ranked changes. The latter
two run with Python, HIA and C reductions. Reverse order. Separate
end-to-end processing, startup and reporting overhead, per-peer
and total process CPU, median and tail times. Do not claim faster
control from an application-byte bound.
