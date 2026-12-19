# Tiny-eta budget profile: observed engineering result

The single approved bounded run passed all 40 predeclared case groups.
The planner, fixtures, verifier and runner identities were unchanged.
This result concerns exact budget arithmetic and fixed analytic examples;
it is not a model-training, output-quality, or cloud-compute result.

## Execution identity

| Item | Observed value |
| --- | --- |
| Start, UTC | 2026-12-17T07:16:08.106319+00:00 |
| End, UTC | 2026-12-17T07:16:08.273565+00:00 |
| Python | 3.12.16 |
| CPU affinity | [0] |
| Limits | CPU 8/9 s; wall 20 s; address space 256 MiB; nice +10 |
| Runner wall time | 0.16690248000668362 s |
| Gate wall time | 0.012847442005295306 s |
| Child user / system CPU | 0.069362 / 0.057905 s |
| Peak resident memory | 14,548,992 bytes |
| Exit / timeout | 0 / false |
| Result | complete=true; passed=true; 40 cases |
| Training updates / random draws | 0 / 0 |
| Actual just fmt in this runner | false |

The repository format gate is separate and root-owned. The local engineering
result does not imply that format gate has passed.

## Numerically meaningful checks

The original positive eta was retained exactly. At eta=1e-200 with bounds
[-1,1], the profile reported a risk-bias bound of 5e-201, allowed the mean
under value tolerance 1e-12, and rejected it under tolerance 1e-210.
Both results have target_eta_is_exactly_zero=false.

The 1e-400 cases remained nonzero. The explicit binary-float-underflow fixture
was decoded to an actual float 0.0 and rejected with TypeError, so it was not
accepted as the exact-zero branch. Exact eta=0 did give zero mathematical
gradient bias without D2/S2, while a missing gradient machine-error bound
left the gradient uncertified.

Value and gradient decisions remained separate. A value budget that had
already been exactly spent on sampling and machine errors rejected even the
additional positive 5e-201 risk term. The corresponding gradient case also
rejected a positive bias after its other errors consumed the budget.
Missing moments or regularity and the t=1 boundary stayed uncertified.

The exact test of the rational gradient envelope gave 5/8, and its total
with declared sampling and machine errors was 7/8. The exact t just below
one produced 499999999999999999/2 without rounding the denominator to zero.

For the fair +/-1 distribution at eta=1/2, the independently evaluated
Decimal risk bias was

    0.240229013916555049263526747019358147679559902620186...

The 80/120-digit evaluations differed by
3.0660674158561747407694039131589787335576e-80.
The result lies between the exact Taylor lower bound 23/96 and Hoeffding
upper bound 1/4.

In the declared two-policy example, the CE regret of the mean-optimal fair
distribution relative to constant -0.1 was

    0.140229013916555049263526747019358147679559902620186...

It satisfied the one-sided regret bound 1/4. The high-frequency payoff
example separately retained a gradient magnitude between 0.24 and 0.25
despite a value-bias bound of 5e-201. These are fixed analytic examples,
not optimized or sampled policies.

## Raw evidence

| Artifact | Git blob | Bytes |
| --- | --- | ---: |
| verification.json | b2e99c2904a2e2310faa6d8f245567eaeafacaae | 96038 |
| execution_receipt.json | 0002aa9313a1327fdb2103d37f807187565d1705 | 3797 |
| stdout.log | cda5a60e89080d05dd7f271d2f1fdf563fff3ccc | 91 |
| stderr.log | e69de29bb2d1d6434b8b29ae775ad8c2e48c5391 | 0 |
| Initial identity/AST preflight | c770727ff256e21c7723718ef27f6b8451b13752 | separate JSON |

The complete result SHA-256 is
2718060e094756ee371b173490c2817c1c95704e7ecf89beff4215d0f912570d.
The execution receipt SHA-256 is
4565e3431b357baaa6d24311b4c7825e85029fccdbc27951265d5d6cfdcf10c3.

After execution, a separate readback checked every recorded case status,
both source-before/source-after lists, current source-file hashes, and each
raw output hash against the receipt. This was file verification, not another
gate execution. No failed scientific trial was omitted: no scientific trial
was started, and the sole approved engineering run passed.

The pre-execution protocol remains unchanged. Passing this gate does not
validate externally supplied sampling, machine, moment, or policy-class
bounds. The planner continues to report bounds_verified_by_planner=false
and training_or_policy_improvement_guaranteed=false.
