# Shared residual-norm evidence for an action-split circuit

On the existing 256-query native snapshot, the original exact-difference
certificate, the shared two-norm bound and the tighter triangle bound all
accept **256 of 256** queries. All integer logits, first argmax indices and
original exact-certificate actions agree. The triangle bound provides no
additional coverage on this fixed panel. No query was removed, no coefficient
was rescaled, and the model was not refitted.

This is an exact count on an exposed snapshot, including 254 in-sample rows
and two binary corners. It is not new generalization evidence, network timing,
or a proof that untrusted cells may safely report their own evidence.

## Derivation

For one shared ridge system, let `R=GQ-DT`, `u_j=||R_j||^2`,
`h=||x||^2`, and let m be the positive integer candidate-score gap between
the first proposed winner a and another action b. The original certificate
accepts a pair if

\[
 m^2\lambda^2>h\,\|R_a-R_b\|^2.
\]

The parallelogram inequality provides the shared bound

\[
 \|R_a-R_b\|^2\le 2(u_a+u_b).
\]

This bound needs only two scalar column norms. The triangle inequality is
tighter:

\[
 \|R_a-R_b\|^2
 \le (\sqrt{u_a}+\sqrt{u_b})^2
 \le 2(u_a+u_b).
\]

There is no need to approximate either square root. Define
`k=m^2 lambda^2-h(u_a+u_b)`. The triangle condition is equivalent to the two
strict integer conditions

\[
 k>0,\qquad k^2>4h^2u_au_b.
\]

The first condition must be checked before squaring; otherwise a negative k
could be incorrectly accepted. Equality is refused in all strict-dominance
branches. Therefore the acceptance sets satisfy

\[
 A_{\text{two norm}}\subseteq A_{\text{triangle}}\subseteq A_{\text{exact}}.
\]

For a zero score gap, norm-only evidence proves an exact tie only when
`h(u_a+u_b)=0`; the winner must also precede the competitor in global action
order. Equal, nonzero residual columns can establish a tie under the original
exact rule while both norm-only rules refuse. An exact fallback is necessary
to preserve that additional coverage. Zero RHS gives the exact all-zero
ridge solution, so action zero follows independently of the proposed
candidate; this override must be derived from verified T.

Using the norm-only rule first and the original exact rule for every unresolved
row preserves the original acceptance/refusal set. Using only the compressed
rule may reduce coverage. There is no evidence here that a compressed rule
always accepts as many queries on other snapshots.

## Fixed result and arithmetic boundaries

| Rule | Accepted | Refused | Added over two-norm |
| --- | ---: | ---: | ---: |
| Original exact residual difference | 256 | 0 | 0 |
| Shared `2(u_a+u_b)` | 256 | 0 | 0 |
| Triangle, without square roots | 256 | 0 | 0 |

All 6,656 competitor comparisons were retained. The exact-fallback hybrid
needed zero fallbacks on this snapshot. There were no positive-gap equality
cases in the fixed panel, and it exercised neither zero RHS nor a zero query
norm: the augmented bias is always one. Nine separately named scalar-gate
probes cover strict equality, a triangle improvement, missing residual-direction
information, first-index ties, a zero query and a negative gap. A tenth probe
checks the existing R16 override on a real empty state whose proposed action
is one and exact action is zero. The fixed norm loop's zero-RHS override is
specified and statically evident, but is not dynamically exercised by this
nonempty snapshot; this is not a claim of full branch coverage.

Actual largest intermediate bit lengths were 58 for `m^2 lambda^2`, 38 for
the two-norm RHS, 115 for the triangle squared LHS and 72 for its squared RHS.
Every calculation used Python integers. The admitted general profile gives
`u_j<2^117`, which makes the 128-bit norm payload safe, but the generic
twice-squared triangle predicate can exceed 128 bits. When k is positive,
its square and the triangle RHS are below `2^220` using the general
score/ridge bounds. Checked wider arithmetic or an explicit fallback would
be needed for that general native implementation.

A narrower implementation is possible under the **additional** fixed
conditions `lambda=16` and native logits in `[-8D,8D]`. Then
`m<=2^28` and `z=m^2 lambda^2<=2^64`. After the sign and first-tie branches,
compute `t=h(u_a+u_b)`, which is below `2^125` in the admitted profile.
If t is zero, positive m suffices without another square. Otherwise require
`z>t` before subtracting. Then `0<k=z-t<=2^64-1`, so `k^2<2^128`, and
`4h^2u_au_b<=t^2<2^128`. Handle a zero ua or ub as RHS zero; with both
positive, every multiplication prefix is bounded by the proved final product.

The operation order is part of that proof. The current Python helper computes
the RHS early because it uses arbitrary-precision integers. It must not be
mechanically translated into u128 code: a checked native implementation must
pass the `z>t` gate before the nontrivial products. This is a possible route
for the narrower native profile, not an implementation delivered here.
Neither the generic old residual bound nor observed small values alone would
justify it. The narrower derivation received a separate static mathematical
review; no additional native execution is claimed.

## What the communication result does and does not establish

The 27 classes are split into the same 16+11 action columns as the native
heads. A full residual matrix uses `62*27*8 = 13,392` bytes with int64 entries.
Its 27 squared column norms use `27*16 = 432` bytes with unsigned 128-bit
little-endian encoding, a **31x ratio of raw residual-evidence payloads**.
It is not a 31x bandwidth or runtime result. State bindings, authentication,
verification evidence, transport, cache invalidation and any exact fallbacks
have real costs that this payload ratio does not measure.

The result file binds norms and per-query decisions to exact G/T/Q hashes,
the training sample set and dataset, feature schema, action order, ridge,
denominator and common snapshot. The 16+11 descriptors also bind each head's
Q and RHS column slices. All norms and scores were recomputed locally from
the complete pinned inputs. A digest of a worker's assertion would not prove
that assertion true. The result explicitly records
`untrusted_cross_cell_verification_closed=false`.

The proof requires a common Gram and feature definition. Each action slice's
RHS is a slice of the same global T; rows labeled outside that head still
contribute to the shared Gram and contribute zeros to its RHS columns. It
does not justify fitting each head on a different local subset and merging
their norms as if they described one ridge objective. It also does not
apply to arbitrary cells with incompatible feature spaces or score scales.

An HIA contract could make these bindings and integer ranges explicit and
reject incompatible head outputs before aggregation. The language itself
would not authenticate data, verify an untrusted numerical claim, or solve
the missing distributed validation and learning objectives.

## Reproduction and files

```bash
python verify_norms.py --output results
```

The default uses the sibling `fast/` package in the repository, or
`r17_fast/` in the temporary workspace. `--fast` and `--handoff` accept explicit
locations, but all frozen hashes remain mandatory. The script validates the
exact state, re-expresses the already fixed Q24 coefficients as exact dyadic
values for the original quantizer, and performs no fit or solve.

`results/results.json` contains all query outcomes, blockers, equality records,
norms, pairwise exact squared differences, bindings and named probes.
`results/norms_u128le.bin` is the 432-byte norm payload. PROTOCOL.md and
verify_norms.py were frozen before the fixed-panel count; their digests are in
FROZEN_IMPLEMENTATION.json and in the results.
