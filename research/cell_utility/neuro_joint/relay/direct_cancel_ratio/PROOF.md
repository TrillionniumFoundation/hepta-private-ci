# Avoid the fourth-degree product without changing the contract

Retain direct_cancel_exact's reduced unsigned counts u,n,c over b,
price counts a,z and service factor h over L. Compute J,K,Y,V,M,W
as there, on the same nonnegative support. For r>=2 reject K<=0 or
W=0. Then 2M-W>0. The exact strict final inequality is equivalent to

    W / V > [2(k-1)(r-1) z b²] / (2M-W).

Indeed k W(2M-W) > (k-1) z (Y b²) V and Y=2k(r-1).
For r=1 use the exact minimum integer loss from the earlier test.
No extra response, learned surrogate or floating approximation
appears in either case.

## Integer contract

The 40-byte little-endian frame is <10I in this order

    r, k, b, u, n, c, L, a, z, h

The host is responsible for using the existing normalized service
contract. Both kernels check r in [1,8], k=2 or 3, b,L positive,
u+n+c=b, n=0 if k=2, h<=L, 0<=a<=z<=2L. The specified price
families satisfy these inequalities. Unsupported frames receive 100
and no output, wrong input length or insufficient room gets 102.
An otherwise valid input without enough arithmetic range gets 103.
It must be retried with full width or refused. A correct decline is
1. Success is 0 and writes only W,V as two little-endian 64-bit
integers. The singleton answer uses the sentinel shift 0/1.
Output on any nonzero status is untouched. This is a local numerical
ABI and does not carry traveler identifiers or modeled wire charges.

Before forming large products set Y=2k max(1,r-1). The expression
2YL fits in 39 bits since L<2^32 and Y<=42. b² fits in 64 bits.
Require

    b² <= floor((2^64-1)/(2YL)).

Hence V=Y L b² has 2V<=2^64-1. For r>=2 use J<=2b² to bound both
the positive and negative parts of K by 2r L b²<=V, and thus
(k-1)K<=2V when positive. Also M<=V and
2(k-1)(r-1)z b²<=2V. The singleton's largest intermediate is at
most 2L b² or 2b². The range check precedes all these products.
The count sum and individual width checks themselves use u64.

## Simultaneous quotient test

Given a/b and c/d with b,d positive, compare integer quotients.
If different, the larger quotient decides. Otherwise write the
remainders as x,y. When either is zero compare x with y, refusing
equality. If both are positive, a/b > c/d iff d/y > b/x, by taking
reciprocals and switching sides. Repeat without forming products of
opposite denominators. All operands are old operands or remainders.
For a denominator B two reduction steps bring it below B/2. If its
first remainder is smaller than B/2 this is immediate. Otherwise
the next is B modulo that remainder and is smaller than B/2, or zero.
The exchange of sides does not change either independent remainder
sequence. With 64-bit denominators at most 129 quotient pairs suffice,
including a terminating comparison. A bound on operations alone is
not an empirical speed claim.

All randomized fixture decisions here concern a hidden uniform
additional read, conditional on a known first reply. The frozen
assignment, fee and service assumptions from direct_cancel_delivery
remain necessary. No token rewards or changes to network permissions.
