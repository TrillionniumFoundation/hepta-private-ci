# Full numbering with one-byte empty frames

A follow-up to [phase coding](../direct_flight_mux/PLAN.md). Keep all
144 unique publication ordinals on a K=4 session. Distinguish all
ordinals with no alias within a single direction, link and session.
One outstanding proposal at most and a separate final FFFF after
the last installation, exactly as before. No new application clock.
Retain unambiguous stale-frame rejection. Keep setup and closure.

Compare the full two-byte header with untouched rank bodies against

* A header-only change. Reserve 144 first bytes for empty frames,
  198 nonempty descriptors with 144 two-byte headers each and
  three-byte escape for the rest. Preserve every rank body. Show
  why 199 complete two-byte groups do not fit.
* Joint coding. Reserve the same single bytes for empties. Group
  nonempty masks by the original ranked payload length k, possibly
  with different numbers of changed directions. Re-rank within that
  bucket together with the whole ordinal. The next two prefix bytes
  directly specify k and the remaining body stays k bytes. Prove
  the maximum unambiguous session length for the no-expansion
  property relative to the original full headers with these lengths.
  Account for the terminal and rounding. Check whether the general
  prefix capacity bound and the achieved length agree.

Exhaust the phase pairs for stale duplicates. Check every shell,
truncated bodies, unused codes and false or missing terminal
receipts. Include a full ordered counterpart and the implicit and
day profiles as cost references, explicitly retaining their alias
limits. Never assign unconditional credit to a compressed phase.

On existing [mode-11 traces](../direct_flight_delta/README.md) only,
repeat the exact K=4 actions, prior searches, prices and daily
boundaries for both rosters, the 16 × four perturbations and the old
calendar kept separate. Verify every up- and downstream installation
under independent orderings. Measure byte totals and the incremental
processing costs and compare the new full codes with the previous
short profiles. For a real stream test, take the first archived
placement of each original calendar, freeze 144 provisional
differences from already-paid responses, and send actual changes on
seven AF_UNIX links with eight local processes. Compare all three
full codes, including setup, closure, combined receipts, wall, CPU,
codec, tails and a throughput sensitivity. Keep HIA and C for the
same reduction and Python for framing. Repeat in reverse order.
Replay with the original data and no new labels. Claims concern
state transport, not improved learning, service utility or consensus.
