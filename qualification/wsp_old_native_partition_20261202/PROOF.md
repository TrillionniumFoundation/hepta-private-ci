# Exact relation between old and native representation partitions

This audit reads the already frozen 59,256 paired state traces on the original 128 worlds. It executes no neural network, readout, optimizer, policy evaluation or Bellman recursion.

Let O(s) be the old captured 49 F64 words including the bias one, concatenated with the six-action legal mask. Let N(s) be the corresponding native08 captured words and the same mask. Signed zero is retained; equality is exact bytes. Define s ~O t iff O(s)=O(t), and s ~N t iff N(s)=N(t).

The qualification already found that actual old/native words often differ while actions agree. Neither fact decides whether their equivalence relations are equal. This new audit compares the relations explicitly after a complete per-world semantic-state bijection.

## Complete finite witnesses

Order states by frozen world ordinal and old state index. Build both partitions over all 59,256 states. Store every exact feature/mask key, every old/native state index and group ID, and every pair of related group IDs with its state count. No grouping uses a tolerance or a digest as an equality surrogate.

An old group is split by native if it intersects more than one native group. A native group merges old groups if it intersects more than one old group. Complete member lists for every split or merge are saved; no first-N witness truncation is permitted.

Absence of old splits means

    O(s)=O(t) implies N(s)=N(t).

Absence of native merges means

    N(s)=N(t) implies O(s)=O(t).

Both absences together prove equality of the equivalence relations on this finite paired cohort. This does not assert equality of the feature words themselves.

## What the relation can transfer

Assume a fixed deterministic stateless native decoder that receives only N(s), with the same compiled implementation and floating environment. Its action is constant on each native group.

If there are no old splits, it is also constant on each old group. Therefore every such native policy lies in the class of policies common on old groups. An old-group optimistic upper bound remains a relaxation of this native policy class **if its statewise allowed-action sets and transition/reward law are otherwise the same**. This statement does not silently replace the raw old law with the normalized native law.

If there are no native merges, each native group lies within one old group. Any finite action lookup defined on old groups can be lifted to the native partition by mapping each native key to that old group's action. Thus an old finite lookup witness can transfer as a finite lookup on the same labels. This does not construct a linear neural head or demonstrate generalization.

These inclusion statements are about arbitrary functions on a finite partition. They do not preserve geometric positions of different groups. In particular, identical partitions do **not** preserve a real affine separator, convex hulls, exact Farkas coefficients, margin bounds, norm constraints, a shared-Q optimizer, or parameter-edit feasibility. A certificate sum lambda y H_old=0 cannot be transferred to H_native solely because the partitions match.

The audit does not compare action values or calculate a new physical law. It does not reinterpret either current-native quality or the previous strict word-parity failure. New worlds, fresh512, final1024, parameter changes and production activation remain outside scope.

## Input and cost contract

Authenticate the old archive and the native execution manifest before reading any trace. Each native audit file is checked against that manifest and its original checkpoint, candidate, public, container and implementation identities. Join state objects with the exact same typed/F64-bit mapper already used by the qualification; also verify each native serialized state-key hash. Missing, extra or duplicate states, mask differences, nonfinite H, or a changed bias word are admission failures.

CPU and wall costs include imports, input hashing, decompression, exact byte grouping and evidence serialization through the audit. The result separately states zero neural backend calls, zero readout evaluations, zero solver calls and zero value DPs. No equal-compute or runtime-throughput claim follows from this audit.
