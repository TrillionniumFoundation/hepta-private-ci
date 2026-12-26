# Pair complements to compute exact permutation values

Let T be the eight providers and x(S) any score, with no structural
assumption. Write P_i for the sum over all 8! permutations of i's
marginal contribution. The ordinary coefficient for a predecessor
set of size k excluding i is w_k = k! (7-k)!. The coefficient of x(S)
in P_i is w_(k-1) when i belongs to S, and -w_k otherwise.

Use participant 7 as an anchor. In P_i - P_7 the terms where both
participants are in S or neither is in S vanish. If S contains i
but not 7, its coefficient is

    A_k = w_(k-1) + w_k = 8 (k-1)! (7-k)!.

The complement contains 7 but not i, with coefficient -A_(8-k).
The identity A_k = A_(8-k) pairs these two evaluations. For masks
1 through 127 (no bit 7) compute a single product per mask

    y(S) = A_k [x(S) - x(T minus S)].

For each i from 0 to 6 accumulate y(S) where bit i is set. The
result R_i equals P_i-P_7. The sum over all P_i telescopes to
40320 [x(T)-x(empty)]. Thus

    q_7 = 40320 [x(T)-x(empty)] - sum_i R_i,
    q_i = q_7 + 8 R_i.

These are the exact numerators 8 P_i. Divide by 322560 to obtain
the uniform permutation averages. No floating-point approximation,
linear solver or factorial enumeration is required. The proof
covers arbitrary signed scores and nonzero empty-set utilities.
All 256 function values are still inputs. Changing just one of them
can change the output. Evaluation cost is outside this transform.

## Finite representation

Each input is shifted by 2^31 and represented as a 32-bit unsigned
word. For each mask 0 through 127 one little-endian pair stores
its word then that of its complement. Subtraction cancels the
shift. All further arithmetic is addition, subtraction and
multiplication modulo 2^64. This yields the exact integer result
modulo 2^64. Its absolute value is at most 322560 (2^32-1), below
2^51. Signed two's-complement decoding uniquely recovers it.
Shape errors return 100 without writing the output. All 1024-byte
input strings are valid game encodings.

The direct C path expands the pairs and uses 256 constant edge
weights. The complement C and HIA paths use the same bit-count
arithmetic, symmetry about k=4 and constants 5760, 960, 384, 288.
An additional C control uses a table of 128 coefficients. Each
native call reads one game and returns 64 bytes. Assembly, build,
loading, the host checks, paired packing, buffer allocation,
cross-interface calls and repeated loops have separate costs.
The loop pays one foreign call for 256 repeated native calls on
a warm input. No throughput claim extends to new supplier data,
distributed validation, simulated markets or model training.
