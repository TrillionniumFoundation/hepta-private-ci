function qualifyFixedOrderEarlyExit(input) {
  "use strict";
  const need=(x,c)=>{if(!x)throw new Error(c);};
  const D=128,K=12,QMAX=1n<<24n,DMAX=1n<<57n;
  const integer=(x)=>{need(typeof x==="string"&&/^-?(0|[1-9][0-9]*)$/.test(x),"DECIMAL");return BigInt(x);};
  need(input.schema==="pft.gate-fixed-order-early-exit-input.v1"&&input.dimension===D,"INPUT");
  need(input.body_sha256==="61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744"&&input.rule_sha256==="4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01","FIXED_RULE");
  need(input.center_order==="ascending-original"&&input.coordinate_order==="ascending-original","FIXED_ORDER");
  need(input.centers.length===K&&input.radii_squared.length===K&&input.rows.length===140,"SHAPES");
  const validQ=q=>q.length===D&&q.every(x=>-QMAX<=x&&x<=QMAX);
  const centers=input.centers.map(row=>row.map(integer)),radii=input.radii_squared.map(integer);
  need(centers.every(validQ)&&radii.every(r=>0n<=r&&r<=(1n<<55n)),"BODY_DOMAIN");
  const counts={queries:0,prior_quantized_words_reused:0,new_f32_words_inspected:0,new_q16_words:0,invalid_queries:0,balls_visited:0,coordinate_steps:0,subtracts:0,squares:0,adds:0,radius_comparisons:0,complete_ball_distances:0,early_rejected_balls:0,first_hit_shortcuts:0,recorded_reference_comparisons:0,full_distance_baseline_reexecuted:0,model_calls:0,gate_body_constructions:0,radius_tuning:0};
  const quantize=w=>{
    counts.new_f32_words_inspected++;
    need(Number.isInteger(w)&&0<=w&&w<=0xffffffff,"U32");
    const m=w&0x7fffffff;
    if(m>0x43800000)return null;
    const exponent=m>>>23,fraction=m&0x7fffff;
    const units=exponent===0?BigInt(fraction):BigInt(0x800000+fraction)<<BigInt(exponent-1);
    const denominator=1n<<133n;
    let q=units/denominator,r=units%denominator;
    if(2n*r>denominator||(2n*r===denominator&&(q&1n)===1n))q++;
    if(w>>>31)q=-q;
    need(-QMAX<=q&&q<=QMAX,"Q16_BOUND");
    counts.new_q16_words++;
    return q;
  };
  const records=[];
  for(let n=0;n<input.rows.length;n++){
    const row=input.rows[n];
    const cohort=n<12?"teacher":n<76?"old_protection":"exposed_retention64";
    need(row.cohort===cohort&&row.expected_route===(n<12?1:0),"COHORT_BINDING");
    need(typeof row.id==="string"&&row.recorded_full_distances.length===K,"ROW");
    const prior=row.recorded_full_distances.map(integer);
    need(prior.every(d=>0n<=d&&d<=DMAX),"REFERENCE_BOUND");
    const expected=prior.some((d,i)=>d<=radii[i])?1:0;
    need(expected===row.expected_route,"REFERENCE_ROUTE");
    let q,invalid=false;
    if(n<76){
      need(Array.isArray(row.quantized)&&row.raw_u32_le_words===undefined,"OLD_Q_ONLY");
      q=row.quantized.map(integer);need(validQ(q),"OLD_Q_DOMAIN");
      counts.prior_quantized_words_reused+=D;
    }else{
      need(Array.isArray(row.raw_u32_le_words)&&row.raw_u32_le_words.length===D&&row.quantized===undefined,"NEW_RAW_ONLY");
      q=[];
      for(const word of row.raw_u32_le_words){const x=quantize(word);if(x===null){invalid=true;break;}q.push(x);}
      if(!invalid)need(validQ(q),"NEW_Q_DOMAIN");
    }
    counts.queries++;
    const balls=[];let route=0;
    if(invalid){counts.invalid_queries++;}
    else for(let j=0;j<K;j++){
      let partial=0n,steps=0;
      counts.balls_visited++;
      for(let k=0;k<D;k++){
        const difference=q[k]-centers[j][k];
        need(-(1n<<25n)<=difference&&difference<=(1n<<25n),"DIFFERENCE_BOUND");
        partial+=difference*difference;
        counts.coordinate_steps++;counts.subtracts++;counts.squares++;counts.adds++;
        steps++;counts.radius_comparisons++;
        need(0n<=partial&&partial<=DMAX,"PARTIAL_BOUND");
        if(partial>radii[j])break;
      }
      const hit=steps===D&&partial<=radii[j];
      need(partial<=prior[j],"PARTIAL_LE_RECORDED_FULL");
      if(steps===D){counts.complete_ball_distances++;need(partial===prior[j],"EXACT_COMPLETE_DISTANCE");}
      else {counts.early_rejected_balls++;need(partial>radii[j]&&prior[j]>radii[j],"STRICT_EARLY_REJECT");}
      counts.recorded_reference_comparisons++;
      balls.push({center:j,steps,partial_squared_distance:partial.toString(),recorded_full_squared_distance:prior[j].toString(),radius_squared:radii[j].toString(),hit,early_reject:steps<D});
      if(hit){route=1;if(j<K-1)counts.first_hit_shortcuts++;break;}
    }
    need(route===row.expected_route,"ROUTE_MISMATCH");
    records.push({id:row.id,cohort,route,invalid,balls,coordinate_steps:balls.reduce((s,b)=>s+b.steps,0)});
  }
  need(counts.queries===140&&counts.invalid_queries===0&&counts.prior_quantized_words_reused===9728&&counts.new_q16_words===8192,"COMPLETE_COVERAGE");
  const cohorts=["teacher","old_protection","exposed_retention64"].map(cohort=>{
    const rows=records.filter(r=>r.cohort===cohort);
    return{cohort,queries:rows.length,candidate_routes:rows.filter(r=>r.route===1).length,parent_routes:rows.filter(r=>r.route===0).length,coordinate_steps:rows.reduce((s,r)=>s+r.coordinate_steps,0),full_12_by_128_reference_steps:rows.length*K*D};
  });
  const reference=140*K*D;
  return{schema:"pft.gate-fixed-order-early-exit-result.v1",completed:true,all_routes_equal_saved_reference:true,body_sha256:input.body_sha256,rule_sha256:input.rule_sha256,work:counts,cohorts,structural_comparison:{full_scan_reference_coordinate_steps:reference,early_exit_coordinate_steps:counts.coordinate_steps,saved_coordinate_steps:reference-counts.coordinate_steps,full_scan_reference_distance_arithmetic:3*reference,early_exit_distance_arithmetic:counts.subtracts+counts.squares+counts.adds,early_exit_radius_comparisons:counts.radius_comparisons,full_scan_reference_radius_comparisons:140*K,reference_work_not_reexecuted:true,elapsed_speedup_claim:false},records,scope:"One new exact route query per saved point. Previously exposed inputs only. No new model/native/F32 logits, no re-fit, no radius or order change. Extra early-exit comparisons and all qualification checks are real work; structural counts are not time or hardware instructions."};
}