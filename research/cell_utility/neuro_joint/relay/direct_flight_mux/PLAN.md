# How many bytes buy unambiguous synchronization?

Keep [the combined echo rule](../direct_flight_fused/PLAN.md) and the
[ranked payloads](../direct_flight_rank/PLAN.md). Pre-negotiate the
schedule, direction, descriptor codebook, fixed limit, and one of four
profiles through the existing session context. Use 576 barriers in the
synthetic experiment and 144 for each prior K=4 mode-11 deployment.
No label, new search or schedule choice. Actual frame bodies, routing,
payments, setup and closure stay unchanged. A dedicated final two-byte
marker FFFF must never be the first two bytes of a data frame.

For each data frame encode the same 256 descriptors and a phase equal
to (barrier ordinal − 1) mod M. Compare among the following choices.

* Full. M equals the whole session. Check exact ordering on this link.
* Day. M equals 48 or 12, matching the daily synchronization count.
* Alternating. M equals two. Check the next expected bit.
* Implicit. M equals one. Derive position entirely from the stream.

Among prefix codes with complete groups of M phases per short
descriptor, favor the lowest numbered descriptors and minimize the
maximum header length first. Keep the existing payload. Check every
phase and descriptor, every reserved prefix, truncation and termination.
Demonstrate exact failure boundaries on stale data, including a false
confirmation caused by reading an old valid upload. The compressed
profiles below full need the corresponding external ordering guarantee.
Do not assume idle time supplies a free application symbol.

Run real local eight-process AF_UNIX synthetic tests with the same
576 updates and initial states. Use the full three-byte header and the
four profiles on the same C, Python and HIA merge backends. Verify
every state, every completed frame count and directional bytes.
Repeat with reversed order. Measure setup through reporting, per-round
root tails, process CPU and codec CPU. Report speed reversals.

Separately replay the existing [mode-11 traces](../direct_flight_delta/README.md)
in process. Use only prior selected answers. Restore the exact former
actions, public tables, prior ten-bit prices and per-call accounting.
Compute realized bytes for combined ranked and all four new profiles
on both rosters, all 16 permutations × four placements and the original
calendar separately. Include the 3,080 common bytes, two-byte terminal
per remote link and every empty frame. Verify decoding at both ends.
Report how much remains beyond full ordering, the byte price effect,
and the failure if unconditional ordering is silently discarded. Report
results as functional replay. They are not evidence of an improved
policy, an independent sample, real packet latency or useful work.
