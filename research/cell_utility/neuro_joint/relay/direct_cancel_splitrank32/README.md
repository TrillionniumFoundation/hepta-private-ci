# Fit the signed count frames with a 32-bit rank

The pilot in direct_cancel_ball24 can use small-integer
arithmetic throughout encoding and decoding. The new encoding
has the same fixed byte counts as the earlier large-integer
rank. Its bit layout changes. Participants must agree on
the version before the transfer.

| Cells | Upper payload | Lower payload | Total bytes | Saving against earlier signed fields |
|---|---:|---:|---:|---:|
| 8 | 16 | 14 | 476 | 168 |
| 32 | 24 | 14 | 2,356 | 496–541 |

Totals cover one upward and one downward application message
on every tree edge. Each message adds seven header bytes and
twelve for request, echo and confirmation. The 8-Cell total
is 7 × (16 + 14 + 38). At 32 Cells it is 31 × (24 + 14 + 38).
A preinstalled rule and agreed envelope are assumed. Negotiation
and network layers are excluded. No extra labels are learned.
The reconstruction and charge apply equally to every control
covered by the same envelope.

## Represented sets

Use the signed nine-coordinate subtree bounds established in
direct_cancel_repeat_cov24 and direct_cancel_ball24 for the
archived observer multiplicities. At eight Cells the L1 bound
is 34,288. At 32 Cells the ordinary bound is 3,334,308. The
exceptional case has a single coordinate translated by
−27,734,490, with residual L1 at most 2,439,646. A value below
−2^23 identifies that coordinate uniquely. The 32-Cell frame
begins with a four-bit tag, zero for ordinary or one through
nine for the translated position. Remove this translation before
encoding the magnitude and restore it after decoding.

These are enclosing alphabets. Even if some possible placements
never occur, the guarantee holds for every assignment satisfying
the archived bounds. An arbitrary new population needs its
own certificate or a wider contract.

## Quotients and remainders

For magnitude a_i use b low bits, one sign bit and the
nonnegative quotient h_i = floor(a_i / 2^b). Reject negative
zero and any vector exceeding its L1 bound. The sum of the
nine quotients is at most B, the ordinary bound shifted right
by b. This also holds for exceptional residuals.

Map the quotients to a nine-subset with elements

    s_i = i + sum over j from 0 to i of h_j,   i = 0..8.

They strictly increase from at least zero to at most B+8.
Recover h_0 = s_0 and h_i = s_i − s_(i−1) − 1. Ranking by
largest element gives the sum of choose(s_i,i+1). To prove
this, the number of (i+1)-subsets with largest element strictly
below s_i is choose(s_i,i+1). After accounting for those,
rank the preceding i elements by the same argument. The inverse
therefore chooses the largest allowed element whose binomial
coefficient still fits the remaining rank at each step.

| Cells | b | B | Possible quotient vectors | Rank bits | Total bits |
|---|---:|---:|---:|---:|---:|
| 8 | 10 | 33 | choose(42,9) = 445,891,810 | 29 | 9 × 11 + 29 = 128 |
| 32 | 17 | 25 | choose(34,9) = 52,451,256 | 26 | 4 + 9 × 18 + 26 = 192 |

The Pascal table has 43 × 10 signed 32-bit entries, 1,720
bytes. Every entry is bounded by choose(42,9). Partial ranks
are nonnegative and bounded by the final rank. Even the
largest permitted input magnitude is only 30,174,136. The
ECMAScript implementation uses ordinary Numbers and 32-bit
bitwise operators, without BigInt in the codec. It writes
least-significant bits first, the optional tag, nine
sign-and-low words with the sign in bit zero, then the rank.
A downward frame contains nine 12-bit fields from 0 through
3,320 and four reserved zero bits. A receiver rejects invalid
lengths, tags, ranks, radii, signed zeros and reserved bits.

## Verification

The V8 check exhausts 11,430 small quotient vectors for
dimensions one to six and budgets zero to eight, verifies
the maximum rank, then tests 1,042 and 10,420 boundary and
seeded signed frames at the two sizes. It checks canonical
re-encoding and clipped returns on the seeded cases and tests
malformed encodings separately. These checks establish a
synthetic round trip. No native throughput, inter-device
delivery or real-world accuracy gain is inferred.

From research/cell_utility the same V8 test can run in Node.

```sh
r=neuro_joint/relay/direct_cancel_splitrank32
node "$r/test.cjs" | cmp - "$r/results.json"
```
