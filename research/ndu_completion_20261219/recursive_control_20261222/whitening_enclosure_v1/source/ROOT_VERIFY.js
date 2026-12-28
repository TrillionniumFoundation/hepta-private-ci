"use strict";
function reviewWhitening(h,original,successor,complete,sourceRust){
 const R={schema:"hepta.root.whitening-enclosure-review.v1",complete:false,first_error:null,checks:0,cases:0,interval_levels:0,component_steps:0,grid_roundings:0,new_H:0,new_Rust:0,new_Reader:0,new_model:0,owner_changes:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b),Q=1n<<24n;
 function rat(n,d=1n){ck(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return {n:n/a,d:d/a};}
 const z=rat(0n),one=rat(1n),add=(a,b)=>rat(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>rat(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(a.n*b.n,a.d*b.d),div=(a,b)=>rat(a.n*b.d,a.d*b.n),cmp=(a,b)=>a.n*b.d-b.n*a.d;
 const abs=a=>a.n<0n?neg(a):a,min=(a,b)=>cmp(a,b)<=0n?a:b,max=(a,b)=>cmp(a,b)>=0n?a:b,pack=a=>[String(a.n),String(a.d)];
 const read=a=>{ck(Array.isArray(a)&&a.length===2,"rational shape");const r=rat(BigInt(a[0]),BigInt(a[1]));ck(same(pack(r),a),"canonical rational");return r;};
 const eq=(a,b,s)=>ck(cmp(a,b)===0n,s),saved=(a,b,s)=>eq(read(a),b,s),pairs=(a,b,s)=>{saved(a[0],b[0],s+" lower");saved(a[1],b[1],s+" upper");};
 const floor=a=>a.n>=0n?a.n/a.d:-((-a.n+a.d-1n)/a.d),ceil=a=>-floor(neg(a));
 function rne(a){const sign=a.n<0n?-1n:1n,n=a.n<0n?-a.n:a.n,q=n/a.d,r=n%a.d;return sign*(q+(2n*r>a.d||2n*r===a.d&&q%2n!==0n?1n:0n));}
 function grid(a,p,upper){R.grid_roundings++;const d=1n<<BigInt(p),v=mul(a,rat(d));return rat(upper?ceil(v):floor(v),d);}
 function decode(word){
  ck(/^[0-9a-f]{16}$/.test(word),"exact binary64 input spelling");
  const n=BigInt("0x"+word),e=Number(n>>52n&2047n),fraction=n&((1n<<52n)-1n),sign=n>>63n?-1n:1n;
  ck(e!==2047,"finite binary64");const mantissa=e?(1n<<52n)+fraction:fraction,power=e?e-1075:-1074;
  return power>=0?rat(sign*(mantissa<<BigInt(power))):rat(sign*mantissa,1n<<BigInt(-power));
 }
 function numeric(word){const dv=new DataView(new ArrayBuffer(8));dv.setBigUint64(0,BigInt("0x"+word),false);return dv.getFloat64(0,false);}
 function numberWord(v){ck(Number.isFinite(v),"finite shadow");const dv=new DataView(new ArrayBuffer(8));dv.setFloat64(0,v===0?0:v,false);return dv.getBigUint64(0,false).toString(16).padStart(16,"0");}
 function members(b){const m={};for(const f of b.payloads){ck(h.utf8(f.content).length===f.bytes&&h.sha256(f.content)===f.sha256,"member full pin "+f.name);ck(!Object.hasOwn(m,f.name),"unique member");m[f.name]=f.content;}return m;}
 function classification(rows,bound){
  let outside=false,unresolved=false,ambiguous=false;
  const details=rows.map(row=>row.map(v=>{
   const ex=cmp(v[1],neg(bound))<0n||cmp(v[0],bound)>0n,inside=cmp(v[0],neg(bound))>=0n&&cmp(v[1],bound)<=0n;
   const q=v.map(x=>String(rne(mul(x,rat(Q)))));outside||=ex;unresolved||=!inside;ambiguous||=q[0]!==q[1];
   return {interval:v.map(pack),domain:ex?"outside":inside?"inside":"unresolved",q24_endpoint_rounds:q,unique_q24:q[0]===q[1]?q[0]:null};
  }));
  const status=outside?"outside_original_domain":unresolved?"domain_unresolved":ambiguous?"ambiguous_quantization":"certified";
  return {status,details,q24_raw:status==="certified"?details.map(row=>row.map(x=>x.unique_q24)):null};
 }
 try{
  const O=members(original),S=members(successor),M=members(complete);
  ck(original.actual===null&&successor.actual===null,"both pre-execution source records");
  for(const key of Object.keys(S))ck(S[key]===M[key],"successor full actual source identity "+key);
  for(const key of Object.keys(O))if(!["source/WHITENING_CHECKS.js","REQUEST.json","STATIC_CHECKS.json"].includes(key))ck(O[key]===S[key],"unchanged numerical/source/plan "+key);
  const oldStatic=JSON.parse(O["STATIC_CHECKS.json"]),newStatic=JSON.parse(S["STATIC_CHECKS.json"]),restored=JSON.parse(S["STATIC_CHECKS.json"]);
  ck(newStatic.schema==="hepta.standalone-whitening-static-checks.v1.1"&&newStatic.parent_v1_entry_attempts===1&&newStatic.single_line_patch_forward_reverse_exact,"explicit static lineage update");
  const changedStatic=newStatic.syntax[2];ck(changedStatic.key==="whitening_checker_v11_source"&&changedStatic.bytes===h.utf8(S["source/WHITENING_CHECKS.js"]).length&&changedStatic.sha256===h.sha256(S["source/WHITENING_CHECKS.js"]),"new checker static pin");
  restored.schema=oldStatic.schema;restored.syntax[2]=oldStatic.syntax[2];delete restored.parent_v1_entry_attempts;delete restored.single_line_patch_forward_reverse_exact;
  ck(same(restored,oldStatic),"remaining static metadata unchanged");
  const before="JSON.stringify(c.expected.legacy_raw)",after="JSON.stringify(c.expected.legacy_raw[0])";
  ck(O["source/WHITENING_CHECKS.js"].split(before).length===2&&O["source/WHITENING_CHECKS.js"].replace(before,after)===S["source/WHITENING_CHECKS.js"],"only checker row-index correction");
  ck(M["prior_failure/ORIGINAL_CHECKER.js"]===O["source/WHITENING_CHECKS.js"]&&M["prior_failure/ORIGINAL_REQUEST.json"]===O["REQUEST.json"],"original failed source retained");
  ck(M["provenance/z_conversion.rs"]===sourceRust&&h.sha256(sourceRust)==="634634d71ec56da240fb89449705d6334cb3b78fa62a694969f6cc6872a450b1","original main Rust byte pin");
  const p=JSON.parse(M["FIXED_PLAN.json"]),x=JSON.parse(M["actual/RESULT.json"]),old=JSON.parse(M["prior_failure/RESULT.json"]),ex=JSON.parse(M["actual/EXECUTION.json"]),oldEx=JSON.parse(M["prior_failure/EXECUTION.json"]);
  ck(oldEx.entry_attempts===1&&ex.entry_attempts===1&&ex.prior_v1_entry_attempts===1&&oldEx.source.entry_attempts===0&&ex.source.entry_attempts===0,"one failed predecessor and one frozen successor");
  for(const [receipt,name]of [[oldEx,"prior_failure/RESULT.json"],[ex,"actual/RESULT.json"]])ck(receipt.result.bytes===h.utf8(M[name]).length&&receipt.result.sha256===h.sha256(M[name]),"original execution full result pin");
  ck(x.complete&&x.status==="all_fixed_checks_passed"&&x.first_unexpected_error===null&&p.cases.length===9&&x.cases.length===9,"fixed successor complete");
  ck(!old.complete&&old.cases.length===1&&old.first_unexpected_error.stage==="cancellation_original_counterexample:independent checker"&&old.actual_work.checker.assertions===52,"full original failure scope");
  ck(same(old.cases[0],x.cases[0]),"failed checker did not change first numerical result");
  for(const key of ["H","Rust_calls","Reader","model","owner_changes","old_fixture_calls"])ck(x.scope[key]===0,"no target execution "+key);
  ck(x.scope.existing_API_changed===false,"old API unchanged");
  let shadowRows=0,shadowComponents=0,residualRows=0,fallbackRows=0;
  for(let ci=0;ci<9;ci++){
   const c=p.cases[ci],r=x.cases[ci],profile=c.profile,n=profile.driver_dimension,bound=decode(profile.maximum_absolute_z),inputs=c.source.map(row=>row.map(decode)),L=profile.lower.map(row=>row.map(decode)),originalCoordinates=profile.coordinates==="OriginalIncrement";
   ck(r.name===c.name&&r.status===c.expected.status&&same(r.selected_q24,c.expected.raw),"fixed actual identity/outcome");
   ck(n>=1&&n<=32&&profile.utility_dimension>=1&&profile.utility_dimension<=8&&cmp(bound,z)>0n&&cmp(bound,rat(1n<<29n))<=0n,"original profile domain");
   inputs.flat().forEach(v=>ck(cmp(abs(v),bound)<=0n,"original source bound"));
   if(c.expected.status==="invalid_input"){
    ck(!originalCoordinates&&L[0][0].n===0n&&r.first_error.code==="SingularTransform"&&r.first_error.stage==="admission"&&r.shadow===null&&r.levels.length===0&&r.exact===null,"zero diagonal rejected before numerical solve");R.cases++;continue;
   }
   ck(r.first_error===null&&r.levels.length===c.expected.levels&&Boolean(r.exact)===c.expected.exact_fallback,"fixed refinement path");
   if(!originalCoordinates)for(let i=0;i<n;i++)for(let j=0;j<n;j++){ck(cmp(abs(L[i][j]),rat(1000000000000n))<=0n&&(j<=i||L[i][j].n===0n),"original triangular coefficient bound");if(i===j)ck(cmp(L[i][j],z)>0n,"positive original diagonal");}
   const truth=c.expected.exact.map(read);ck(inputs.length===1&&truth.length===n,"declared small fixed analytic truth");
   for(let j=0;j<n;j++){let lhs=originalCoordinates?truth[j]:z;if(!originalCoordinates)for(let i=j;i<n;i++)lhs=add(lhs,mul(truth[i],L[i][j]));eq(lhs,inputs[0][j],"analytic solution of original bit equation");}
   const shadow=r.shadow.rows[0],computed=c.source[0].map(numeric);shadowRows++;
   if(!originalCoordinates){computed.fill(0);let si=0;for(let j=n-1;j>=0;j--){let tail=0;for(let i=j+1;i<n;i++)tail+=computed[i]*numeric(profile.lower[i][j]);computed[j]=(numeric(c.source[0][j])-tail)/numeric(profile.lower[j][j]);const step=shadow.steps[si++];ck(step.j===j&&step.tail===numberWord(tail)&&step.value===numberWord(computed[j]),"actual fixed binary64 shadow operation");shadowComponents++;}}
   ck(same(shadow.words,computed.map(numberWord)),"actual shadow words");const sv=shadow.words.map(decode);shadow.values.forEach((v,j)=>saved(v,sv[j],"shadow exact dyadic values"));
   const inside=sv.every(v=>cmp(abs(v),bound)<=0n);ck(shadow.domain_pass===inside,"shadow domain semantics");
   if(inside){ck(same(shadow.q24_raw,sv.map(v=>String(rne(mul(v,rat(Q)))))),"legacy shadow RNE");sv.forEach((v,j)=>saved(shadow.quantization_errors[j],abs(sub(v,rat(BigInt(shadow.q24_raw[j]),Q))),"legacy quantization error only"));}
   else ck(shadow.q24_raw===null,"legacy outside has no raw");
   if(!originalCoordinates){
    residualRows++;const rs=r.residual[0],residual=[],b=new Array(n);
    for(let j=0;j<n;j++){let sum=z;for(let i=j;i<n;i++)sum=add(sum,mul(sv[i],L[i][j]));residual[j]=sub(inputs[0][j],sum);saved(rs.residual[j],residual[j],"exact residual from original words");}
    for(let j=n-1;j>=0;j--){let total=abs(residual[j]);for(let i=j+1;i<n;i++)total=add(total,mul(abs(L[i][j]),b[i]));b[j]=div(total,L[j][j]);saved(rs.absolute_solve_error_bound[j],b[j],"triangular error bound");
     ck(cmp(abs(sub(truth[j],sv[j])),b[j])<=0n,"actual solve error enclosed");pairs(rs.true_value_enclosure[j],[sub(sv[j],b[j]),add(sv[j],b[j])],"full true-coordinate interval");
     if(shadow.q24_raw){const boundError=add(b[j],abs(sub(sv[j],rat(BigInt(shadow.q24_raw[j]),Q))));saved(rs.legacy_total_error_bound[j],boundError,"solve plus quantization bound");ck(cmp(abs(sub(truth[j],rat(BigInt(shadow.q24_raw[j]),Q))),boundError)<=0n,"true error covered");}
    }
   }else ck(r.residual===null,"identity needs no triangular solve");
   let previous=null;
   for(let levelIndex=0;levelIndex<r.levels.length;levelIndex++){
    const level=r.levels[levelIndex],precision=[64,128][levelIndex],vals=new Array(n);ck(level.precision===precision,"fixed precision schedule");R.interval_levels++;
    for(let j=n-1;j>=0;j--){
     let lo=z,hi=z;R.component_steps++;
     for(let i=j+1;i<n;i++){const a=mul(L[i][j],vals[i][0]),b=mul(L[i][j],vals[i][1]);lo=grid(add(lo,grid(min(a,b),precision,false)),precision,false);hi=grid(add(hi,grid(max(a,b),precision,true)),precision,true);}
     const numeratorLo=grid(sub(inputs[0][j],hi),precision,false),numeratorHi=grid(sub(inputs[0][j],lo),precision,true);
     vals[j]=[grid(div(numeratorLo,L[j][j]),precision,false),grid(div(numeratorHi,L[j][j]),precision,true)];
     pairs(level.rows[0][j],vals[j],"every outward operation reproduced");
     ck(cmp(vals[j][0],truth[j])<=0n&&cmp(truth[j],vals[j][1])<=0n,"analytic truth inside actual interval");
     if(previous)ck(cmp(previous[j][0],vals[j][0])<=0n&&cmp(vals[j][1],previous[j][1])<=0n,"same-input nested refinement");
    }
    ck(same(level.decision,classification([vals],bound)),"full interval exact parity classification");previous=vals;
   }
   if(r.exact){ck(c.allow_exact_fallback&&r.levels.length===2,"fallback predeclared and two levels exhausted");const vals=new Array(n);fallbackRows++;
    for(let j=n-1;j>=0;j--){let sum=z;for(let i=j+1;i<n;i++)sum=add(sum,mul(vals[i],L[i][j]));vals[j]=div(sub(inputs[0][j],sum),L[j][j]);R.component_steps++;eq(vals[j],truth[j],"bounded exact rational fallback");
     pairs(r.exact.rows[0][j],[truth[j],truth[j]],"exact fallback singleton");}
    ck(same(r.exact.decision,classification([vals.map(v=>[v,v])],bound)),"exact fallback closed RNE cells");
   }
   if(originalCoordinates){const vals=inputs[0].map(v=>[v,v]);ck(same(r.original_point.rows,[vals.map(v=>v.map(pack))])&&same(r.original_point.decision,classification([vals],bound)),"original coordinates direct exact conversion");}
   if(r.selected_q24)truth.forEach((v,j)=>{const raw=BigInt(r.selected_q24[0][j]);ck(raw===rne(mul(v,rat(Q)))&&cmp(abs(sub(v,rat(raw,Q))),rat(1n,2n*Q))<=0n,"adopted true-coordinate exact RNE");});
   if(c.name.includes("half")){ck(r.levels.every(v=>v.decision.status==="ambiguous_quantization"),"every finite half boundary remains unresolved");if(!c.allow_exact_fallback)ck(r.exact===null&&r.selected_q24===null,"no implicit fallback permission");}
   R.cases++;
  }
  ck(R.cases===9&&R.interval_levels===13&&R.component_steps===33&&R.grid_roundings===148&&shadowRows===8&&shadowComponents===13&&residualRows===7&&fallbackRows===4,"independent structural work counts");
  const actualWork=x.actual_work.reference;for(const [key,value]of Object.entries(p.fixed_expected_work))if(key!=="expected_original_admission_rejections")ck(actualWork[key]===value,"frozen actual work "+key);
  ck(actualWork.first_error.code==="SingularTransform"&&x.actual_work.checker.assertions===395&&x.actual_work.checker.first_error===null,"expected rejection retained, no suppressed checker error");
  const arithmetic=x.actual_work.exact;ck(arithmetic.flow_calls===0&&arithmetic.exp_terms===0&&arithmetic.conditional_atoms===0&&arithmetic.first_error===null,"old flow not called");
  const witness=x.cases[0];saved(witness.residual[0].residual[1],rat(1n,1n<<54n),"hidden nonzero exact residual");
  ck(numeric("3fd5555555555555")*3===1&&same(witness.shadow.rows[0].q24_raw,["0","5592405"])&&same(witness.selected_q24,[["-341","5592405"]]),"original f64 residual-zero witness");
  R.predecessor_entries=1;R.successor_entries=1;R.reference_checker_assertions=395;R.f64_shadow_is_Rust_execution=false;R.general_finite_precision_completion_guaranteed=false;
  R.complete=true;
 }catch(e){R.first_error=String(e.message);}
 return R;
}
return {reviewWhitening};