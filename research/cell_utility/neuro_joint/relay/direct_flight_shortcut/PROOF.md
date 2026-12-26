# Separate support parsing from price parsing

On any active day barrier the first byte of every standalone
support is below 233. All posted prices and partial offers start
at 233 or above. The pure-support test is therefore exact in
either format. The fast encoders use the original support function
and fast decoders use its original stream reader with a trailing
byte check. This path is literally shared between the two
implementations.

When the first byte is 233 through 236 there is an unaccompanied
complete price field, followed by support. The literal grammar
uses the original 16-bit reader. The ordinal grammar uses the
original window reader. At 237 the literal grammar also permits
an extended count, so the full literal decoder handles that
case. In the ordinal grammar each higher first byte in 237 through
254 belongs to a partial prefix. Locate the price or support that
follows it. On direct support reuse the literal decoder. Otherwise
invoke the full ordinal decoder. The 255 command marker is never
a valid price or support. The support-only optimization cannot
change any wire length or remove the requirement for agreed
window keys.

The tally includes 132 active barriers times fourteen directed
frames and the separately billed terminal supports. Each
nonterminal tape is built once. Allocation of the batch result
list is timed. Field comparisons and raw byte equality assertions
are outside the timed calls. The second timing pass selects the
same price-bearing rows from the tape. It is a diagnostic and
does not enter the total-path comparison. Use summed CPU time
over all active frames, including empty payloads, for each
serial bandwidth threshold. Small differences between two
similar measurements may have either sign on repeated runs.
These times are conditional on one Python process and ordered
buffer calls. They exclude remote transport and separate user
tasks.
