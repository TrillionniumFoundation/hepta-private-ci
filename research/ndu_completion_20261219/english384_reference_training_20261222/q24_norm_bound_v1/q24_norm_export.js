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
    let be=""; for(let i=14;i>=0;i-=2) be+=word.slice(i,i+2);
    const bits=op("parse",()=>BigInt("0x"+be));
    const exponent=Number(band(shr(bits,52),2047n));
    const fraction=band(bits,(1n<<52n)-1n), sign=shr(bits,63);
    need(exponent!==2047,"finite_master");
    let k=exponent===0 ? fraction : shl(add(fraction,1n<<52n),exponent-1);
    if(cmp(sign,0n)!==0) {
      if(cmp(k,0n)===0) work.negative_zero_words++;
      k=sub(0n,k);
    }
    work.master_decoded++; return k;
  }
  function rne(k) {
    work.rne_attempts++;
    const negative=cmp(k,0n)<0, a=negative?sub(0n,k):k;
    let q=div(a,UNIT); const rem=mod(a,UNIT), twice=shl(rem,1), order=cmp(twice,UNIT);
    if(order>0 || (order===0 && cmp(band(q,1n),0n)!==0)) q=add(q,1n);
    work.rne_returns++; return negative?sub(0n,q):q;
  }
  try {
    need(typeof inputText==="string" && inputText.length<=65536,"input_size");
    work.input_chars=inputText.length;
    for(let i=0;i<inputText.length;i++) need(inputText.charCodeAt(i)<=127,"input_ascii");
    let input; try { input=JSON.parse(inputText); } catch (_) { need(false,"input_json"); }
    need(JSON.stringify(input)===inputText,"input_canonical");
    keys(input,["schema","action","pins","features","coefficients","work_limit"],"input_fields");
    need(input.schema==="hepta.english384.q24-norm-export-input.v1","input_schema");
    need(Number.isInteger(input.action)&&input.action>=0&&input.action<4,"action_domain");
    need(Number.isInteger(input.work_limit)&&input.work_limit>=0
      &&input.work_limit<=GLOBAL_OP_LIMIT,"work_limit_domain");
    limit=input.work_limit; out.action=input.action; out.stage="pins";
    const pnames=["left_packet","right_packet","state","master_left","master_right",
      "master_control","export_left","export_right","export_control"];
    keys(input.pins,pnames,"pins_fields"); for(const n of pnames) pin(input.pins[n]);
    out.state_pins=input.pins; out.stage="shapes";
    const f=input.features,c=input.coefficients;
    keys(f,["left_q24","right_q24","controls_q24"],"feature_fields");
    keys(c,["left_master_le","right_master_le","control_master_le","bias_master_le",
      "left_q24","right_q24","control_q24","bias_q24"],"coefficient_fields");
    vector(f.left_q24,384,"left_feature_shape");vector(f.right_q24,384,"right_feature_shape");
    vector(f.controls_q24,32,"control_feature_shape");
    vector(c.left_master_le,384,"left_master_shape");vector(c.right_master_le,384,"right_master_shape");
    vector(c.control_master_le,32,"control_master_shape");
    vector(c.left_q24,384,"left_export_shape");vector(c.right_q24,384,"right_export_shape");
    vector(c.control_q24,32,"control_export_shape");
    const actual={left:[],right:[],control:[]}, N={left:0n,right:0n};
    let C1=0n;
    for(const [side,list] of [["left",f.left_q24],["right",f.right_q24],["control",f.controls_q24]]) {
      for(let i=0;i<list.length;i++) {
        out.stage="feature."+side+"["+i+"]"; work.feature_attempts++;
        const v=intWord(list[i],"feature_word");need(cmp(abs(v),Q)<=0,"feature_domain");
        actual[side].push(v);
        if(side==="control") C1=add(C1,abs(v));
        else {N[side]=add(N[side],mul(v,v));work.feature_square_returns++;}
        work.feature_returns++;
      }
    }
    out.stage="geometry";
    const rL=ceilRoot(N.left),rR=ceilRoot(N.right);
    const geomN=mul(32n,add(add(mul(98n,add(rL,rR)),mul(5n,C1)),mul(20n,Q)));
    const geomD=5n*Q*Q;
    out.partial.geometry={NL:N.left.toString(),NR:N.right.toString(),C1:C1.toString(),
      ceil_sqrt_NL:rL.toString(),ceil_sqrt_NR:rR.toString(),
      numerator:geomN.toString(),denominator:geomD.toString(),
      usable_before_all_coefficient_checks:false};
    let errorL1=0n,weightedControl=0n,biasError=0n;
    const errorSquares={left:0n,right:0n};
    function coefficient(word,code,kind) {
      work.coefficient_attempts++;
      const k=decode(word), bound=kind==="control"?D>>1n:D>>3n;
      need(cmp(abs(k),bound)<=0,"master_coordinate_domain");
      const q=intWord(code,"export_word");
      need(cmp(abs(q),kind==="bias"?Q>>3n:Q)<=0,"export_coordinate_domain");
      need(cmp(q,rne(k))===0,"export_rne_mismatch");
      const e=sub(mul(q,UNIT),k);
      need(cmp(abs(e),UNIT>>1n)<=0,"rne_error_bound");
      errorL1=add(errorL1,abs(e));work.coefficient_returns++;
      return {k,q,e};
    }
    for(const side of ["left","right"]) {
      let masterSquare=0n,exportL1=0n;
      const words=c[side+"_master_le"],codes=c[side+"_q24"];
      for(let i=0;i<384;i++) {
        out.stage="coefficient."+side+"["+i+"]";
        const v=coefficient(words[i],codes[i],"head");
        masterSquare=add(masterSquare,mul(v.k,v.k));
        exportL1=add(exportL1,abs(v.q));
        errorSquares[side]=add(errorSquares[side],mul(v.e,v.e));
      }
      out.stage="coefficient."+side+".bounds";
      need(cmp(masterSquare,(D*D)>>6n)<=0,"master_head_l2");
      need(cmp(exportL1,3n*Q)<=0,"export_head_l1");
      out.partial.checked_blocks.push(side);
    }
    let masterControlL1=0n,exportControlL1=0n;
    for(let i=0;i<32;i++) {
      out.stage="coefficient.control["+i+"]";
      const v=coefficient(c.control_master_le[i],c.control_q24[i],"control");
      masterControlL1=add(masterControlL1,abs(v.k));
      exportControlL1=add(exportControlL1,abs(v.q));
      weightedControl=add(weightedControl,mul(abs(v.e),abs(actual.control[i])));
    }
    out.stage="coefficient.control.bounds";
    need(cmp(masterControlL1,D>>1n)<=0,"master_control_l1");
    need(cmp(exportControlL1,Q>>1n)<=0,"export_control_l1");
    out.partial.checked_blocks.push("control"); out.stage="coefficient.bias";
    biasError=abs(coefficient(c.bias_master_le,c.bias_q24,"bias").e);
    out.partial.checked_blocks.push("bias");out.partial.all_coefficient_prerequisites=true;
    out.stage="coefficient_bounds";
    function rootError(s) {
      const product=mul(errorSquares[s],N[s]), q=shr(product,2100);
      const remainder=sub(product,shl(q,2100));
      const rounded=cmp(remainder,0n)===0?q:add(q,1n);
      need(rounded.toString(2).length<=64,"coefficient_root_argument_bits");
      return ceilRoot(rounded);
    }
    const kL=rootError("left"),kR=rootError("right");
    const coeffN=mul(64n,add(add(add(shl(add(kL,kR),1050),
      weightedControl),mul(biasError,Q)),ROUND));
    const l1N=mul(64n,add(mul(errorL1,Q),ROUND));
    const options=[{name:"universal",n:25728n,d:Q},
      {name:"geometry",n:geomN,d:geomD},
      {name:"actual_coefficient_l1",n:l1N,d:CQ},
      {name:"actual_coefficient_l2",n:coeffN,d:CQ}];
    let best=0;
    for(let i=1;i<options.length;i++) if(cmp(mul(options[i].n,options[best].d),
      mul(options[best].n,options[i].d))<0) best=i;
    out.stage="final_ratios";
    const bounds={};for(const o of options) bounds[o.name]=rat(o.n,o.d);
    const tighter=cmp(mul(options[best].n,Q),mul(25728n,options[best].d))<0;
    out.result={action:input.action,state_pins:input.pins,geometry:out.partial.geometry,
      bounds,selected:options[best].name,error_upper:bounds[options[best].name],
      strictly_tighter_than_universal:tighter,
      coefficient_root_grid_bits:48,coefficient_root_grid_numerators:[kL.toString(),kR.toString()],
      original_utility_scale:"64",original_normalized_clip:[["-1","16"],["1","16"]],
      ideal_function:"Exact real affine function of the supplied dyadic F64 coefficients, then the original clip and scale.",
      F64_evaluator_rounding_error:null,critic_error_epsilon:null,selector_gap_alpha:null};
    out.stage="complete";out.complete=true;
  } catch(e) {
    out.complete=false;out.result=null;
    out.first_error={code:typeof e.code==="string"?e.code:"internal_exception",
      stage:out.stage,message:String(e.message||e).slice(0,160)};
  }
  return out;
}
