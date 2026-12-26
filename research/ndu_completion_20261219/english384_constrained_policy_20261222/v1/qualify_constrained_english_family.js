"use strict";

/* Exactly eight frozen calls. No parent rule, model, fit or policy execution. */
function runConstrainedEnglishFamilyQualification(entry, fixtureText) {
  const out = {schema:"hepta.english384.constrained-family.qualification.v1",
    complete:false, passed:false, first_error:null, calls_attempted:0,
    calls_returned:0, checks:0, results:[], checks_passed:[],
    accounting:{laws:0,policies:0,gain_cells:0,risk_cells:0,resource_cells:0,
      rational:0,comparisons:0,integer:0,prefix_records:0},
    unexpected_prefix_preserved:true, old_credible_calls:0, actual_policy_calls:0};
  let current = "fixture_admission";
  function need(ok, name) {
    if (!ok) throw new Error(name);
  }
  function readPath(value, path) {
    let cursor = value;
    for (const key of path) {
      need(cursor !== null && cursor !== undefined &&
        Object.prototype.hasOwnProperty.call(Object(cursor),key), "expected_path");
      cursor = cursor[key];
    }
    return cursor;
  }
  try {
    need(typeof entry === "function", "entry_function");
    need(typeof fixtureText === "string" && fixtureText.length <= 65536, "fixture_size");
    const f = JSON.parse(fixtureText);
    need(f.schema === "hepta.english384.constrained-family.fixtures.v1" &&
      Array.isArray(f.cases) && f.cases.length === 8, "fixed_eight_cases");
    for (const item of f.cases) {
      current = item.id;
      need(Array.isArray(item.checks) && item.checks.length === 6, "fixed_six_checks");
      out.calls_attempted++;
      const result = entry(item.input);
      out.calls_returned++;
      out.results.push({case_id:item.id,input:item.input,result});
      // Preserve the complete raw result before any assertion can stop this call sequence.
      for (let i=0; i<item.checks.length; i++) {
        const check = item.checks[i], actual = readPath(result,check.path);
        const ok = JSON.stringify(actual) === JSON.stringify(check.expected);
        out.checks++;
        out.checks_passed.push({case_id:item.id,index:i,path:check.path,
          expected:check.expected,actual,passed:ok});
        need(ok, "unexpected_case_result:" + item.id + ":" + i);
      }
      for (const key of Object.keys(out.accounting)) {
        const value = key === "prefix_records" ? result.prefix.length : result.work[key];
        need(Number.isSafeInteger(value) && value >= 0, "finite_work_counter");
        out.accounting[key] += value;
      }
    }
    current = "fixed_accounting";
    const actual = out.accounting, expected = f.expected_accounting;
    const ok = JSON.stringify(actual) === JSON.stringify(expected);
    out.checks++;
    out.checks_passed.push({case_id:"ALL",index:0,expected,actual:{...actual},passed:ok});
    need(ok, "fixed_structural_and_helper_accounting");
    need(out.calls_attempted === 8 && out.calls_returned === 8 && out.checks === 49,
      "fixed_call_check_totals");
    out.passed = true;
    out.complete = true;
  } catch (error) {
    out.complete = false;
    out.passed = false;
    out.first_error = {phase:current,message:String(error && error.message || error).slice(0,512)};
  }
  return out;
}
