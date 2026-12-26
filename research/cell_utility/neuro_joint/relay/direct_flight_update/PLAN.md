# Native daily learning before the next price message

Replay the [sealed prior experiment](../direct_flight_prior/PLAN.md)
using both HIA v9 native execution and optimized C. At each local
close feed a complete 384-slot day to each update kernel. Withhold this
date's values until after this date's forecasts. Keep the previous
outputs active on missing data. Compare the next state against the
previous integer implementation and drive the prior publication and
authorization comparison independently from each native trajectory.
Check all candidate, transmitted and grant decisions and final net
against the old receipts. Only old paid observations, no paired data.

Both implementations read little-endian unsigned 64-bit words. Inputs
are a mode, date number and 384 triples of count, accumulated sum and
this date's high (UINT32_MAX as missing). Outputs are 384 updated count
and sum pairs. Validate all coordinates and shapes before altering
output. Include no observations, maximum fare, bound violation, malformed
sizes and an invalid final slot. Require the old count not to exceed
the number of earlier dates. Neither implementation uses floating point.

Modes are direct addition and unreduced count-normalized gradient.
For the latter compute the common-numerator difference without a
negative intermediate, then an exact integer division for each mature
nonempty coordinate. The normalized backward update after algebraic
simplification uses the *same* addition kernel with identical bytes.
No separate speedup can be attributed to a name change. Keep the
same validation and byte contract in C and HIA. Check what arithmetic
remains in compiled code by disassembly where available.

Measure per-language build/load, packing, single calls, decoding, and
one C driver invoking each already loaded function 16 times on the same
unmodified input, divided by 16. Compare a 384-entry publication slice
against the host implementation in the same trajectory. Include
CPU and elapsed time separately. Do not infer a whole system training
speedup from hot repeated calls on a deterministic batch. Verify in
two traversal orders and store compact timing totals without raw data.
