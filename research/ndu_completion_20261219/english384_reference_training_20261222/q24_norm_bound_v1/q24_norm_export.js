"use strict";
/* Pure arithmetic supplement. No imports, I/O, clock, model or authority grant.
   Pins are carried and shape-checked; the caller must authenticate original bytes.
   No function body is invoked when this source is loaded. */
function q24NormExportBound(inputText) {
  const Q = 1n << 24n, D = 1n << 1074n, UNIT = 1n << 1050n;
  const G = 1n << 48n, CQ = D * Q, ROUND = 3n * (D >> 1n);
  const GLOBAL_OP_LIMIT = 250000, MAX_BITS = 4096;
  const work = {input_chars:0,pin_checks:0,feature_attempts:0,feature_returns:0,
    feature_square_returns:0,master_attempts:0,master_decoded:0,
    coefficient_attempts:0,coefficient_returns:0,rne_attempts:0,rne_returns:0,
    negative_zero_words:0,root_calls:0,root_iterations:0,gcd_calls:0,gcd_steps:0,
    integer_attempts:0,integer_completed:0,max_result_bits:0,
    operations:{parse:0,add:0,sub:0,mul:0,div:0,mod:0,shift:0,and:0,cmp:0}};
  const out = {schema:"hepta.english384.q24-norm-export-result.v1",complete:false,
    first_error:null,stage:"input",state_pins:null,action:null,work,
    partial:{geometry:null,checked_blocks:[],all_coefficient_prerequisites:false},
    result:null,scope:{caller_pin_authentication_required:true,
      original_bytes_authenticated_here:false,same_readout_profile_required:true,
      actual_export_profile_authenticated_here:false,unknown_critic_error:null,
      unknown_selector_alpha:null,physical_cost:null,new_policy_accepted:false}};
  let limit = GLOBAL_OP_LIMIT;
  function need(ok, code) { if (!ok) { const e=new Error(code); e.code=code; throw e; } }
  function op(kind, f) {
    work.integer_attempts++; work.operations[kind]++;
    need(work.integer_attempts <= limit, "integer_work_limit");
    const v=f(); work.integer_completed++;
    if (typeof v === "bigint") {
      const a=v<0n ? -v : v, bits=a===0n ? 0 : a.toString(2).length;
      if (bits>work.max_result_bits) work.max_result_bits=bits;
      need(bits<=MAX_BITS,"integer_bit_limit");
    }
    return v;
  }
  const add=(a,b)=>op("add",()=>a+b), sub=(a,b)=>op("sub",()=>a-b);
  const mul=(a,b)=>op("mul",()=>a*b), div=(a,b)=>op("div",()=>a/b);
  const mod=(a,b)=>op("mod",()=>a%b), band=(a,b)=>op("and",()=>a&b);
  const cmp=(a,b)=>op("cmp",()=>a<b?-1:a>b?1:0);
  const shl=(a,b)=>op("shift",()=>a<<BigInt(b));
  const shr=(a,b)=>op("shift",()=>a>>BigInt(b));
  const abs=a=>cmp(a,0n)<0 ? sub(0n,a) : a;
  function keys(value, names, code) {
    need(value!==null && typeof value==="object" && !Array.isArray(value),code);
    const actual=Object.keys(value).sort(), expected=names.slice().sort();
    need(actual.length===expected.length &&
      actual.every((x,i)=>x===expected[i]),code);
  }
  function intWord(s, code) {
    need(typeof s==="string" && /^(0|-[1-9][0-9]{0,8}|[1-9][0-9]{0,8})$/.test(s),code);
    return op("parse",()=>BigInt(s));
  }
  function vector(value,n,code) { need(Array.isArray(value)&&value.length===n,code); }
  function pin(p) {
    work.pin_checks++; keys(p,["bytes","sha256"],"pin_shape");
    need(typeof p.bytes==="string" && /^[1-9][0-9]{0,7}$/.test(p.bytes)
      && Number(p.bytes)<=16777216 && typeof p.sha256==="string"
      && /^[0-9a-f]{64}$/.test(p.sha256) && !/^0{64}$/.test(p.sha256),"pin_shape");
  }
  function ceilRoot(n) {
    work.root_calls++; need(cmp(n,0n)>=0,"root_domain");
    if(cmp(n,0n)===0) return 0n;
    let lo=0n, hi=shl(1n,Math.ceil(n.toString(2).length/2)), local=0;
    while(cmp(lo,hi)<0) {
      local++; work.root_iterations++; need(local<=64,"root_work_limit");
      const mid=shr(add(lo,hi),1);
      if(cmp(mul(mid,mid),n)<0) lo=add(mid,1n); else hi=mid;
    }
    need(cmp(mul(lo,lo),n)>=0,"root_upper");
    const before=sub(lo,1n); need(cmp(mul(before,before),n)<0,"root_minimal");
    return lo;
  }
  function rat(n,d) {
    need(cmp(n,0n)>=0 && cmp(d,0n)>0,"ratio_domain");
    work.gcd_calls++; let a=n,b=d,local=0;
    while(cmp(b,0n)!==0) {
      local++; work.gcd_steps++; need(local<=4096 && work.gcd_steps<=16384,"gcd_work_limit");
      const t=mod(a,b); a=b; b=t;
    }
    return {numerator:div(n,a).toString(),denominator:div(d,a).toString()};
  }
  function decode(word) {
    work.master_attempts++;
    need(typeof word==="string" && /^[0-9a-f]{16}$/.test(word),"master_word_shape");
