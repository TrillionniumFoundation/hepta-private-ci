# Native update v1: pre-measure width, ownership and allocation review

This review is recorded before executing any parameter update. It changes
no learning rate, loss criterion or numerical tolerance.

The existing credit guards imply |mean gradient|<=16*4096=65536. For
0<=alpha<=1, native Q40 multiply has result magnitude <=65536Q. Since
initial parameters have magnitude <=8Q, every AXPY result has magnitude
<=65544Q before candidate admission. The split multiply's coefficient
product bound is 65536<2^23; all whole/fraction terms fit signed i64.
The original full parameter [-8Q,8Q] check executes before matrix L1 sums,
so refused candidate values never reach unbounded row accumulation.

The input projection has row L1 <=6. Each state boundary has absolute
value <=3.75, gate is in [0,1], output matrix row L1 is below .01, and
the quantized residual factor is below .708. Thus after both layers
hidden magnitudes are below 6+2*.708*.01*3.75=6.0531, and with head row
L1<=7 and targets<=1 the head error is below 43.3717<64. This covers the
loss arithmetic before its head-error guard, including updated candidates
that pass parameter admission. All preceding RMS inputs remain below 8.

The unaveraged loss is <=16*28*64^2*Q/2=917504Q<2^60. Each averaged
loss is <=57344Q, so the before/after difference fits i64. The acceptance
margin is 32 integer Q40 units, not 32 real loss units.

The candidate has its own owned buffer. Complete original input is copied
before AXPY. Its mutable loan ends before a read loan is created; only then
do original parameter admission and full candidate forward execute.
The candidate read loan ends before its owner is dropped. The post-forward
work buffer is borrowed and dropped inside its scoring function. Caller
output is written only when the final Core status is zero.

At the maximum 16 events:

| Buffer | Logical bytes |
|---|---:|
| Input, including learning rate | 440744 |
| Output, including old credit, full new parameters and fresh checkpoint | 974136 |
| Main owned work | 974136 |
| Candidate owned input scratch, allocated at maximum size | 440736 |
| Post-forward owned work | 349760 |
| Peak owned logical bytes | 1764632 |
| Owned plus caller input/output | 3179512 |

These are explicit logical byte allocations, excluding allocator page
rounding, native stack, mapped code and Python/NumPy runtime memory.

The actual pinned HIA borrowed-byte ABI caps each foreign range at 1 MiB.
Both caller ranges fit that unchanged limit. First build_0001 incorrectly
declared a 2 MiB export and was rejected by E_HIA_BYTE_ABI. Its original
assembly, build cost, failure and Python source snapshot are preserved.
Build_0002 uses the documented 1 MiB per-range declaration and passes the
unchanged verifier. No compiler, ABI guard, ownership rule or numerical
admission rule was weakened.
