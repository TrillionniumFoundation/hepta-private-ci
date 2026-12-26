# Mutation assumptions and v2 temporary arrays

Both candidates retain the original synchronous numerical-reference contract.
Calls on one instance must be serialized by its caller, and input arrays must
not change concurrently during a call. Validation followed by a local-delta
commit is not a lock, transaction, durable write or concurrent linearization
point. Invalid-call purity is checked under that serial contract. No production
owner, locking service or withdrawal authority is added. An inherited historical
witness remains an immutable past computation, not proof of current permission.

## V2 pair-array bound

For an operation let M be the largest saved support size and L=262144. If M=0,
the local delta is zero. Otherwise 1<=M<=128 and a chunk contains at most
floor(L/M^2) rows, which is at least 16. If that chunk has n rows and local
maximum support m<=M, its pair grid has E=n*m^2<=L entries. A wholly empty
chunk is skipped. The mask admits exactly positions below both original
support lengths, so padding cannot create a feature-zero contribution.

Let A be the chunk's total actual support size and P=n*m. Then A<=P<=E.
The selected pair count is sum(s_i^2)<=E. The following are individual array
payload bounds for a platform whose np.intp occupies w bytes:

| Array | Payload bound |
| --- | ---: |
| Integer pair grid | wE |
| Boolean pair mask | E |
| Selected integer pairs | wE |
| Padded supports | wP |
| Valid support positions | P |
| Each concatenated-support / row-index / offset vector | wA |
| Labels and support lengths, each | wn |

At w=8, the first three bounds are 2,097,152, 262,144 and 2,097,152 bytes.
They can coexist. RHS expressions, intermediate arithmetic, counts, local
Gram/RHS deltas, Python containers, retained rows and the input matrix require
additional storage. The local int64 Gram/RHS deltas together occupy at most
8*(128^2+128*64)=196608 bytes. This is not an RSS measurement or a total memory
cap. In particular, the 2 MiB pair-grid bound is not a 2 MiB algorithm claim.

All flat Gram and RHS indices are respectively below 128^2 and 128*64;
per-operation concatenated support positions are below 65536*128=2^23.
These index expressions fit even signed 32-bit intp before multiplication.
Histogram counts are at most 65536 per operation. The unchanged live-row and
ridge bounds keep updated int64 statistics at most 2,000,000. Removal uses
only stored rows whose complete identity batch was found live and unique.

The v1 and v2 histories are separate experiments. V1 target-width timing
regressions show that fewer algebraic products did not yield a faster complete
implementation. Allocation, per-row dispatch and scatter costs have not been
individually isolated; attribution to any one of them remains a hypothesis.
