# T6 execution result

The one root-approved attempt used source freeze
`9f1ae4287ce04762858634d5551618aa94c6cfb4`. All 24 locked source files remained
unchanged. No retry or additional experiment was run.

## Fresh families: every pair tied

All 24 fresh family pairs had identical parameter paths and assessment
outputs. Each arm accepted 29 proposals per family, then stopped on its
30th proposal because host projection produced no actual update. The
adaptive rule never activated backtracking on a nonzero fresh-family
proposal. Thus these data show **no adaptive performance gain**.

Both arms had mean assessment NDU **0.06290142362956617**, mean gain over
the initial policy **0.06425565869012705**, and **23 improved / 1 worsened**
families. The same held-out-within-family assessment case, family **276012**,
worsened by **−0.006317950852662062** for each arm. Training monotonicity did
not imply assessment improvement. Pairwise outcomes were **0 wins, 0 losses,
24 ties**.

## Disclosed old T5 regressions

These three regressions reused the saved T5 training inputs and compared
against the original fixed 48-proposal endpoint, without selecting a cycle
phase. They are not new capability tasks.

| Family | Proposed | Accepted | Rejected | Unused | Stop | Training gain over saved T5 final |
|---|---:|---:|---:|---:|---|---:|
| 275001 | 35 | 7 | 28 | 13 | Minimum step rejected | +0.000001947140827 |
| 275005 | 37 | 9 | 28 | 11 | Minimum step rejected | +0.000000393510664 |
| 275024 | 48 | 30 | 18 | 0 | Candidate budget exhausted | +0.000017544720164 |

All **46 accepted regression transitions** satisfied the predeclared
interval Armijo-plus-exact-1e-12 rule. Accepted-state repeats, two-cycles,
and training decreases were all zero, with certified positive final
training gain for every regression. All three predeclared mechanism checks
passed in the execution record.

There were still **30 actual training-decreasing candidates** among **74
rejected proposals**. They were rejected and retained, with their native
calls and evaluation costs. The result removes cycles from accepted state
transitions; it does not assert that every proposed step improves or that
the endpoint is an exact stationary point or global optimum.

## Complete costs and artifacts

The attempt completed with exit 0, empty stderr, CPU **19.713378 seconds**,
and wall **36.5795156955719 seconds** under the frozen CPU 220 s / child wall
240 s / 1 GiB / 32 MiB limits and a 300 s outer timeout.

There were **51 fits, 1,560 candidates, 1,438 accepted and 122 rejected
proposals**, leaving **888 unused candidate slots**. Native calls were
**3,120 of the maximum 4,896**, with **6,240 paired intent/returned log
rows**, zero unresolved intents, and zero integer-oracle mismatches.
Unused budgets were not filled with artificial zero updates. All candidate,
reference, interval, rejected-proposal and logging costs remain included.

`t6_raw_results.tar.gz` contains unmodified raw artifact bytes, including
the complete candidate curves, native journal, input worlds, fit/results,
execution plan/record and stdout/stderr. `MANIFEST.json` records every
member's size and SHA256 and the archive identity. The principal result,
fits, native receipt and execution records are also provided as identical
plain copies in this directory. No locked experiment source was changed
to package these results.

The model and training objective remain known and finite; independent data
custody is false. Native forward/gradient, production NDU registration,
new Agentd acknowledgement and full lifecycle benefit claims remain absent.
The separate independent result review must accompany any final qualification
claim; this file reports the actual attempt without claiming that review
before its completion.
