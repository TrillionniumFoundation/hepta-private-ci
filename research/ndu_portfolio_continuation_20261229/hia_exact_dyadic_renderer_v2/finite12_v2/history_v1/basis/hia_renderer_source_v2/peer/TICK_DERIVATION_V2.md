# HIA exact-dyadic renderer V2: independent tick derivation

Status: SOURCE_ONLY_MATH. This is a source upper bound, not measured execution.
Candidate: 13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc.
VM: TrillionniumFoundation/Hepta commit1865c09114f039395a7e6f9060cb10e9e8dfb91a,
hepta/hia_program_runtime.py blobf58448f13e822c8b81d5eeec7cba272f07def66d.
No assembler, verifier, AST, interpreter, reference, compiler or candidate was executed.

## Counting rule

_Machine.invoke charges one entry tick, one tick before every op and one before every terminator.
Block entry itself has no additional tick. A call op pays its own one tick plus the complete callee cost below.
The tick counter increments before checking its limit. A stopped invocation is not a normal return.
Counts below are derived from the final literal blocks and the independently proved data invariants.
They do not identify the installed worker with this VM and do not measure host/native instruction costs.

## Leaf and fixed ten-limb costs

| Function | Own entry + ops + terminator / path | Complete bound |
| --- | --- | ---: |
| dr_load32_ro | 1+3+1 | 5 |
| dr_load32_rw | 1+3+1 | 5 |
| dr_store32 | 1+7+1 | 9 |
| dr_limb | 1+4+1 | 6 |
| dr_put_limb | 1+5+1 | 7 |
| dr_zero10 | 1+30+1 | 32 |
| dr_copy10 | 1+48+1 | 50 |
| dr_add10 | 1+110+1 | 112 |
| dr_sub10 | 1+131+1 | 133 |
| dr_compare10 | 1+entry jump1+9*7+limb0(4)+different(5) | 74 |

For compare10, all ten equal limbs cost71; an earlier unequal limb costs less than74.
The fixed unrolls preserve ten stores/copies, descending comparison, and all carries/borrows.
They do not introduce a new allocation or a new data-dependent loop.

## Shift and sparse products

Let q=floor(a/32),0<=q<=3. shift5 has exactly five descending items.
Its costs are entry8, six loop tests at4, five items at16+2*6+2*7=42,
q+1 clear-loop tests at2, q clear-items at5+7=12, and done2.
Therefore T_shift=8+6*4+5*42+2*(q+1)+12*q+2=246+14*q<=288.
Each product has own63, zero10(32), five put_limb calls(35) and shift5(288):
T_product_left,T_product_right<=418.

## Sign, highest bit and rounding

For a normal combine return, same-sign costs126.
The opposite-sign path is6+6+74+7+133+1=227.
Counting the otherwise impossible final bad return instead of sign adds one, giving228.
On admitted arithmetic inputs, the proved320-bit range gives zero final carry/borrow.

highbit nonzero worst path: entry3+10*(loop3+item6+limb6)+found46=199.
The all-zero sentinel path is158 and is smaller.
Let h=floor((d-1)/32). Since127<=d<=253, h<=7.
sticky costs entry3+(h+1)*2+h*(item6+limb6)+done1=6+14*h<=104.

round is bounded by:
entry6 + highbit199 + nonzero57 + 3*limb6 + sticky104
+ normal17 + emit3 + signed4 =408.
This deliberately combines individually worst branches even when they cannot all occur for one word.
The subnormal/zero paths are shorter. A masked quotient loses no significant bit because it is at most24 bits.

## Exact error and maximum update

The full bound is:
entry6
+ decode(42+zero32+2*put7+compare74+sub133)
+ bounds(14+3*limb6)
+ low_check5
+ boundary-low path(8*3+7*(6+limb6)+low_done3)
+ update(6+compare74)
+ copy(4+copy50)
+ ok2
=585.

The seven-low-limb path is charged even though only E=2^251 enters it.
A bound refusal or no-copy path is shorter; no partial maximum is declared a completed output.

## Full dr_render

Pre-domain entry/header/shape/weight =6+26+13+37=82.
Each of the2n input words costs domain_loop4+domain_item23+load5=32.
The final domain-loop test adds4; initialization costs78.

Each successfully rendered word costs:

| Block | Complete cost |
| --- | ---: |
| render_loop test | 2 |
| render_item:15+2*load5+2*product418+combine227 | 1088 |
| round block:5+round408+error585 | 998 |
| emit:8+store9+load5 | 22 |
| advance | 6 |
| Sum | 2116 |

The final render-loop test is2 and finish is5.
Thus T_render<=82+64n+4+78+2116n+2+5=171+2180n.
Image n=784 gives1,709,291; speech n=4096 gives8,929,451.
Both are below one10,000,000-tick invocation; speech margin is1,070,549.

A more conservative allowance that also budgets combine's bad return on every word gives
171+2181n: image1,710,075; speech8,933,547. This remains below10M.
For the admitted valid domain, that bad return is excluded by the arithmetic proof.
All shape/header/k/padding rejections are before initialize and shorter.
The latest possible domain rejection costs at most84+64n, hence262228 at n=4096.

## Scope of the bound

The19 functions form an acyclic call graph. Maximum live depth is4 including dr_render,
for example render -> product -> shift5 -> limb. Buffer lengths are bounded before domain loops.
The Core allocates no owners; the two caller-owned external buffers are not Core-heap allocations.
A bulk buffer.fill counts one VM op; its host work is not one physical instruction or free work.
Compilation, input packing, external buffer copying/hashing, post-return checking and delivery are outside this Core tick expression.

The sum of image and speech normal bounds is10,638,742, not below10M.
The per-invocation bound therefore must not be advertised as a single10M allowance for both modalities.
A common-k two-call renderer still needs one explicit shared caller-work/deadline account and both actual receipts.
Installed per-case versus aggregate workload policy must be bound before dispatch; no budget is silently reset.
The unchanged Python renderer's logical reservations are a separate unit, not equal to VM ticks.

This derivation establishes no actual success, CPU speedup, compiler refinement or native quota enforcement.
All source, ABI, current-call identity, complete bytes and postdeadline conditions remain necessary.
