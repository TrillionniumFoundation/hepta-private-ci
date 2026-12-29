# Exact Cell birth: first registered experiment

The original protocol was committed before implementation and the main run.
Source 6f1a3de34ddbdd160ecb5e1d84a964ab1bbc60e9 was frozen before the sole
main attempt. All eight source files matched Git before and after execution.
The original source, protocol, command, process receipt, complete logs and all
1,503 original journal records are retained in RETAINED_EVIDENCE.zip.

The main performed 32 endpoint, 144 uniform-blend, 256 heterogeneous-blend
and nine fixed-point residual vector evaluations: 441 vectors and 1,764 rows.
Nine exact Gaussian solves and 81 ordered fixed-point comparisons are counted
separately. Every operation has a durable preceding request and a returned
record. The 25 matrix bounds and 400 cached comparisons (1,600 coordinates)
are separate bookkeeping; cached comparisons did not invoke extra endpoints.

All exact outputs and fixed-point drift bounds passed. A first uniform 1/1024
gate proposal consumed drift 11/16384. A second uniform 2/1024 proposal had
aggregate drift 11/8192 from the active anchor and was refused, preserving
the first pending proposal. The raw-weight midpoint has gain 4225/1024 > 1;
the functional midpoint has gain 1/4. Functional interpolation and raw-weight
interpolation therefore require different admission arguments.

Explicit Gaussian-elimination values reached numerator/denominator sizes of
21/33 bits. Internal Python integer temporaries were not measured. The
recorded whole-child wall time was 323,811,458 ns, including startup, source
checks, journal fsync and final output. Inner phase costs overlap this total.
This one scalar run establishes no performance advantage or energy result.

Eleven reference tests preceded the source freeze. Independent review then
found comparison work counted after execution and interrupted phases without
cost retention. Both were repaired before the main. The two focused journal
tests include a real operation exception: one attempted call, zero returns,
unknown unfinished internal work and a measured incomplete phase. Original
review, earlier source, repair patch, actual test logs and review readback are
included, with their original identities. The reference implementation and
its original eleven test bytes did not change in that repair.

VERIFY.py is a separate evidence reader. It imports no experiment code, calls
no Cell owner or native backend, and does not rerun the main or Gaussian solve.
It independently checks the 441 retained vectors by exact matrix arithmetic,
81 retained pair bounds, source/data hashes, event order, seven phase records,
counts, cached comparisons and both development failure/success journals.
Its verification arithmetic is separate from the registered main denominator.

This completes the finite reference's algebraic and numeric gate. Real owner
publication, reader quiescence, dynamic scheduling under increasing N,
nonlinear mixed-read endpoints and independently measured useful specialization
remain additional requirements. Constant non-anchor rows still need coverage;
retirement requires actual stored anchors and cleared dependencies before
reader quiescence permits removal. No live birth, user training, production
authority, semantic utility or foundation-model quality is claimed here.
