# Isolating the cost of a sparse quote codec

The previous [32-slot encoding](../direct_flight_windowcode/README.md)
cut bytes but took longer on the CPU. Complete quotes occupied
well below two percent of frames. Give both the literal key and
ordinal key implementations an identical fast path for frames
containing only a support delta. Keep both earlier implementations
as controls. On other frames either honor the existing decoder or
decode an unaccompanied complete price and its support directly.
Require all four implementations to reproduce the same typed
fields and to match the former wire exactly within their respective
formats. Explicitly test range, terminal, truncation and trailing
data checks.

Run on the same public task streams and clocks. Replay both roles,
17 assignments separated into the old one and the other 16,
both traversal orders, three supply policies, final broadcast and
known targets. Within each logical path materialize the exact input
sequence once. Measure encoding and decoding in contiguous batches
with a common driver, reversing method order in the other traversal.
Account for complete measurements including all unchanged temporary
and empty frames. Separately time the frames containing a price and
report how rarely they occur. Record the wall and CPU costs, wire
lengths, assembly of the replay tape and the serial bandwidth
break-even point compared with the fast literal control. This
experiment has no new tasks or external data.
