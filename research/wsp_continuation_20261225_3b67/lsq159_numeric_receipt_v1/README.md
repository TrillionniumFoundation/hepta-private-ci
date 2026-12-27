# LS159 numeric proposal receipt (prepared, not executed)

This is an isolated read-only qualification candidate. It is not registered as a Runtime provider and does not modify the existing three production native modules.

The module takes an administrator-bound original intent/done record, the exact compiled G/b/c and lambda words, and captured buffer artifacts. It recomputes exact rational SPD, radius, residual and suboptimality bounds for the returned residual delta. Every result keeps decision=null, quality_evaluated=false, adoption_authority=null and production_eligible=false. There is no invented gap threshold.

## Files and review order

1. PROOF_AND_SCOPE.zh.md and CONTRACT_DESIGN.json define the mathematical and evidence boundaries.
2. numeric_receipt.py contains the read-only checker. It exposes no execution or mutation API.
3. test_numeric_receipt.py defines 14 test methods and 17 review calls using independent hand-derived rational answers and explicit refusal controls.
4. QUALIFY.py is the single future bounded qualification entry point.
5. SOURCE_ORIGINS.json and reference/ preserve the exact already-observed original sources; they are not imported or executed by qualification.
6. PROTOCOL.json and FREEZE.json bind the complete prepared version. AST_PREPARATION_RECEIPT.json records parsing only and is deliberately outside the executable freeze.

The planned Git destination after review and qualification is workers/weight/qualification/lsq159_numeric_receipt_v1 on the existing PR #734 branch, whose prepared base is 2a6b3e4ccd93b69039a8ad5fc1457a1b5dd51f27. This directory is currently the independent research working copy, not a new published Runtime implementation.

## Execution gate

Preparation must not create ROOT_EXECUTION_APPROVAL.json or run QUALIFY.py. After root review, an independent create-only approval file must contain exactly:

{
  "schema": "hepta.lsq159.numeric-receipt-synthetic-approval.v1",
  "approved": true,
  "operation_key": "wsp-3b67-lsq159-numeric-receipt-synthetic-v1-q1",
  "protocol": {"bytes": "<actual integer byte count>", "sha256": "<actual SHA256>"},
  "freeze": {"bytes": "<actual integer byte count>", "sha256": "<actual SHA256>"}
}

The angle-bracket entries are documentation placeholders, not valid approval content. Only actual exact pins can pass the entry point. The approved command will use system Python with -I -S in the isolated task directory and the process limits in PROTOCOL.json. The run_q1 directory is create-only; an unknown or failed job is not automatically retried.

Only this synthetic qualification is proposed. It has zero actual model, teacher, TEST, Core, native, owned, backward or kernel calls. The fixture kernel byte string is explicitly not executable. A future real record loader needs separate source/compiler/lease/journal/termination evidence, and no completed full LDL159 native run is supplied here.

## Mathematical scope

The saved F64 quadratic is the objective. G already includes its original symmetrization and ridge. The checker uses m=1/131072 and the original R=708199901541993/1125899906842624. The reservation factor affects search only, not the final ball check.

For finite actual delta, strict Fraction LDL of G-mI and S<=R^2 lead to

gap = lambda*(R^2-S) + ||(G+lambda*I)delta-b||^2/(m+lambda).

This bounds compiled-objective suboptimality for any fixed nonnegative lambda. It does not imply an end-to-end task improvement. The tests include a valid but loose gap of 8192 to keep that distinction explicit.

The current 72-row ACT2 quality role and its three saved profiles are unrelated to LS159 quality. This work neither broadens that role nor consumes its quality permissions. It also does not alter the existing Core step limit or pretend the currently prepared full LDL kernel has a qualified execution path.
