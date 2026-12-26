"use strict";

// Root may invoke this once after reviewing/pinning all three source/input files.
// The supplied admit function is the exact finiteSamplingAdmissionV1 source.
function runFiniteSamplingAdmissionFixedV1(admit, fixtureRaw) {
  const caps = Object.freeze({
    input_chars: 131072, cases: 11, checks: 2048,
    kernel_calls: 11, json_serializations: 48,
    per_case_semantic_chars: 32768, report_chars: 262144
  });
  const work = {
    input_chars: 0, parses: 0, kernel_started: 0, kernel_returned: 0,
    checks: 0, json_serializations: 0, cases_passed: 0
  };
  const out = {
    schema: "hepta.finite-sampling.fixed-result.v1",
    complete: false, passed: false, first_error: null,
    experiment_kind: "predetermined_exact_arithmetic_no_samples",
    accepted_cases: 0, rejected_cases: 0,
    cases: [], structural_totals: {
      parses: 0, rows_entered: 0, rows_completed: 0,
      counts_checked: 0, atoms_checked: 0, rank_steps: 0
    }, work, caps
  };
  let stage = "fixture_admission", current = null;
  function fail(code) { const e = new Error(code); e.fixed_code = code; throw e; }
  function check(ok, code) {
    if (work.checks >= caps.checks) fail("HarnessCheckCap");
    work.checks += 1; if (!ok) fail(code);
  }
  function stringify(x) {
    if (work.json_serializations >= caps.json_serializations) fail("HarnessSerializationCap");
    work.json_serializations += 1; return JSON.stringify(x);
  }
  function semantic(r) {
    return {
      complete: r.complete, accepted: r.accepted, first_error: r.first_error,
      scope: r.scope, sampling_hypotheses_verified: r.sampling_hypotheses_verified,
      protected_runtime_identity_verified: r.protected_runtime_identity_verified,
      rows: r.rows, current_row: r.current_row, confidence: r.confidence,
      composition: r.composition, refused_reservation: r.refused_reservation
    };
  }
  try {
    check(typeof admit === "function", "KernelFunction");
    check(typeof fixtureRaw === "string", "FixtureString");
    work.input_chars = fixtureRaw.length;
    check(fixtureRaw.length <= caps.input_chars, "FixtureSize");
    work.parses = 1;
    let f;
    try { f = JSON.parse(fixtureRaw); } catch (_) { fail("FixtureJSON"); }
    check(f.schema === "hepta.finite-sampling.admission.fixed-inputs.v1", "FixtureSchema");
    check(Array.isArray(f.cases) && f.cases.length === caps.cases && f.expected_cases === caps.cases, "FixtureCases");
    const kernelCounterKeys = [
      "parses", "checks", "integer_ops", "rational_ops", "gcd_steps", "comparisons",
      "exports", "rows_entered", "rows_completed", "counts_checked", "atoms_checked", "rank_steps"
    ];
    for (let i = 0; i < f.cases.length; i += 1) {
      const c = f.cases[i]; current = c.id; stage = "kernel_call";
      check(c.id === "C" + String(i + 1).padStart(2, "0"), "FixtureOrder");
      check(typeof c.input_raw === "string" && c.input_raw.length <= f.expected_kernel_caps.input_chars, "KernelInputSize");
      check(c.input_raw.length === c.input_identity.bytes, "FrozenInputLength");
      check(work.kernel_started < caps.kernel_calls, "HarnessKernelCap");
      work.kernel_started += 1;
      const record = { id: c.id, passed: false, input_identity: c.input_identity, actual: null };
      out.cases.push(record);
      const r = admit(c.input_raw);
      work.kernel_returned += 1; record.actual = r;
      stage = "exact_semantic_comparison";
      check(r !== null && typeof r === "object" && r.schema === "hepta.finite-sampling.admission.result.v1", "ResultSchema");
      const actualText = stringify(semantic(r)), expectedText = stringify(c.expected_semantic);
      check(actualText.length <= caps.per_case_semantic_chars && expectedText.length <= caps.per_case_semantic_chars, "SemanticSize");
      check(actualText === expectedText, "ExactSemanticMismatch");
      stage = "work_comparison";
      check(stringify(r.caps) === stringify(f.expected_kernel_caps), "KernelCapsMismatch");
      for (const key of kernelCounterKeys) {
        check(Number.isSafeInteger(r.work[key]) && r.work[key] >= 0 && r.work[key] <= r.caps[key], "KernelWorkRange");
      }
      check(r.work.input_chars === c.input_raw.length, "InputWork");
      check(Number.isSafeInteger(r.work.max_bits) && r.work.max_bits >= 0 && r.work.max_bits <= r.caps.bits, "BitWork");
      for (const key of Object.keys(out.structural_totals)) {
        check(r.work[key] === c.expected_structural_work[key], "StructuralWorkMismatch");
        out.structural_totals[key] += r.work[key];
      }
      check(r.refused_reservation === null, "UnexpectedBudgetRefusal");
      if (r.accepted) out.accepted_cases += 1;
      else out.rejected_cases += 1;
      record.passed = true; work.cases_passed += 1;
    }
    stage = "summary"; current = null;
    check(out.accepted_cases === f.expected_accepted && out.rejected_cases === f.expected_rejected, "DecisionTotals");
    check(stringify(out.structural_totals) === stringify(f.expected_structural_totals), "StructuralTotals");
    check(work.kernel_started === caps.cases && work.kernel_returned === caps.cases && work.cases_passed === caps.cases, "CompleteCalls");
    check(stringify(out).length <= caps.report_chars, "ReportSize");
    out.passed = true; out.complete = true;
  } catch (e) {
    out.passed = false; out.complete = false;
    out.first_error = { code: e && e.fixed_code ? e.fixed_code : "UnexpectedException", stage, case: current };
  }
  return out;
}
