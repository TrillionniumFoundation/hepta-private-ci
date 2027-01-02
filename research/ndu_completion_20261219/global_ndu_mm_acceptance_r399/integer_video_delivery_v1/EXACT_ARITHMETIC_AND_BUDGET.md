# Static arithmetic, quality and resource bounds

No bulk pixels or roots were evaluated. Runtime caps are refusal boundaries,
not guarantees of completion on a particular processor or filesystem.

## Integer and rational domains

Every admitted binary32 value is N*2^-149, 0<=N<=2^149. Both signed zeros
decode to zero. Negative nonzero, nonfinite and greater-than-one inputs are
rejected. The fixed k=54 mixture numerator is at most 2^203 (204 bits).
The unchanged kernel keeps its original 224-bit/64-checked-operation gate.

The separate aggregator has a 512-bit gate. A delivered error square is at
most 2^298; summing 12,288 terms needs at most 312 bits. Its common denominator
is 12,288*2^298=3*2^310. An ideal error square at k=54 is at most 2^406;
the corresponding window sum and denominator need at most 420 bits. Pooling
34 windows adds at most six bits. All fit 512 bits.

Each completed pixel has 14 checked aggregation operations; 34 window endings
add 68, yielding 5,849,156 calls below the 8,388,608 cap. Kernel returned-call
operations are at most 417,792*64=26,738,688. A failed current invocation keeps
its own prefix, not a fictitious successful total. Decoding, comparisons,
counters, Fraction gcd, JSON and I/O are not counted as checked arithmetic.

One new NDU calculation uses a separate 4,096-bit returned-value gate and at
most 2,048 checked rational operations. A successful path calls isqrt once.
The scaled rational radicand has 128 extra fractional bits; the stored witness
is k^2*d <= n < (k+1)^2*d. Only exact equality collapses the interval. The
objective interval width is at most 2^-66. The same 4,096-bit gate checks root
operands, square witnesses and the two saved-R additions. Fixed-denominator
moments/root values are below 800 bits. Gates operate after Python arithmetic;
they do not claim zero temporary allocation or measure all CPU operations.

## Uniform rounding and regret transfer

The exact convex pixel lies in [0,1], whose largest binary32 spacing is 2^-24.
One round-to-nearest ties-to-even therefore has error r<=2^-25, including
zero, subnormal/normal boundaries and carry into one. For x,z,t in [0,1],
|(x-t)^2-(z-t)^2|=|x-z||x+z-2t|<=2|x-z|. Every delivered/ideal window MSE
differs by at most 2^-24.

The terminal Y=-1/4-MSE has common support [-5/4,-1/4]. For beta=1/4,delta=1,
the NDU interpolation derivative weights are nonnegative and average to one;
the functional is therefore 1-Lipschitz in a coupled sup-norm error. Thus the
quality error is uniformly E=2^-24 for every legal dyadic weight.

The pinned prior result supplies Jideal* - Jideal(w_selected)<=R. Hence
Jideal* - Jinteger(w_selected)<=R+E, and
sup_dyadic Jinteger(w)-Jinteger(w_selected)<=R+2E=R+2^-23.
This family uses the same saved C/F/T, uniform 34 atoms, quality objective and
one-round integer delivery rule. It does not include physical cost, unseen
inputs, other model classes or recursive H36. The code checks objective,
archive and window identity before reusing R and never re-solves the old task.

## Full output and failure prefixes

The raw output is 1,671,168 bytes on success, with at most 16,384 pending bytes.
The work object is kept once. A conservative encoded bound for the fixed source
and input shape, including retained error prefixes, is:

| Structure | Bytes |
| --- | ---: |
| At most 37 expanded current/window-end pixel objects, at most 60 KiB each | 2,273,280 |
| Input before/after rows, after-error copies, 19 ZIP rows and identity | 655,360 |
| Output errors, observed prefix and complete current/pending chunks | 262,144 |
| Additional 34 window accumulator/MSE records | 69,632 |
| NDU atoms, moments, root, saved-R bounds and arithmetic prefix | 163,840 |
| Work primary/secondary errors | 65,536 |
| Fixed fields and punctuation | 32,768 |
| Total | 3,522,560 |

The 60 KiB pixel allowance covers 65 operation-prefix rows of 640 bytes, the
duplicated current operation, decoded/mixture/rounding/error fields and the
new independent-decoder/accumulator fields. Integer widths are 224 and 512.
No whole input or output is embedded in those objects. There are at most 34
window-end copies plus one duplicate current-window, one current-word and one
last-completed-word copy on failure. Absolute paths are ASCII, length<=256.
Error records carry at most 4,096 UTF-8 prefix bytes plus complete length/SHA;
the table allows JSON escaping and repeated bounded error rows. An unreadable
physical prefix or abrupt death cannot be certified complete by this bound.

Use a single RESULT capped at 4 MiB, work stored once. The table leaves 671,744
bytes; a physical-owner envelope capped at 512 KiB keeps the total below 4 MiB.
Repeated full source/input documents belong in separate pinned artifacts or
the source table, not extra copies inside that envelope. A separate small final
receipt and full stdout/stderr remain required.

Four raw input arrays are 6,684,672 bytes. The ten full inputs are 7,962,416;
the original ZIP is limited to 19 members and 2 MiB expanded bytes. Arrays,
the original RESULT parse, current state and 34 endpoints fit conservatively
under the proposed 512 MiB AS cap; no Torch/NumPy/pickle execution is used.

Proposed worker limits: CPU soft/hard 300/330 seconds, AS 512 MiB, FSIZE 4 MiB,
one allowed CPU, work wall 360 and total wall 375 seconds. The driver checks
the clock every 4,096 pixels. The owner must enforce alarms and parent
kill/reap separately. Normal CPU600 source/input/artifact count and total caps
are unchanged. The full output budget does not promise a successful run after
arbitrary disk or process failure; such failures remain explicit failures.
