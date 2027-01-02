# Integer mass Bellman HIA source — unqualified draft

This isolated ABI implements the exact unquantized finite Bellman recurrence.
It does not claim equality to rounded F32 alpha tables. No native execution has
been performed. The retained CPU qualification remains a separate runtime.

The ABI is restricted to K=1, two terminal actions, two hidden states, h<=3,
initial component bit_length<=4096, Qw.bit_length<=1024, Qg.bit_length<=128,
exact Q16 transition/emission, U in [-1,1], action/observation costs in [0,1],
and gamma in [0,1]. Zero mass is a formal boundary, returned as value 0/rank 0.

The typed packer consumes the unchanged admitted CPU Compiled object. The raw
kernel separately enforces its finite numerical domain before its first write.
All large scores use signed magnitude, 176 u32 limbs; masses use 132 limbs.
A full 352-word schoolbook product catches an unexpected high result.
No Fraction, normalization division, floating point, or Q30 projection is used
inside the query.

Status 10: header/extent/phase/horizon error; unchanged output.
Status 11: objective/discount/probability domain error; unchanged output.
Status 15: unexpected arithmetic overflow after staging; output is not committed,
and staging may have changed. The finite-domain proof makes this unreachable
for correct arithmetic on admitted inputs, but it is not relabeled atomic.
Status 0 requires OUT_COMMIT=1, written last after all arithmetic checks.

The complete 15-frame tree is returned, including unchosen observation branches
that were actually evaluated. Unvisited frames stay zero. The output allocation
also contains declared working storage, so callers must retain the exact result
as invocation evidence, not treat an arbitrary matching JSON summary as a receipt.

Compilation, syntax acceptance by the actual HIA compiler, native installation,
native calls, cold-process behavior and a full input-rejection qualification are
pending. Generating source and checking its control-flow shape is not native
qualification. The next execution protocol must freeze exact source/image,
all 480 retained inputs/answers and bounded rejection cases before any calls.
