"use strict";
// Twelve fixed synthetic cases. These are not the seven real saved policy columns.
function runSevenLPQualification(){
  const names=["Q01_complementary_columns","Q02_only_baseline_feasible","Q03_P_gain_not_strict_C_gain",
    "Q04_infeasible_primal_certificate","Q05_wrong_dual_certificate","Q06_singular_basis",
    "Q07_mean_pixel_better_robust_vertex_worse","Q08_wrong_ID","Q09_wrong_column_order",
    "Q10_nonfinite_saved_moment","Q11_normalized_rounding_hides_raw_MAC","Q12_partial_budget_failure"];
  const expected=["return","return","return","return","return","singular_basis","return","actual_ID_order","column_order","nonfinite_input_word","return","integer_ops_cap"];
  const rows=[],registry=[],fixture={packets:0,word_fields:0,id_fields:0,hash_input_bytes:0,hand_integer_ops:0};
  function need(v,m){if(!v)throw Error("oracle:"+m);}
  function eqFraction(a,n,d=1){need(a[0]===String(n)&&a[1]===String(d),"rational");}
  function toy(C,hard){const A=hard.map(r=>r.map(BigInt));for(let j=0;j<6;j++)A.push(Array.from({length:6},(_,k)=>j===k?-1n:0n));A.push(Array(6).fill(1n));
    return {scope:"synthetic_exact_matrix",population:1,contexts:1,unit_exponent:0,C:C.map(BigInt),A,b:[0n,0n,0n,0n,0n,0n,0n,0n,0n,0n,1n],raw:[hard[3].map(BigInt)],moments:[C.map(BigInt)]};}
  const zero=()=>[0,0,0,0,0,0];
  const complementary=()=>toy([10,9,9,10,10,10,10],[[-1,-1,0,0,0,0],zero(),[1,-1,0,0,0,0],[-1,1,0,0,0,0]]);
  function compact(v){return {optimality:v.optimality,primal_verified:v.primal_verified,dual_verified:v.dual_verified,dual_error:v.dual_error,
    weights_numerators:v.weights_numerators,weights_denominator:v.weights_denominator,primary_objective:v.primary_objective,
    primary_delta:v.primary_delta,lower_bound:v.lower_bound,primal_dual_gap:v.primal_dual_gap,strict_uniform_gain:v.strict_uniform_gain,
    strict_same_mu_root_gain:v.strict_same_mu_root_gain,no_uniform_improvement:v.no_uniform_improvement,nonbaseline_feasibility:v.nonbaseline_feasibility,
    saved_four_metrics_and_raw_MAC_feasible:v.saved_four_metrics_and_raw_MAC_feasible,saved_recovery_candidate:v.saved_recovery_candidate,
    first_primal_violation:v.first_primal_violation,group_max:v.group_max,raw_MAC_check:v.raw_MAC_check,
    same_mu_max_moment_ratio:v.same_mu_max_moment_ratio,only_baseline_feasible_one_row_certificate:v.only_baseline_feasible_one_row_certificate};}
  function word(x){const v=new DataView(new ArrayBuffer(8));v.setFloat64(0,x,false);return v.getBigUint64(0,false).toString(16).padStart(16,"0");}
  function packet(mode){
    fixture.packets++;fixture.word_fields+=55650;fixture.id_fields+=11130;
    need(fixture.packets<=5&&fixture.word_fields<=278250&&fixture.id_fields<=55650,"fixture_cap");
    const ids=Array.from({length:1078},(_,i)=>i+1),cids=ids.slice(0,512),columns=[];
    for(let a=0;a<7;a++){
      const metrics=[],raw=[];
      for(let i=0;i<1078;i++){
        let pixel=0.5;if(mode==="robust"&&a===1&&i<512)pixel=i===0?0.75:0.5-1/1024;
        metrics.push(word(a===1?0.5:1),word(-0.5),word(pixel),mode==="raw_collision"?"3fe0000000000005":word(0.5));
        raw.push(mode==="raw_collision"?(a===1?"40c1940000000006":"40c1940000000005"):word(9000));
      }
      columns.push({name:SEVEN_COLUMN_NAMES[a],provenance:{kind:"synthetic",column:a},
        P:{id:ids.slice(),metrics_words:metrics,raw_MAC_words:raw},
        C:{id:cids.slice(),metrics_words:metrics.slice(0,512*4),raw_MAC_words:raw.slice(0,512)}});
    }
    const object={schema:"hepta.seven-fixed-columns.word-packet.v1",source:{mode:"synthetic_qualification",kernel:"predeclared_power_of_two_values",dispatcher:null},columns};
    return {object,expected:{mode:"synthetic_qualification",source:object.source,P_ids:ids,C_ids:cids,columns:columns.map(c=>({name:c.name,provenance:c.provenance}))}};
  }
  function seal(p){const t=JSON.stringify(p.object);fixture.hash_input_bytes+=utf8(t).length;need(fixture.hash_input_bytes<=5*2097152,"fixture_hash_cap");p.expected.payload_sha256=sha256(utf8(t));return [t,p.expected];}
  const cases=[
    w=>{const r=solveSevenSavedProblem(complementary(),w),v=r.verified;need(v.optimality==="exact_saved_catalog_optimum"&&v.strict_uniform_gain&&v.strict_same_mu_root_gain,"complement_optimal");eqFraction(v.primary_objective,9);
      need(w.mul(w.ck(BigInt(v.weights_numerators[1])),2n)===BigInt(v.weights_denominator)&&w.mul(w.ck(BigInt(v.weights_numerators[2])),2n)===BigInt(v.weights_denominator),"half_weights");return {proposal_status:r.proposal.status,verified:compact(v)};},
    w=>{const p=toy([10,5,5,5,5,5,5],[[-5,-5,-5,-5,-5,-5],zero(),[1,1,1,1,1,1],zero()]),r=solveSevenSavedProblem(p,w),v=r.verified;
      need(v.optimality==="exact_saved_catalog_optimum"&&v.no_uniform_improvement&&v.only_baseline_feasible_one_row_certificate.row===2,"baseline_only");eqFraction(v.primary_objective,10);return compact(v);},
    w=>{const p=toy([10,9,10,10,10,10,10],[zero(),zero(),zero(),zero()]);p.population=2;p.moments=[[5n,5n,5n,5n,5n,5n,5n]];
      const v=solveSevenSavedProblem(p,w).verified;need(v.strict_uniform_gain&&!v.strict_same_mu_root_gain&&v.optimality==="exact_saved_catalog_optimum","P_C_separation");eqFraction(v.primary_objective,9,2);return compact(v);},
    w=>{const v=verifySevenCertificate(complementary(),{basis:[4,5,6,7,8,9],D:1n,N:[1n,0n,0n,0n,0n,0n],M:Array(6).fill(0n)},w);
      need(!v.primal_verified&&v.first_primal_violation.row===2&&v.optimality==="candidate_rejected","primal_rejection");return compact(v);},
    w=>{const p=complementary(),c=recoverSevenBasis(p,[2,10,6,7,8,9],w);c.M[0]=w.add(c.M[0],1n);const v=verifySevenCertificate(p,c,w);
      need(v.primal_verified&&!v.dual_verified&&v.optimality==="feasible_only","wrong_dual_not_optimum");return compact(v);},
    w=>recoverSevenBasis(toy([10,9,10,10,10,10,10],[zero(),zero(),zero(),zero()]),[0,1,2,3,4,5],w),
    w=>{const p=packet("robust"),[t,e]=seal(p),a=admitSevenCatalog(t,e,w),b=[2054,2049,2050,2051,2052,2053],v=verifySevenCertificate(a.problem,recoverSevenBasis(a.problem,b,w),w);
      need(!v.primal_verified&&v.first_primal_violation.row===1024,"full_robust_violation");eqFraction(v.group_max[2].value,767,268435456);
      return {uniform_pixel_delta:["-255","524288"],verified:compact(v),normalization_residuals:a.admission.normalization_residuals};},
    w=>{const p=packet("plain");p.object.columns[0].C.id[0]=999999;return admitSevenCatalog(...seal(p),w);},
    w=>{const p=packet("plain");p.object.columns[0].name="mean600";return admitSevenCatalog(...seal(p),w);},
    w=>{const p=packet("plain");p.object.columns[0].P.metrics_words[0]="7ff0000000000000";return admitSevenCatalog(...seal(p),w);},
    w=>{const p=packet("raw_collision"),[t,e]=seal(p);
      const decoded=p.object.columns.map(col=>{const out={name:col.name};for(const domain of ["P","C"]){
        const table=col[domain],N=table.id.length,buffers={id:new Uint8Array(N*8),metrics:new Uint8Array(N*32),macs:new Uint8Array(N*8)};
        const ids=new DataView(buffers.id.buffer);table.id.forEach((v,i)=>ids.setBigInt64(i*8,BigInt(v),true));
        for(const [key,words] of [["metrics",table.metrics_words],["macs",table.raw_MAC_words]]){const v=new DataView(buffers[key].buffer);words.forEach((x,i)=>v.setBigUint64(8*i,BigInt("0x"+x),true));}
        out[domain]=buffers;
      }return out;});
      const packed=packSevenDecodedTables(decoded,e);fixture.adapter_payload_bytes=534240;fixture.adapter_word_writes=66780;fixture.adapter_work=packed.work;
      need(packed.text===t&&packed.sha256===e.payload_sha256,"raw_packet_roundtrip");
      const a=admitSevenCatalog(packed.text,e,w),v=solveSevenSavedProblem(a.problem,w).verified;
      fixture.hand_integer_ops+=12;need(9*1125<2*5120&&2*5120<11*1125&&9*1125<2*6144&&2*6144<11*1125,"RN_even_collision_hand_interval");
      need(v.optimality==="exact_saved_catalog_optimum"&&v.strict_uniform_gain&&!v.raw_MAC_check.passed&&!v.saved_recovery_candidate,"raw_gate_separate");
      eqFraction(v.raw_MAC_check.value,1,549755813888);eqFraction(v.group_max[3].value,0);
      return {same_normalized_word:"3fe0000000000005",baseline_raw_word:"40c1940000000005",candidate_raw_word:"40c1940000000006",verified:compact(v),normalization_residuals:a.admission.normalization_residuals};},
    w=>recoverSevenBasis(complementary(),[4,5,6,7,8,9],w)
  ];
  let first_error=null;
  for(let i=0;i<cases.length;i++){
    const w=makeSevenLPWork(i===11?{integer_ops:0}:{});registry.push(w.state);
    const row={name:names[i],expected:expected[i],observed:null,passed:false,value:null,error:null,work:w.state};rows.push(row);
    try{row.value=cases[i](w);row.observed="return";row.passed=expected[i]==="return";}
    catch(e){row.observed=e?.code||e?.message||e?.name||"Error";row.error={code:row.observed,message:String(e?.message||e)};row.passed=row.observed===expected[i];}
    if(!row.passed){first_error={case:names[i],observed:row.observed};break;}
  }
  for(let i=rows.length;i<names.length;i++)rows.push({name:names[i],expected:expected[i],observed:"not_run",passed:false});
  const totals={};for(const r of registry)for(const[k,v]of Object.entries(r.counts))totals[k]=(totals[k]||0)+v;
  const result={schema:"hepta.seven-fixed-columns.LP-qualification.v1",scope:"synthetic finite tests only; no real seven-column result",
    passed:first_error===null&&rows.length===12,first_error,expected_cases:12,expected_normal_returns:7,expected_designated_rejections:5,
    completed:rows.filter(x=>x.observed!=="not_run").length,normal_returns:rows.filter(x=>x.observed==="return").length,
    designated_rejections:rows.filter(x=>x.passed&&x.observed!=="return").length,fixture_work:fixture,all_work_instances:registry.length,totals,cases:rows,
    new_model:0,new_AD:0,new_exp:0,new_log:0,new_training:0,new_H:0};
  const text=JSON.stringify(result)+"\n";if(utf8(text).length>2097152)throw Error("qualification_output_cap");
  return {result,text};
}
