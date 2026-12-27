# What a local observer count estimates

Fix one flight-date key in one immutable snapshot. It has k>0
distinct observing accounts. Repeated requests by the same
account are collapsed before counting. Suppose each account is
assigned independently and uniformly to one of N Cells. Let V_i
count its observers in Cell i, and define

    g_r(v) = (1−(1−r)^v)/r
    T_r = Σ_i g_r(V_i).

The expression is integral for integer r>0 since (1−r)^v is
congruent to one modulo r. The binomial theorem also gives

    g_r(v) = Σ_{j=1..v} (−r)^(j−1) choose(v,j).

In particular g_1(v) counts one copy per nonempty Cell.
For a = 1−r/N, b = 1+(r²−2r)/N and c = 1−2r/N, independent
assignment across the k accounts gives

    E[(1−r)^V_i] = a^k
    E[(1−r)^(2V_i)] = b^k
    E[(1−r)^(V_i+V_j)] = c^k   for i≠j.

Each factor is the expectation of a single account's contribution.
The last equation accounts for mutually exclusive choices of
two different Cells by one account. Consequently

    E[T_r] = N(1−a^k)/r
    Var(T_r) = N (b^k + (N−1)c^k − N a^(2k)) / r².

The full r=N correction has mean one and variance
((N−1)^k+(N−1)(−1)^k)/N. At N=32 its variance for k=2,3,4
is respectively 31, 930 and 28,861. Variance grows very quickly.
For r=N/2 the expectation is 2(1−2^(−k)), which is biased for
every k>1. For the cap at two, g_N(min(v,2)) equals one on a
singleton, 2−N when v≥2, and zero when empty. Its expectation
follows by multiplying these values by the singleton and higher
occupancy probabilities and summing over Cells.

For the first m binomial terms at r=N, the expected contribution
of order j is (−1)^(j−1) choose(k,j). A set of j given observers
lands together in some Cell with probability N^(1−j). Thus
the second-order mean is 1−choose(k−1,2) and the third-order
mean is 1+choose(k−1,3). They bound one in expectation before
clipping. They provide no deterministic bound on realized counts.
All per-key means add across a category by linearity. A shared
observer can correlate the estimation errors of different
keys. Their variances cannot in general be added.

## Limits

If two observers are always colocated, the full correction
gives 2−N with certainty for that key. A deterministic assignment
of archived users need not realize the moments. Clipping a
category at zero or at the known pilot budget changes its
expectation. Even an unbiased category total has no unbiased
forecast or Brier guarantee under nonlinear normalization.
A forecast without keys avoids explicit key lists but can still
disclose information through rare categories or single-party
updates. The benchmark uses only public simulated states.

## Representation

Nine fields in public period-major order use one common signed
two's-complement width per upward frame. A seven-byte header
carries a version, Cell count, mode, two-byte width and two
reserved zero bytes. Width is the smallest sufficient whole
byte count with a minimum of three. At three bytes each
response carries 34 payload bytes. Request, echo and confirmation
add twelve. Larger signed aggregates cost nine more bytes per
additional byte of field width. A fixed tree uses N−1 upward
and N−1 downward transfers. The downward table uses the original
46 bytes after clipping. Thus a panel costs exactly

    92(N−1) + 9 Σ_up (width−3).

Every receiver checks the public mode and length. The archive
budget bounds every v by 333 and N≤32. Even the full exponent
fits below 256 bytes per field since 31^333 < 2^1665 and
there are at most 3,320 terms. The implementation rejects
unrepresentable widths. No negotiation, retry or transport
header is included in the simulated application byte count.