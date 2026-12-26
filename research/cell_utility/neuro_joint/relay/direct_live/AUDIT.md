# Independent pre-clipping observations

The plan requires exact integer agreement. A clipped probability can hide
a changed signed sum outside [0,1]. To check this directly, worker 0
also retains the pre-clipping Q48 integer for each decision in the
current trial. After its last probability is received, the client sends
an empty audit request. The root replies with the concatenated little-
endian signed 64-bit values, then discards its temporary copy. The client
computes the unsharded integer dot product independently and checks each
integer and every returned probability. The extra request, response,
payload and wall time are charged separately. No per-event arrays are
written to disk. This diagnostic channel is a local experiment only.
