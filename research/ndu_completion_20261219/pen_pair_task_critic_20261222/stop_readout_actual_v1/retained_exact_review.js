function retainedStopReview(result, fit, cal, selection, oldRows, labels, headBytes, riskBytes, expected, codec) {
  const need=(v,s)=>{if(!v)throw Error(s);};
  function gcd(a,b){a=a<0n?-a:a;while(b){const r=a%b;a=b;b=r;}return a;}
  function Q(n,d=1n){n=BigInt(n);d=BigInt(d);need(d!==0n,"nonzero rational denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};}
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d), mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const div=(a,b)=>Q(a.n*b.d,a.d*b.n), neg=a=>Q(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b)), cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
  const R=x=>Q(x.numerator,x.denominator), out=a=>({numerator:String(a.n),denominator:String(a.d)});
  const eq=(a,b,s)=>need(cmp(a,R(b))===0,s), Z=Q(0), O=Q(1);
  let wordChecks=0, argmaxChecks=0, gateChecks=0, vertexChecks=0, errorChecks=0;
  function fromBits(bits,width) {
    bits=BigInt(bits);const f=width===32?23n:52n,eBits=width===32?8n:11n,bias=width===32?127:1023;
    const max=(1n<<eBits)-1n,ex=Number((bits>>f)&max),frac=bits&((1n<<f)-1n);
    need(BigInt(ex)!==max,"finite saved word");const sign=(bits>>(f+eBits))===0n?1n:-1n;
    const mant=ex===0?frac:frac+(1n<<f), power=ex===0?1-bias-Number(f):ex-bias-Number(f);
    wordChecks++;return power>=0?Q(sign*mant*(1n<<BigInt(power))):Q(sign*mant,1n<<BigInt(-power));
  }
  function word(s){need(typeof s==="string"&&/^[0-9a-f]{16}$/.test(s),"canonical F64 word");return fromBits(BigInt("0x"+s.match(/../g).reverse().join("")),64);}
  function top(values){let k=0;for(let j=1;j<values.length;j++)if(cmp(values[j],values[k])>0)k=j;argmaxChecks++;return k;}
  function classes(records,digits) {
    need(records.length===digits*3,"head record count");const rows=Array.from({length:digits},()=>[null,null,null]);
    records.forEach((r,i)=>{need(r.digit===Math.floor(i/3)&&r.stop===[4,6,8][i%3]&&r.score_words.length===10,"head record order");
      const cl=top(r.score_words.map(word));need(cl===r.selected,"exact retained lowest-index head argmax");rows[r.digit][i%3]=cl;});
    return rows;
  }
  const fitted=classes(fit.risk_training_head_outputs,512), current=classes(cal.head_outputs,256), menu=[[2,0],[1,1],[0,2]];
  need(fit.risk_training_classes.length===256,"risk training pair count");
  for(let i=0;i<256;i++)for(let a=0;a<3;a++)for(let j=0;j<2;j++)
    need(fit.risk_training_classes[i][a][j]===fitted[2*i+j][menu[a][j]],"same frozen head targets");
  const old=oldRows.filter(r=>r.index>=1024);
  need(old.length===256&&labels.length===128,"fixed 128 calibration pairs");
  old.forEach((r,i)=>{need(r.index===1024+i&&r.receipt.done&&r.receipt.first_error===null&&r.receipt.completed.length===3,"original teacher identity and completion");
    r.receipt.completed.forEach((a,j)=>{need(a.stop===[4,6,8][j]&&a.logits.length===10,"three original stops");
      const cl=top(a.logits.map(w=>{need(Number.isInteger(w)&&w>=0&&w<=0xffffffff,"F32 stored bits");return fromBits(BigInt(w),32);}));
      need(cl===a.predicted_class,"original paid F32 lowest-index argmax");});
  });
  const base=labels.map((lab,i)=>[0,1].map(j=>Number(old[2*i+j].receipt.completed[menu[2][j]].predicted_class!==lab[j])));
  const intervals=result.consumer.inherited_exp_intervals;
  need(intervals.length===2&&intervals.every(r=>r.interval.denominator_power===160),"fixed inherited interval precision");
  need(JSON.stringify(intervals.map(x=>x.argument))==="[[-5,2],[-5,1]]","original eta5 atoms");
  const lower=[O,...intervals.map(x=>Q(x.interval.lo,1n<<160n))],upper=[O,...intervals.map(x=>Q(x.interval.hi,1n<<160n))];
  const minimumWord=fit.risk_fit.target_words[2], minimum=word(minimumWord), choiceCounts=[0,0,0];
  need(cal.candidate_predictions.length===128,"sole actor records");
  const choices=cal.candidate_predictions.map((r,i)=>{
    need(r.pair===i&&r.certified_risk===false&&r.raw_score_words.length===9&&r.clipped_score_words.length===9,"risk output shape");
    const values=r.raw_score_words.map(word), clipped=values.map((x,k)=>{const low=k%3===0?minimum:Z;
      const wanted=cmp(x,low)<0?(k%3===0?minimumWord:"0000000000000000"):cmp(x,O)>0?"000000000000f03f":r.raw_score_words[k];
      need(wanted===r.clipped_score_words[k],"exact clipping retains original signed-zero word");return word(r.clipped_score_words[k]);});
    const feasible=[0,1,2].filter(a=>cmp(clipped[3*a+1],clipped[7])<=0&&cmp(clipped[3*a+2],clipped[8])<=0);
    need(feasible.includes(2)&&JSON.stringify(feasible)===JSON.stringify(r.estimated_feasible_actions),"estimated per-output feasibility");
    let best=feasible[0];for(const a of feasible.slice(1))if(cmp(clipped[3*a],clipped[3*best])<0)best=a;
    need(best===r.selected,"lowest feasible moment");choiceCounts[best]++;return best;
  });
  function gate(newErrors, g, name) {
    need(g.contexts===128&&g.moment_vertices.length===128,"finite gate contexts");eq(Q(1,512),g.epsilon,"same epsilon");
    const oldCorrect=base.map(r=>2-r[0]-r[1]),newCorrect=newErrors.map(r=>2-r[0]-r[1]);
    const d=[0,1,2].map(k=>newCorrect.filter(x=>x===k).length-oldCorrect.filter(x=>x===k).length);
    let worstL=null,worstU=null;
    for(let i=0;i<128;i++){let lo=Z,hi=Z;
      for(let k=0;k<3;k++){const a=Q(511*d[k]+128*(Number(newCorrect[i]===k)-Number(oldCorrect[i]===k)),65536);
        lo=add(lo,mul(a,a.n>=0n?lower[k]:upper[k]));hi=add(hi,mul(a,a.n>=0n?upper[k]:lower[k]));}
      eq(lo,g.moment_vertices[i][0],"recomputed moment lower vertex");eq(hi,g.moment_vertices[i][1],"recomputed moment upper vertex");
      if(worstL===null||cmp(lo,worstL)>0)worstL=lo;if(worstU===null||cmp(hi,worstU)>0)worstU=hi;vertexChecks++;
    }
    eq(worstL,g.worst_moment_delta_lower,"worst lower");eq(worstU,g.worst_moment_delta_upper,"worst upper");
    const supports=[0,1].map(j=>{const ds=newErrors.map((r,i)=>r[j]-base[i][j]);const val=Q(511*ds.reduce((a,b)=>a+b,0)+128*Math.max(...ds),65536);eq(val,g.per_output_error_support[j],"recomputed risk support");errorChecks++;return val;});
    const strict=worstU.n<0n,safe=supports.every(x=>x.n<=0n);
    need(g.strict_moment_improvement===strict&&g.errors_nonincrease===safe&&g.quality_passed===(strict&&safe),"honest conjunction of utility and individual risk");
    const moments=values=>[lower,upper].map(atoms=>values.reduce((a,k)=>add(a,mul(Q(1,128),atoms[k])),Z));
    const before=moments(oldCorrect),after=moments(newCorrect);
    before.forEach((x,i)=>eq(x,g.baseline_moment[i],"baseline moment"));after.forEach((x,i)=>eq(x,g.candidate_moment[i],"candidate moment"));
    const ratios=[div(after[0],before[1]),div(after[1],before[0])];ratios.forEach((x,i)=>eq(x,g.uniform_ratio[i],"uniform ratio"));
    eq(div(sub(O,ratios[1]),Q(5)),g.uniform_CE_bounds[0],"CE lower");eq(div(sub(div(O,ratios[0]),O),Q(5)),g.uniform_CE_bounds[1],"CE upper");
    if(strict)eq(div(neg(worstU),Q(5)),g.same_mu_CE_gain_lower,"same-mu CE lower");
    gateChecks++;
    return {name,baseline_errors:[0,1].map(j=>base.reduce((n,r)=>n+r[j],0)),candidate_errors:[0,1].map(j=>newErrors.reduce((n,r)=>n+r[j],0)),strict_moment_improvement:strict,errors_nonincrease:safe,quality_passed:strict&&safe,worst_moment_delta_upper:out(worstU),per_output_error_support:supports.map(out)};
  }
  function errorRows(which){return labels.map((lab,i)=>[0,1].map(j=>Number(current[2*i+j][menu[which[i]][j]]!==lab[j])));}
  const summary=cal.static_new_head_diagnostics.map((r,a)=>{need(r.action===a&&!r.can_be_adopted,"diagnostic fixed actions only");return gate(errorRows(Array(128).fill(a)),r.gate,"fixed_"+a);});
  summary.push(gate(errorRows(choices),cal.candidate_gate,"frozen_actor"));
  const pins={heads:{bytes:headBytes.length,sha256:codec.sha(headBytes)},risk:{bytes:riskBytes.length,sha256:codec.sha(riskBytes)}};
  need(pins.heads.bytes===14168&&pins.risk.bytes===17104,"trained wire sizes");
  const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
  const h=fit.head_fit,q=fit.risk_fit;
  need(codec.dec(headBytes.slice(0,8))==="PNPSH001"&&codec.dec(riskBytes.slice(0,8))==="PNPSR001","wire magics");
  need(hex(headBytes.slice(8,40))===h.model_sha256&&hex(riskBytes.slice(8,40))===h.model_sha256&&hex(headBytes.slice(40,72))===h.data_receipt_sha256&&hex(riskBytes.slice(40,72))===h.data_receipt_sha256,"model/data wire bindings");
  need(hex(headBytes.slice(72,104))===h.contract_sha256&&hex(riskBytes.slice(104,136))===h.contract_sha256&&hex(riskBytes.slice(72,104))===pins.heads.sha256,"contract/head wire bindings");
  let parameters=0,scales=0;const floor=word("8dedb5a0f7c6b03e");
  for(const [raw,start] of [[headBytes,104],[riskBytes,136]])for(let at=start;at<raw.length;at+=8){
    const value=word(hex(raw.slice(at,at+8)));parameters++;
    const scale=raw===headBytes?((at-104)%4688>=384&&(at-104)%4688<768):(at>=1672&&at<3208);
    if(scale){need(cmp(value,floor)>=0,"trained scale floor");scales++;}}
  need(parameters===3879&&scales===336,"full parameter and scale domains");
  const pinEq=(a,b,s)=>need(a.bytes===b.bytes&&a.sha256===b.sha256,s);
  pinEq(pins.heads,h.artifact,"head fit wire");pinEq(pins.risk,q.artifact,"risk fit wire");pinEq(pins.heads,q.head,"risk links same heads");
  pinEq(h.labels_payload,expected.decoder_labels,"decoder fit labels");pinEq(q.labels_payload,expected.risk_labels,"risk fit labels");pinEq(q.features_payload,expected.risk_common_words,"common-state training bytes");
  h.stops.forEach((row,i)=>{need(row.stop===expected.decoder_stop_raw_words[i].stop,"training stop order");pinEq(row.training_state_words,expected.decoder_stop_raw_words[i],"training feature bytes");});
  need(h.lambda_value===1&&q.lambda_value===1&&!h.intercept_penalized&&!q.intercept_penalized&&!h.calibration_or_test_used_to_fit&&!q.calibration_or_test_used_to_fit&&!h.head_refit_after_freeze&&!q.target_decoder_refit,"fixed fits");
  need(result.execution_passed&&result.original_H_exit_code===1&&result.original_quality_passed===false&&result.candidate_fit_attempts===4&&result.candidate_fit_returns===4&&result.qualification_solve_returns===1,"execution and original distinction");
  need(result.consumer.status==="calibration_rejected"&&result.consumer.test===null&&result.consumer_work.test_gate_calls===0&&result.consumer_work.inputs.test_rows===0&&!selection.adopted&&selection.fallback==="unchanged original baseline 2","no test after rejection");
  need(result.consumer_work.inputs.returned===29&&result.consumer_work.inputs.returned_payload_bytes===13401302,"saved input inventory");
  return {schema:"hepta.root.stop-readout-retained-exact-review.v1",passed:true,word_checks:wordChecks,argmax_checks:argmaxChecks,gate_checks:gateChecks,moment_vertices_recomputed:vertexChecks,error_supports_recomputed:errorChecks,actor_counts:choiceCounts,gates:summary,wire_parameters_checked:parameters,wire_scales_checked:scales,training_input_pins_checked:6,head_artifact:pins.heads,risk_artifact:pins.risk,test_shards_read:0,new_model_calls:0,new_fit_calls:0,new_exp_log_calls:0,scope:"Full retained F32/F64 argmax/argmin/clipping, original calibration labels/classes, four same-mu gates recomputed in exact rationals, saved training/wire bindings. No regenerated model scores or fit; no native qualification or generalization conclusion."};
}
