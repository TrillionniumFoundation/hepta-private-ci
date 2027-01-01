/* Source-only independent fixed-nine qualifier; no Python or production math helpers. */
function createLaplaceNineQualificationV8() {
  "use strict";
  const REQUESTS_TEXT = "{\"schema\":\"pft.brownian-laplace.fixed-nine.v1\",\"core_calls\":9,\"oracle_terms\":1024,\"cases\":[{\"id\":\"analytic_ln2\",\"oracle_m\":2,\"expected_status\":\"enclosed\",\"expected_work\":3972,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-ln2\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"4\"],[\"1\",\"4\"]]}},{\"id\":\"analytic_ln3\",\"oracle_m\":3,\"expected_status\":\"enclosed\",\"expected_work\":3976,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-ln3\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"3\"],[\"1\",\"3\"]],\"q2\":[[\"1\",\"9\"],[\"1\",\"9\"]]}},{\"id\":\"same_root_not_established\",\"expected_status\":\"not_established\",\"expected_reason\":\"ROOT_BOXES_NOT_STRICTLY_SEPARATED\",\"expected_work\":3933,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-equal-roots\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"2\"],[\"1\",\"2\"]]}},{\"id\":\"box_contains_valid_law\",\"expected_status\":\"not_established\",\"expected_reason\":\"UNIFORM_POSITIVE_VARIANCE_NOT_ESTABLISHED\",\"expected_work\":3936,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-partly-compatible\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"16\"],[\"1\",\"4\"]]}},{\"id\":\"conditional_contract_rejected\",\"expected_status\":\"input_rejected\",\"expected_reason\":\"UNCONDITIONAL_CONTINUOUS_CONTRACT_REQUIRED\",\"expected_work\":0,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"conditional_on_hit\",\"law_id\":\"synthetic-wrong-contract\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"4\"],[\"1\",\"4\"]]}},{\"id\":\"zero_q_rejected\",\"expected_status\":\"input_rejected\",\"expected_reason\":\"STRICT_Q_INTERVAL\",\"expected_work\":10,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-zero-q\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"0\",\"1\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"4\"],[\"1\",\"4\"]]}},{\"id\":\"noncanonical_rational_rejected\",\"expected_status\":\"input_rejected\",\"expected_reason\":\"CANONICAL_RATIONAL_REQUIRED\",\"expected_work\":1,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-not-reduced\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"2\",\"4\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"4\"],[\"1\",\"4\"]]}},{\"id\":\"input_129_bits_rejected\",\"expected_status\":\"input_rejected\",\"expected_reason\":\"INPUT_BIT_CAP\",\"expected_work\":0,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-over-cap\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"340282366920938463463374607431768211456\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"2\"],[\"1\",\"2\"]],\"q2\":[[\"1\",\"4\"],[\"1\",\"4\"]]}},{\"id\":\"negative_drift_ln2\",\"oracle_mode\":\"negative_drift\",\"expected_status\":\"enclosed\",\"expected_work\":3972,\"request\":{\"schema\":\"hepta.brownian.unconditional-laplace-box.v1\",\"observation_contract\":\"continuous_unconditional_first_hit_laplace\",\"law_id\":\"synthetic-negative-drift-ln2\",\"source_id\":\"fixed-analytic-qualification\",\"rho1\":[\"1\",\"1\"],\"rho2\":[\"3\",\"1\"],\"distance\":[\"1\",\"1\"],\"q1\":[[\"1\",\"4\"],[\"1\",\"4\"]],\"q2\":[[\"1\",\"8\"],[\"1\",\"8\"]]}}]}\n";
  const IDS = ["analytic_ln2", "analytic_ln3", "same_root_not_established", "box_contains_valid_law",
    "conditional_contract_rejected", "zero_q_rejected", "noncanonical_rational_rejected", "input_129_bits_rejected", "negative_drift_ln2"];
  const CASE_CAPS = [65536,65536,16384,16384,4096,4096,4096,4096,65536];
  const ZERO = {n:0n,d:1n}, ONE = {n:1n,d:1n}, TWO = {n:2n,d:1n};
  let attempted = false;
  function need(ok, code) { if (!ok) { const e = new Error(code); e.name = "QualificationRejected"; throw e; } }
  function bits(n) { return n === 0n ? 0 : (n < 0n ? -n : n).toString(2).length; }
  function plain(x) { return x !== null && typeof x === "object" && Object.getPrototypeOf(x) === Object.prototype; }
  function brief(e) { return {type:String(e && e.name || "Error").slice(0,80),
    code:String(e && e.message || "NO_MESSAGE").slice(0,160)}; }
  function ascii(value) {
    const text = JSON.stringify(value) + "\n";
    need(/^[\x00-\x7f]*$/.test(text), "ASCII_OUTPUT");
    return text;
  }
  function gcd(a,b,record) {
    a = a < 0n ? -a : a; b = b < 0n ? -b : b;
    let local = 0;
    while (b !== 0n) {
      need(++local <= 32770, "GCD_LOCAL_STEP_CAP");
      record.gcd_divisions_attempted++;
      need(record.gcd_divisions_attempted <= 134217728, "GCD_TOTAL_STEP_CAP");
      const remainder = a % b;
      record.gcd_divisions_returned++;
      a = b; b = remainder;
    }
    return a;
  }
  function normalize(n,d,record) {
    need(d !== 0n, "ORACLE_ZERO_DENOMINATOR");
    if (d < 0n) { n = -n; d = -d; }
    const w = Math.max(bits(n),bits(d));
    record.maximum_intermediate_integer_bits = Math.max(record.maximum_intermediate_integer_bits,w);
    need(w <= 16400, "ORACLE_INTERMEDIATE_INTEGER_CAP");
    const g = gcd(n,d,record);
    return {n:n/g,d:d/g};
  }
  function hex(r) { return {n_hex:r.n.toString(16),d_hex:r.d.toString(16)}; }
  function makeHelper() { return {gcd_divisions_attempted:0,gcd_divisions_returned:0,
    maximum_intermediate_integer_bits:0,comparisons_attempted:0,comparisons_returned:0}; }

  function ordinaryLogOracle(m,record,cache) {
    Object.assign(record,{status:"entered",m,terms:1024,terms_attempted:0,terms_returned:0,
      attempted:0,returned:0,validated:0,maximum_fraction_bits:0,...makeHelper()});
    function operation(kind,a,b,cap=4096) {
      record.attempted++;
      need(record.attempted <= 3089, "ORACLE_WORK_CAP");
      let n,d;
      if (kind === "mul") { n=a.n*b.n; d=a.d*b.d; }
      else if (kind === "add") { n=a.n*b.d+b.n*a.d; d=a.d*b.d; }
      else if (kind === "sub") { n=a.n*b.d-b.n*a.d; d=a.d*b.d; }
      else { need(kind === "div" && b.n !== 0n, "ORACLE_OPERATION"); n=a.n*b.d; d=a.d*b.n; }
      const value = normalize(n,d,record);
      record.returned++;
      const w = Math.max(bits(value.n),bits(value.d));
      record.maximum_fraction_bits = Math.max(record.maximum_fraction_bits,w);
      need(w <= cap, "ORACLE_FRACTION_CAP"); record.validated++;
      return value;
    }
    try {
      need(Number.isInteger(m) && (m === 2 || m === 3), "ORACLE_FIXED_M");
      const z={n:BigInt(m-1),d:BigInt(m)};
      let power=ONE, lower=ZERO;
      for (let j=1;j<=1024;j++) {
        record.terms_attempted++;
        power=operation("mul",power,z);
        lower=operation("add",lower,operation("div",power,{n:BigInt(j),d:1n}));
        record.terms_returned++;
      }
      const next=operation("mul",power,z), remaining=operation("sub",ONE,z);
      const divisor=operation("mul",{n:1025n,d:1n},remaining);
      const tail=operation("div",next,divisor), upper=operation("add",lower,tail);
      need(lower.n>0n && tail.n>0n && lower.n*upper.d<upper.n*lower.d &&
        upper.n<2n*upper.d,"ORACLE_POSITIVE_TAIL");
      const references={
        k1:[lower,upper],
        k2:[operation("mul",TWO,lower,8192),operation("mul",TWO,upper,8192)],
        variance:[operation("div",ONE,operation("mul",upper,upper,8192),8192),
                  operation("div",ONE,operation("mul",lower,lower,8192),8192)],
        mu:[operation("div",ONE,operation("mul",TWO,upper,8192),8192),
            operation("div",ONE,operation("mul",TWO,lower,8192),8192)],
        sigma:[operation("div",ONE,upper,8192),operation("div",ONE,lower,8192)]
      };
      record.log_enclosure={lower:hex(lower),upper:hex(upper)};
      record.reference_enclosures=Object.fromEntries(Object.entries(references).map(([k,p])=>[k,p.map(hex)]));
      record.reference_formula="k1=L;k2=2L;variance=1/L^2;mu=1/(2L);sigma=1/L";
      need(record.attempted===3089 && record.returned===3089 && record.validated===3089 &&
        record.terms_attempted===1024 && record.terms_returned===1024,"ORACLE_COMPLETE_COUNTS");
      cache.set(m,{lower,upper});
      record.status="returned";
      return references;
    } catch (e) { record.status="failed";record.error=brief(e);throw e; }
  }


  function negativeLn2Reference(cache,record) {
    Object.assign(record,{status:"entered",source_case:"analytic_ln2",source_route:"cached exact log enclosure",
      m:2,terms:0,terms_attempted:0,terms_returned:0,attempted:0,returned:0,validated:0,
      maximum_fraction_bits:0,...makeHelper()});
    function operation(kind,a,b) {
      record.attempted++;need(record.attempted<=14,"NEGATIVE_REFERENCE_WORK_CAP");
      let n,d;
      if(kind==="mul"){n=a.n*b.n;d=a.d*b.d;}
      else {need(kind==="div" && b.n!==0n,"NEGATIVE_REFERENCE_OPERATION");n=a.n*b.d;d=a.d*b.n;}
      const value=normalize(n,d,record);record.returned++;
      const w=Math.max(bits(value.n),bits(value.d));
      record.maximum_fraction_bits=Math.max(record.maximum_fraction_bits,w);
      need(w<=8192,"NEGATIVE_REFERENCE_FRACTION_CAP");record.validated++;return value;
    }
    try {
      need(cache.has(2),"COMPLETE_ORIGINAL_LN2_ORACLE_REQUIRED");
      const {lower,upper}=cache.get(2),three={n:3n,d:1n},minusOne={n:-1n,d:1n};
      const references={
        k1:[operation("mul",TWO,lower),operation("mul",TWO,upper)],
        k2:[operation("mul",three,lower),operation("mul",three,upper)],
        variance:[operation("div",ONE,operation("mul",upper,upper)),
                  operation("div",ONE,operation("mul",lower,lower))],
        mu:[operation("div",minusOne,operation("mul",TWO,lower)),
            operation("div",minusOne,operation("mul",TWO,upper))],
        sigma:[operation("div",ONE,upper),operation("div",ONE,lower)]
      };
      record.reference_enclosures=Object.fromEntries(Object.entries(references).map(([k,p])=>[k,p.map(hex)]));
      record.reference_formula="k1=2L;k2=3L;variance=1/L^2;mu=-1/(2L);sigma=1/L";
      need(record.attempted===14 && record.returned===14 && record.validated===14,"NEGATIVE_REFERENCE_COUNTS");
      record.status="returned";return references;
    } catch(e) {record.status="failed";record.error=brief(e);throw e;}
  }

  function outputFraction(value,helper) {
    need(plain(value) && Object.keys(value).sort().join(",")==="denominator,numerator","CORE_RATIONAL_FIELDS");
    const n=value.numerator,d=value.denominator;
    need(typeof n==="string" && typeof d==="string" && n.length>=1 && n.length<=618 &&
      d.length>=1 && d.length<=617 && /^(0|-?[1-9][0-9]*)$/.test(n) &&
      /^[1-9][0-9]*$/.test(d),"CORE_RATIONAL_TEXT_CAP");
    const a=BigInt(n),b=BigInt(d);
    helper.maximum_intermediate_integer_bits=Math.max(helper.maximum_intermediate_integer_bits,bits(a),bits(b));
    need(bits(a)<=2048 && bits(b)<=2048 && gcd(a,b,helper)===1n,"CORE_RATIONAL_CANONICAL_CAP");
    return {n:a,d:b};
  }
  function le(a,b,helper) {
    helper.comparisons_attempted++;
    need(bits(a.n)+bits(b.d)<=16400 && bits(b.n)+bits(a.d)<=16400,"COMPARISON_INTEGER_CAP");
    const left=a.n*b.d,right=b.n*a.d;
    helper.maximum_intermediate_integer_bits=Math.max(helper.maximum_intermediate_integer_bits,bits(left),bits(right));
    const result=left<=right;
    helper.comparisons_returned++;
    return result;
  }

  function run(core,requestsText,trace) {
    need(!attempted,"QUALIFICATION_ALREADY_ATTEMPTED");
    need(plain(trace) && Object.keys(trace).length===0,"EMPTY_PLAIN_TRACE_REQUIRED");
    attempted=true;
    Object.assign(trace,{schema:"pft.brownian-laplace.v8-fixed-nine-result.v1",status:"entered",
      cases:[],errors:[],counts:{core_attempted:0,core_returned:0,expected_rejections:0,cases_validated:0,
      assertions_attempted:0,assertions_validated:0,oracle_attempted:0,oracle_returned:0,
      oracle_series_attempted:0,oracle_series_returned:0},
      checker_helper_steps:makeHelper(),automatic_retry:false});
    const R=trace,cache=new Map();
    function check(ok,code) { R.counts.assertions_attempted++;need(ok,code);R.counts.assertions_validated++; }
    try {
      need(core && typeof core.invertLaplaceBox==="function","PRODUCTION_API");
      need(typeof requestsText==="string" && requestsText===REQUESTS_TEXT,"EXACT_FIXED_REQUEST_BYTES");
      const requests=JSON.parse(requestsText);
      need(requests.schema==="pft.brownian-laplace.fixed-nine.v1" && requests.core_calls===9 &&
        requests.oracle_terms===1024 && requests.cases.map(c=>c.id).join("|")===IDS.join("|"),"FIXED_CASES");
      for(let index=0;index<9;index++) {
        const c=requests.cases[index],t={},record={id:c.id,status:"entered",core_trace:t};
        R.cases.push(record);
        try {
          R.counts.core_attempted++;
          let result=null,caught=null;
          try { result=core.invertLaplaceBox(c.request,t);R.counts.core_returned++;record.core_result=result; }
          catch(e) { caught=e;record.core_exception=brief(e); }
          if(c.expected_status==="input_rejected") {
            check(caught && caught.name==="InputRejected","EXPECTED_INPUT_REJECTION");
            check(caught.message===c.expected_reason && t.status==="input_rejected","REJECTION_REASON");
            R.counts.expected_rejections++;
          } else {
            check(caught===null && result.status===c.expected_status && t.status===c.expected_status,
              "EXPECTED_NORMAL_RETURN");
            if(c.expected_status==="not_established") {
              check(result.enclosure===null && result.reason===c.expected_reason &&
                ascii(result.partial)===ascii(t.partial),"NOT_ESTABLISHED_CONTRACT");
              record.core_result=result;
            } else {
              record.core_result=result;record.oracle={};
              R.counts.oracle_attempted++;
              let reference;
              if(c.oracle_mode==="negative_drift") reference=negativeLn2Reference(cache,record.oracle);
              else { R.counts.oracle_series_attempted++;
                reference=ordinaryLogOracle(c.oracle_m,record.oracle,cache);
                R.counts.oracle_series_returned++; }
              R.counts.oracle_returned++;
              const observed={k1:result.root_intervals[0],k2:result.root_intervals[1],
                variance:result.variance,mu:result.mu,sigma:result.sigma};
              record.oracle_containment={};
              for(const name of Object.keys(reference)) {
                const lo=outputFraction(observed[name].lower,R.checker_helper_steps);
                const hi=outputFraction(observed[name].upper,R.checker_helper_steps);
                const pair=reference[name];
                const bounds={lower:le(lo,pair[0],R.checker_helper_steps),upper:le(pair[1],hi,R.checker_helper_steps)};
                record.oracle_containment[name]=bounds;
                check(bounds.lower,"ORACLE_LOWER_"+name);check(bounds.upper,"ORACLE_UPPER_"+name);
              }
              if(c.oracle_mode==="negative_drift")
                check(outputFraction(result.mu.upper,R.checker_helper_steps).n<0n,"NEGATIVE_DRIFT_RESOLVED");
              check(result.sigma_strictly_positive_from_variance===true &&
                result.statistical_confidence_constructed===false &&
                result.general_parameter_field_identification===false,"POSITIVE_SCOPE");
            }
          }
          check(["attempted","admitted","returned","validated"].every(k=>t.arithmetic[k]===c.expected_work),
            "EXPLICIT_WORK_COUNT");
          const logs=c.expected_status!=="input_rejected";
          check(t.log_series_completed===(logs?5:0) && t.series_terms_completed===(logs?480:0) &&
            t.range_reductions_completed===(logs?4:0) && t.sqrt_completed===(c.expected_status==="enclosed"?2:0),
            "ALGORITHM_COUNTS");
          check(t.attempted===1 && t.validated===(c.expected_status==="input_rejected"?0:1) &&
            t.returned===(c.expected_status==="input_rejected"?0:1) &&
            t.enclosure_completed===(c.expected_status==="enclosed"?1:0),"RETURN_LEDGER");
          record.status="passed";
        } catch(e) { record.status="failed";record.check_error=brief(e); }
        const raw=ascii(record);
        if(raw.length>CASE_CAPS[index]) {
          R.errors.push({stage:"case_output_cap",id:c.id,bytes:raw.length});
          const projected={};
          for(const key of Object.keys(t))
            if(!["partial","log_witnesses","log_two","helper_steps"].includes(key)) projected[key]=t[key];
          const failed={id:c.id,status:"failed",reason:"CASE_OUTPUT_CAP",omitted_record_bytes:raw.length,
            complete_diagnostics_retained:false,core_trace_counts:projected};
          need(ascii(failed).length<=CASE_CAPS[index],"FALLBACK_CASE_CAP");R.cases[index]=failed;
        } else if(record.status==="passed") R.counts.cases_validated++;
      }
      const c=R.counts;
      check(c.core_attempted===9 && c.core_returned===5 && c.expected_rejections===4 &&
        c.cases_validated===9 && c.oracle_attempted===3 && c.oracle_returned===3 &&
        c.oracle_series_attempted===2 && c.oracle_series_returned===2 &&
        R.cases.every(x=>x.status==="passed"),"QUALIFICATION_TOTALS");
      const fields=["log_series_completed","series_terms_completed","range_reductions_completed","sqrt_completed"];
      const totals=Object.fromEntries(fields.map(k=>[k,R.cases.reduce((a,x)=>a+x.core_trace[k],0)]));
      totals.explicit_work=R.cases.reduce((a,x)=>a+x.core_trace.arithmetic.validated,0);
      totals.oracle_arithmetic=R.cases.reduce((a,x)=>a+(x.oracle?x.oracle.validated:0),0);
      R.totals=totals;
      check(totals.log_series_completed===25 && totals.series_terms_completed===2400 &&
        totals.range_reductions_completed===20 && totals.sqrt_completed===6 &&
        totals.explicit_work===19800 && totals.oracle_arithmetic===6192,"TOTAL_WORK_COUNTS");
      R.status="completed_passed";
    } catch(e) { R.status="failed";R.errors.push({stage:"qualification",...brief(e)}); }
    R.scope={implementation:"independent V8 BigInt qualification of separately bound V8 production",
      python_executed:false,samples:0,model_calls:0,arrays:0,network:0,
      old_qualifications:0,reference_route:"1024-term ordinary log series, no production log/sqrt helpers",
      execution_costs:"caller must observe; helper counts are not all V8 instructions"};
    const meta={};for(const key of Object.keys(R)) if(key!=="cases")meta[key]=R[key];
    const raw=ascii(R);
    if(ascii(meta).length>8192 || raw.length>262144) {
      R.status="failed";
      return {schema:R.schema,status:"failed",reason:"TOTAL_OUTPUT_CAP",counts:R.counts,
        omitted_record_bytes:raw.length,complete_diagnostics_retained:false,automatic_retry:false};
    }
    return R;
  }
  return {run};
}
