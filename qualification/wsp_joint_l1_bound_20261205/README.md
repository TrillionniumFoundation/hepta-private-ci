# An exact near-minimal L1 certificate for the fixed joint91 action system

The accepted 91-word Q edit has L1 displacement **11.937281186545363**. For its **original final-margin** sufficient action polytope, an exact weak-duality calculation gives a lower bound of **11.935108954918038**. Thus its excess L1 over that problem's optimum is at most **0.0021722316273251473**, or **0.0181970382818283%** of the accepted displacement.

This bounds only parameter L1 for the one frozen target, fixed encoder/Belief, existing 147-coordinate domain, fixed TRAIN schedules and sufficient joint action inequalities. It is not a minimum-number-of-words result, maximum model value, a globally optimal network repair, a new-data guarantee, or an all-cost guarantee. In particular, extending the NDU cost domain changes the safety problem; this bound cannot qualify an edit for that different domain.

## Exact quantities

The feasible upper bound is:

`110101985492055091871 / 9223372036854775808`.

The certified lower bound is:

`571578164161263457482560400590830754935211714938241217 / 47890485652059026823698344598447161988085597568237568`.

The absolute gap upper bound is:

`104029227581363799349177501237748554970884121198399 / 47890485652059026823698344598447161988085597568237568`.

The exact report, multiplier bytes and support certificate preserve every numerator and denominator. Display decimals are not used to accept the certificate.

## Method and preserved inputs

The original selected HiGHS solve was already retained as `01.SOLVER.json`, 1,419,402 bytes, SHA256 `a7b03e67dac7d2fa6fccc53b369f22104e3606366d715c339d38f2b5085c5411`. Its 32,092 inequality marginals supplied the single fixed proposal `y=min(marginal,0)`. No positive marginal required clipping. There was no new optimization, refinement, subset choice, gradient step or model call.

All 32,094 original matrix rows were checked, then the original four target rows were explicitly replaced by the selected two. The resulting system has 31,795 common preservation rows, two target rows and 295 auxiliary rows. Every coefficient and conservatively rounded internal double-margin RHS was checked against actual retained native hidden and score words. The certificate then rebuilt every RHS for the **original delta=2^-20**, with the same per-Q error allowance 2^-35. Internal double-margin optimality was not substituted for the final contract.

The fixed serialized candidate was reloaded. All 31,797 original-margin action inequalities, 38,212 immutable comparisons, 4,177 protected network words, non-network fields and both parameter budgets passed. The recorded primal solution was also checked to serialize to this same candidate from the original trained Q words.

Only 260 dual rows have nonzero weight: 91 action comparisons over 91 native States and 169 auxiliary rows. The certificate includes their raw hidden and score words, exact coefficients and RHS, multipliers, all 294 residual coordinates, and the full retained marginal-word identity. The residual correction is applied over the increment box and a conservative auxiliary simplex. No assumption of exact floating-point dual feasibility or complementarity is made.

## Execution and scope

The prospective audit PLAN SHA is `7db1db33a66b0af1289346f4abdc79370a95752abd3c16cb28c2cd9228d04112`. One bounded ROG CPU run completed in **3.937404644 seconds**, with **626,871 checks**, zero optimizer calls and zero model calls. Its durable runtime job is `1a2445f8fbb-e37d-d4f1`, exit 0, complete output and confirmed terminal publication. All 143 pinned original inputs and seven source files remained unchanged.

The original local plan preparation first failed before creating a PLAN because its prior manifest did not list a redundant standalone environment-reference path. The old preparer and failure record remain in this directory. Removing that unused file role did not remove environment binding: all 32 original requests retain and verify the full same reference bytes and SHA. This preparation failure preceded the single scientific audit and produced no optimization or model work.

The full-row auditor relies on the previously qualified fixed environment and safe-action provenance. A portable support recheck can independently verify the numerical weak-duality claim from the retained certificate; it does not rerun the large native feature extraction or authenticate a market environment.

## Portable support verification

The original independent checker and its plan/result are retained unchanged in `independent/`. The `verify_support.py` successor changes only archive-relative input resolution, source-identity naming and the output destination; `PORTABILITY.patch` shows every change. It performs the same independently written support arithmetic and does not import the full producer.

Run from this directory using Python 3.11 or later:

```sh
python3 -B verify_support.py 48c940c0278ce7709a48700cd2719b795eb1ee48e750c995fffaff5c03af502c
```

The create-only verification output preserves any failure. The full original 67.5 MB input set remains at the pinned research host and is not duplicated here. Consequently this portable check covers all 32,092 marginal words and all 260 nonzero support rows, while the full 31,797-row primal feasibility, 4,177 protected words and reference-law provenance remain the separately retained primary qualification.

This addendum belongs to the fixed joint91 research package in [PR #8034](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8034). It does not modify the already frozen candidate, solver outputs or earlier package.
