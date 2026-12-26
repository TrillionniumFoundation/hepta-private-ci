"use strict";
/* Root may invoke once after freezing and reviewing this source and all inputs.
   Qualification does not alter the arithmetic function or invent an oracle. */
function runQ24NormQualification(arithmetic, fixtureText) {
  const out={schema:"hepta.english384.q24-norm-export-qualification.v1",
    complete:false,passed:false,first_error:null,records:[],checks:[],
    work:{calls_started:0,calls_returned:0,complete_calls:0,rejected_calls:0,
      checks:0,driver_integer_operations:0,module_integer_attempts:0,
      module_integer_completed:0},scope:{synthetic_hand_cases_only:true,
      model:0,fit:0,host:0,H:0,CAL_TEST_reads:0,old_qualification_replays:0}};
  let current="admission";
  function fail(code){const e=new Error(code);e.code=code;throw e;}
  function need(ok,code){if(!ok)fail(code);}
  function integer(f) {
    out.work.driver_integer_operations++;
    need(out.work.driver_integer_operations<=20000,"driver_integer_cap");return f();
  }
  function iv(s) {
    need(typeof s==="string" && /^(0|[1-9][0-9]{0,1023})$/.test(s),"verification_integer");
    return integer(()=>BigInt(s));
  }
  const eq=(a,b)=>integer(()=>a===b), le=(a,b)=>integer(()=>a<=b);
  const mul=(a,b)=>integer(()=>a*b), sub=(a,b)=>integer(()=>a-b);
  function ratioEq(a,b) {
    return eq(mul(iv(a.numerator),iv(b.denominator)),
      mul(iv(b.numerator),iv(a.denominator)));
  }
  function ratioLe(a,b) {
    return le(mul(iv(a.numerator),iv(b.denominator)),
      mul(iv(b.numerator),iv(a.denominator)));
  }
  function check(suffix,ok) {
    const name=current+"."+suffix;out.work.checks++;
    out.checks.push({name,passed:!!ok});if(!ok)fail("unexpected:"+name);
  }
  function prefixMatches(w,p) {
    return Object.keys(p).every(k=>w[k]===p[k]);
  }
  function rootsValid(g) {
    for(const [nkey,rkey] of [["NL","ceil_sqrt_NL"],["NR","ceil_sqrt_NR"]]) {
      const n=iv(g[nkey]),r=iv(g[rkey]);
      if(!le(n,mul(r,r))) return false;
      if(!eq(r,0n) && le(n,mul(sub(r,1n),sub(r,1n)))) return false;
    }
    return true;
  }
  function accounting(r,input,expectedFailure) {
    const w=r.work;
    if(![w.integer_attempts,w.integer_completed,w.max_result_bits]
      .every(Number.isInteger)) return false;
    if(w.integer_attempts<0||w.integer_completed<0||w.max_result_bits<0
      ||w.max_result_bits>4096||w.integer_attempts>input.work_limit+1) return false;
    return w.integer_attempts-w.integer_completed===(expectedFailure==="integer_work_limit"?1:0);
  }
  function scopeValid(r,input,hasPins) {
    return r.scope.original_bytes_authenticated_here===false
      &&r.scope.actual_export_profile_authenticated_here===false
      &&r.scope.same_readout_profile_required===true
      &&r.scope.caller_pin_authentication_required===true
      &&r.scope.unknown_critic_error===null&&r.scope.unknown_selector_alpha===null
      &&r.scope.physical_cost===null&&r.scope.new_policy_accepted===false
      &&(hasPins?JSON.stringify(r.state_pins)===JSON.stringify(input.pins):r.state_pins===null);
  }
  try {
    need(typeof arithmetic==="function","fixed_function_required");
    need(typeof fixtureText==="string"&&fixtureText.length<=1048576,"fixture_cap");
    const f=JSON.parse(fixtureText);
    need(f.schema==="hepta.english384.q24-norm-export-fixtures.v1"
      &&f.synthetic_hand_cases_only===true&&f.cases.length===16
      &&f.expected.calls===16&&f.expected.complete===8&&f.expected.rejected===8
      &&f.expected.checks===104,"fixed_fixture_identity");
    for(const c of f.cases) {
      current=c.id;
      need(typeof c.input_text==="string"&&c.input_text.length<=65536,"fixed_input_cap");
      const input=JSON.parse(c.input_text), expected=c.expected;
      const record={id:c.id,input_text:c.input_text,input_pin:c.input_pin,
        expected:expected,returned:false,result:null};
      out.records.push(record);out.work.calls_started++;
      const r=arithmetic(c.input_text);
      record.returned=true;record.result=r;out.work.calls_returned++;
      out.work.module_integer_attempts+=r.work.integer_attempts;
      out.work.module_integer_completed+=r.work.integer_completed;
      if(r.complete)out.work.complete_calls++;else out.work.rejected_calls++;
      if(expected.complete) {
        check("status",r.complete===true&&r.first_error===null&&r.stage==="complete");
        check("exact_prefix",prefixMatches(r.work,expected.prefix));
        check("hand_bound",r.result!==null&&r.result.selected===expected.selected
          &&ratioEq(r.result.error_upper,expected.delta));
        check("exact_geometry",["NL","NR","C1"].every(k=>
          r.result.geometry[k]===expected.geometry[k]));
        check("integer_root_minimality",rootsValid(r.result.geometry));
        const values=Object.values(r.result.bounds);
        const universal={numerator:"25728",denominator:"16777216"};
        const isStrict=!ratioEq(r.result.error_upper,universal);
        check("min_and_fallback",values.length===4&&values.every(v=>ratioLe(r.result.error_upper,v))
          &&ratioLe(r.result.error_upper,universal)
          &&r.result.strictly_tighter_than_universal===isStrict);
        check("scope_and_pins",scopeValid(r,input,true)
          &&r.partial.all_coefficient_prerequisites===true
          &&r.result.F64_evaluator_rounding_error===null
          &&r.result.critic_error_epsilon===null&&r.result.selector_gap_alpha===null
          &&r.result.original_utility_scale==="64");
        check("accounting",accounting(r,input,null));
      } else {
        check("status",r.complete===false&&r.first_error!==null
          &&r.first_error.code===expected.first_error.code
          &&r.first_error.stage===expected.first_error.stage);
        check("exact_prefix",prefixMatches(r.work,expected.prefix));
        check("no_fallback_result",r.result===null
          &&r.partial.all_coefficient_prerequisites===false);
        check("scope_and_pins",scopeValid(r,input,expected.first_error.code!=="pin_shape"));
        check("accounting",accounting(r,input,expected.first_error.code));
      }
    }
    need(out.work.calls_started===16&&out.work.calls_returned===16
      &&out.work.complete_calls===8&&out.work.rejected_calls===8
      &&out.work.checks===104,"fixed_complete_counts");
    need(out.work.module_integer_attempts<=4000016,"aggregate_module_cap");
    need(JSON.stringify(out).length<=2097152,"full_output_cap");
    out.complete=true;out.passed=true;
  } catch(e) {
    out.complete=false;out.passed=false;
    out.first_error={case:current,code:typeof e.code==="string"?e.code:"unexpected_exception",
      message:String(e.message||e).slice(0,200)};
  }
  return out;
}
