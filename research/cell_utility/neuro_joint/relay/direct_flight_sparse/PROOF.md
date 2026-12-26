# An active-coordinate edit and a normalized one-hot step

Slots are numbered 0 to 383. Every day, a caller holding its own
dictionary of counts and sums sorts only the observed keys. Given
an observed slot k, let n be the count of its earlier dates and S
their sum. An input triple of unsigned little-endian 64-bit words
contains 16(k+1)+n, S and this date's y. All triples must be in
strictly increasing k, and all entries pass validation before any
update output. A valid count has 0 ≤ n < day ≤ 12, so adding one
to the first word can never change the slot. Output pairs contain
the incremented key/count and updated sum.

Each fare y is an integer in 0 through 4294967294. A missing value
is represented by leaving the slot out. The caller must ensure the
support is complete. Sum bounds and arithmetic safety are the same
as [in the dense program](../direct_flight_update/PROOF.md).
In particular the largest accepted n is 11, the validation product
for any four-bit count is less than 2^36 and the largest unnormalized
numerator before subtraction is below 2^40. First observation just
stores y. For n>0, applying a squared-loss step of 1/(n+1) at S/n
yields (S+y)/(n+1). The longer integer operation computes the numerator

    ((n+1)S + ny − S) / n = S+y.

One division is exact. The shorter operation is equally valid as
a direct sufficient-statistic update and as this simplified gradient.
Only active entries change. On inactive entries the caller retains
the previous state. If the two caller dictionaries coincide before
a close, the active patch and dense update return identical next
dictionaries, proving equality over all dates by induction. The
conditional statement matters. A damaged inactive value, or a caller
that forgets a record, cannot be diagnosed from the active buffer.
This is local execution with trusted caller-selected inputs.

For a active observations, input is 16+24a bytes and output 16a bytes
against 9232 and 6144 for the dense path. At full support lengths
coincide. Active transfer omits checks on 384−a unchanged coordinates
and must sort a keys and merge a results. The persistent state is
still potentially 384 pairs, or 6144 bytes as a raw dense table,
excluding host dictionary overhead. Both layouts preserve the old
publication, disclosure and purchase traffic. Host peak memory is
not determined by these buffer counts.
