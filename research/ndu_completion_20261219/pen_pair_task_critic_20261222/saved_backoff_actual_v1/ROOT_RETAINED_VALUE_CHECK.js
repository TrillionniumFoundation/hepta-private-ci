function retainedBackoffCheck(result,family,selection){
  const need=(ok,s)=>{if(!ok)throw Error(s);};
  const R=x=>{need(x&&/^-?[0-9]+$/.test(x.numerator)&&/^[1-9][0-9]*$/.test(x.denominator),"rational record");return{n:BigInt(x.numerator),d:BigInt(x.denominator)};};
  const cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
  const sub=(a,b)=>({n:a.n*b.d-b.n*a.d,d:a.d*b.d});
  const zero={n:0n,d:1n};
  function word(s){
    need(typeof s==="string"&&/^[0-9a-f]{16}$/.test(s),"exact F64 word");
    const bits=BigInt("0x"+s.match(/../g).reverse().join(""));
    const sign=(bits>>63n)?-1n:1n,e=Number((bits>>52n)&2047n),fraction=bits&((1n<<52n)-1n);
    need(e!==2047,"finite saved score");
    const m=e===0?fraction:fraction+(1n<<52n),power=e===0?-1074:e-1023-52;
    return power>=0?{n:sign*m*(1n<<BigInt(power)),d:1n}:{n:sign*m,d:1n<<BigInt(-power)};
  }
  const cal=result.consumer.calibration,summary=[];
  need(family.rules.length===16&&cal.rules.length===16&&cal.score_records.length===128,"fixed finite records");
  need(result.execution_passed===true&&result.original_H_exit_code===1&&result.original_quality_passed===false,"distinct execution and original quality");
  need(result.consumer.test===null&&result.consumer_work.test_gate_calls===0&&result.consumer_work.inputs.test_rows===0,"no test execution");
  let scoreWords=0,choices=0,vertices=0,errorSigns=0;
  const decoded=cal.score_records.map((r,i)=>{
    need(r.pair===i&&r.score_words.length===3,"ordered original score records");
    const a=r.score_words.map(s=>{scoreWords++;return word(s);});
    let j=0;for(let k=1;k<3;k++)if(cmp(a[k],a[j])<0)j=k;
    need(j===r.selected,"lowest-index original argmin");
    return {a,j};
  });
  for(let i=0;i<16;i++){
    const row=cal.rules[i],gate=row.gate,counts=[0,0,0];
    need(row.rule_id===i&&row.choices.length===128&&gate.contexts===128,"rule dimensions");
    for(let j=0;j<128;j++){
      const {a,j:best}=decoded[j];let want=2;
      if(best!==2){const t=family.thresholds[family.rules[i][best]];
        if(t!==null&&cmp(sub(a[2],a[best]),R(t))>=0)want=best;}
      need(row.choices[j]===want,"exact dyadic threshold choice");counts[want]++;choices++;
    }
    need(gate.moment_vertices.length===128&&gate.per_output_error_support.length===2,"finite support sizes");
    let low=null,high=null;
    for(const pair of gate.moment_vertices){
      need(pair.length===2,"moment interval");const l=R(pair[0]),u=R(pair[1]);
      need(cmp(l,u)<=0,"ordered moment endpoints");
      if(low===null||cmp(l,low)>0)low=l;if(high===null||cmp(u,high)>0)high=u;vertices++;
    }
    need(cmp(low,R(gate.worst_moment_delta_lower))===0&&cmp(high,R(gate.worst_moment_delta_upper))===0,"exact maximum endpoints");
    const strict=cmp(high,zero)<0;
    const errors=gate.per_output_error_support.every(x=>{errorSigns++;return cmp(R(x),zero)<=0;});
    need(gate.strict_moment_improvement===strict&&gate.errors_nonincrease===errors,"objective/error separation");
    need(gate.quality_passed===(strict&&errors),"joint quality gate");
    if(strict){need(gate.moment_status==="certified_strict","strict status");const lower=R(gate.same_mu_CE_gain_lower);need(cmp(lower,{n:-high.n,d:high.d*5n})===0,"CE lower bound identity");}
    else need(cmp(low,zero)>=0&&gate.moment_status==="strict_improvement_ruled_out","nonimprovement status");
    summary.push({rule:i,counts,strict_moment_improvement:strict,errors_nonincrease:errors,quality_passed:gate.quality_passed});
  }
  need(summary.every(x=>!x.quality_passed)&&selection.decision.certified_improvement===false&&selection.decision.rule_id===15&&selection.decision.feasible_rules.length===0,"honest baseline fallback");
  return {schema:"hepta.root.retained-backoff-arithmetic-review.v1",passed:true,score_words:scoreWords,choices,vertices,error_support_signs_checked:errorSigns,rules:summary,selected_rule:15,test_shards_read:0,regenerated_original_scores:0,new_model_calls:0,new_fit_calls:0,new_exp_log_calls:0,scope:"Exact arithmetic on retained score words, returned moment vertices and error supports; does not independently regenerate saved teacher logits or score production."};
}
