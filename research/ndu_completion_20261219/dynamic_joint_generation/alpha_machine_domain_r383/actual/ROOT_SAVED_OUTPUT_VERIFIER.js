function verifyGeometry13(spec, lines, owner, freeze, files) {
  let checks=0, steps=0; const cases=[];
  function ok(test,label){checks++;if(!test)throw Error(label);}
  const canon=x=>JSON.stringify(x,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
  const same=(a,b)=>canon(a)===canon(b);
  const abs=x=>x<0n?-x:x;
  function rat(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=abs(n),b=d;while(b){const t=a%b;a=b;b=t;}return[n/(a||1n),d/(a||1n)];}
  const R=o=>rat(o.numerator,o.denominator), J=q=>({numerator:String(q[0]),denominator:String(q[1])});
  const cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
  const add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const half=a=>rat(a[0],2n*a[1]), zero=rat(0n), one=rat(1n), ONE=0x3ff0000000000000n;
  function value(w){const e=Number(w>>52n),f=w&((1n<<52n)-1n),n=e===0?f:(1n<<52n)+f,s=e===0?-1074:e-1075;return s<0?rat(n,1n<<BigInt(-s)):rat(n<<BigInt(s));}
  function region(w){const v=value(w),even=(w&1n)===0n;return[w===0n?zero:half(add(value(w-1n),v)),w===ONE?one:half(add(v,value(w+1n))),w===0n||even,w===ONE||even];}
  function meet(a,b){const l=cmp(a[0],b[0]),u=cmp(a[1],b[1]);const c=[l>=0?a[0]:b[0],u<=0?a[1]:b[1],l===0?a[2]&&b[2]:l>0?a[2]:b[2],u===0?a[3]&&b[3]:u<0?a[3]:b[3]];return cmp(c[0],c[1])>0||(cmp(c[0],c[1])===0&&!(c[2]&&c[3]))?null:c;}
  const cellJSON=c=>({lower:J(c[0]),upper:J(c[1]),lower_closed:c[2],upper_closed:c[3]});
  const contains=(c,x)=>(cmp(x,c[0])>0||(cmp(x,c[0])===0&&c[2]))&&(cmp(x,c[1])<0||(cmp(x,c[1])===0&&c[3]));
  function pair(a,b){const ra=region(a),rb=region(b);return meet(ra,[sub(one,rb[1]),sub(one,rb[0]),rb[3],rb[2]]);}
  ok(lines.length===15,"complete 15 records");
  const menu=[...spec.normal_cases,...spec.incompatible_pairs,...spec.refusals],start=lines[0],end=lines[14];
  ok(menu.length===13&&same(start.order,menu.map(x=>x.id)),"frozen case order");
  ok(owner.owner_id===freeze.owner_id&&owner.exit_code===0&&owner.status==="PASS","one original owner");
  ok(owner.child_launch_attempts===1&&owner.terminal_observed&&owner.streams_closed_after_terminal&&!owner.timed_out,"terminal streams");
  ok(same(owner.source_before,owner.source_after)&&owner.source_identity_equal,"owner source metadata equal");
  ok(same(owner.interpreter_before,owner.interpreter_after),"interpreter identity");
  ok(owner.interpreter_before.sha256===freeze.interpreter.sha256&&owner.interpreter_before.bytes===freeze.interpreter.bytes,"frozen interpreter");
  for(const f of files){const p=owner.source_before[f.name];ok(!!p&&p.bytes===f.bytes&&p.sha256===f.sha256,"source "+f.name);}
  for(const field of ["source_integrity_errors","retention_errors","cleanup_errors"])ok(owner[field].length===0,field);
  ok(owner.first_error===null&&owner.worker_summary_accepted&&same(owner.worker_summary,end),"whole worker summary");
  ok(same(start.source_before,end.source_before)&&same(end.source_before,end.source_after),"worker source metadata equal");
  for(let i=0;i<15;i++)ok(lines[i].stream_index===i,"JSONL sequence");
  for(let i=0;i<13;i++){
    const c=lines[i+1],s=menu[i],before=checks,j=c.journal;
    ok(c.id===s.id&&c.status==="PASS"&&c.first_error===null&&same(c.spec,s),"case identity "+s.id);
    ok(c.predicates_after>c.predicates_before,"worker case predicates");
    if(i<8){
      const x=R(s.input),ys=[x,sub(one,x)],words=[];
      ok(c.category==="normal"&&j.rounds.length===2&&j.rounds_started===2&&j.rounds_completed===2,"two complete rounds");
      let caseSteps=0;
      for(let t=0;t<2;t++){
        const r=j.rounds[t],y=ys[t];let lo=0n,hi=ONE;
        ok(same(r.input,J(y))&&r.status==="COMPLETE","round input and completion");
        ok(r.steps.length>0&&r.steps.length<=62,"binary bound");
        for(const z of r.steps){
          ok(lo<hi&&BigInt(z.low_word)===lo&&BigInt(z.high_word)===hi,"complete recorded search prefix");
          const m=(lo+hi+1n)/2n,v=value(m),le=cmp(v,y)<=0;
          ok(BigInt(z.middle_word)===m,"integer search middle");
          ok(same(z.middle_value,J(v)),"exact middle significand");
          ok(z.middle_not_above_input===le,"exact comparison");
          if(le)lo=m;else hi=m-1n;
        }
        ok(lo===hi&&cmp(value(lo),y)<=0,"terminal floor");
        ok(lo===ONE||cmp(value(lo+1n),y)>0,"neighbor above");
        const w=BigInt(r.chosen_word),v=value(lo);let want=lo,relation="EXACT_WORD";
        if(cmp(v,y)!==0){const d0=sub(y,v),d1=sub(value(lo+1n),y),dc=cmp(d0,d1);
          relation=dc<0?"BELOW_MIDPOINT":dc>0?"ABOVE_MIDPOINT":"TIE_TO_EVEN";
          want=dc<0?lo:dc>0?lo+1n:(lo&1n)===0n?lo:lo+1n;
        }
        ok(w===want&&r.chosen_hex===w.toString(16).padStart(16,"0")&&r.relation===relation,"independent nearest neighbor with ties to even");
        ok(contains(region(w),y),"selected word rounding interval");
        const ref=c.reference.rounds[t];
        ok(ref.prefix_complete&&ref.selected_hex===r.chosen_hex&&ref.relation===relation&&ref.steps===r.steps.length,"independent worker record");
        caseSteps+=r.steps.length;words.push(w);
      }
      const out=c.result,flags=[cmp(x,zero)===0,cmp(x,one)===0];
      ok(out.first_word_hex===s.first_word_hex&&out.second_word_hex===s.second_word_hex,"frozen two words");
      ok(words[0]===BigInt("0x"+out.first_word_hex)&&words[1]===BigInt("0x"+out.second_word_hex),"output joined to recorded rounds");
      ok(same(out.first_word_value,J(value(words[0])))&&same(out.second_word_value,J(value(words[1]))),"returned word exact values");
      ok(same(out.exact_zero_flags,flags)&&same(flags,s.exact_zero_flags),"exact structural zero independent of rounded zero");
      let cell=pair(words[0],words[1]);ok(cell!==null,"pair intersection");
      cell=flags[0]?[zero,zero,true,true]:flags[1]?[one,one,true,true]:meet(cell,[zero,one,false,false]);
      ok(cell!==null&&same(cellJSON(cell),s.cell)&&same(out.cell,cellJSON(cell)),"exact open and closed cell");
      const rep=cmp(cell[0],cell[1])===0?cell[0]:half(add(cell[0],cell[1]));
      ok(same(out.representative,J(rep))&&contains(cell,x)&&contains(cell,rep),"original and representative membership");
      if(s.exact_word_sum)ok(same(J(add(value(words[0]),value(words[1]))),s.exact_word_sum)&&cmp(add(value(words[0]),value(words[1])),one)!==0,"independent rounding sum differs from one");
      ok(j.status==="COMPLETE_GEOMETRY_ONLY"&&j.first_error===null&&j.word_bisection_steps===caseSteps,"journal round total");
      ok(c.reference.word_bisection_steps===caseSteps&&!c.reference.runtime_conversion_qualified,"reference scope and steps");
      ok(out.original_logit_absolute_limit===32&&out.status==="EXACT_RNE_GEOMETRY_ONLY"&&out.runtime_RNE_and_determinism_contract_required,"unchanged target and conditional runtime");
      for(const k of ["actual_numerical_admission_established","original_model_evaluated","resource_readiness_established","strict_risk_H_value_established"])ok(out[k]===false,k);
      steps+=caseSteps;
    }else if(i===8){
      ok(c.category==="incompatible"&&c.result===null&&c.journal===null,"incompatible pair result");
      ok(pair(BigInt("0x"+s.first_word_hex),BigInt("0x"+s.second_word_hex))===null,"independent empty pair intersection");
      ok(c.boundary_journal.call_started&&c.boundary_journal.call_returned,"incompatible boundary retained");
    }else{
      ok(c.category==="refusal"&&c.result===null&&c.reference===null,"refusal category");
      ok(c.observed_refusal.type===s.error_type&&c.observed_refusal.message===s.error_message,"frozen exact refusal");
      ok(same(j.first_error,c.observed_refusal)&&j.status==="FAILED","first error retained");
      ok(j.rounds.length===0&&j.rounds_started===0&&j.rounds_completed===0&&j.word_bisection_steps===0,"no rounding after invalid input");
    }
    if(j)for(const k of ["H_calls","model_calls","risk_calls","float_log_softmax_calls"])ok(j[k]===0,k);
    cases.push({id:s.id,checks:checks-before,status:"PASS"});
  }
  ok(end.status==="QUALIFIED_FIXED13_GEOMETRY"&&end.first_error===null,"summary");
  for(const k of ["case_failures","integrity_errors"])ok(end[k].length===0,k);
  for(const [k,v] of Object.entries({cases_completed:13,cases_started:13,candidate_calls_started:13,candidate_returned:9,candidate_refusals_observed:4,normal_completed:8,incompatible_completed:1,refusals_completed:4,total_candidate_rounds:16,worker_predicates:8248,module_loads_started:2,module_loads_completed:2,records_before_summary:14}))ok(end[k]===v,"summary "+k);
  ok(steps===986&&steps<=992&&end.total_candidate_bisection_steps===steps,"actual steps not worst case cap");
  for(const k of ["H_calls","model_calls","provider_calls","risk_calls"])ok(end[k]===0,k);
  for(const k of ["Torch_log_softmax_admission_qualified","original_science_replayed","runtime_fraction_float_semantics_qualified"])ok(end[k]===false,k);
  return {schema:"root-alpha-geometry13-saved-result-review-v1",status:"PASS",root_checks:checks,cases,
    actual_bisection_steps:steps,actual_rounds:16,worker_predicates:8248,
    candidate_reexecutions:0,risk_H_model_provider_calls:0,
    method:"Saved JSONL only; BigInt rational significands, every recorded search prefix, nearest-neighbor distances and tie parity, independent pair and structural-zero intersection.",
    scope:"13 fixed cases; conditional exact RNE geometry. No runtime Fraction-to-float, Torch admission, numerical target value or full model optimality qualification."};
}
