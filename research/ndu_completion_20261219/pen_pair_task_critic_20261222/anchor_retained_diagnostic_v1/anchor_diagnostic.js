function baselineAnchorDiagnostic(input) {
  const need=(ok,s)=>{if(!ok)throw Error(s);};
  const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;};
  function Q(n,d=1n){n=BigInt(n);d=BigInt(d);need(d>0n,"positive denominator");const g=gcd(n,d);return{n:n/g,d:d/g};}
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d),mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
  const out=x=>({numerator:String(x.n),denominator:String(x.d)});
  need(input.schema==="hepta.pen-pair.anchor-diagnostic-input.v1"&&input.pairs.length===128,"one fixed exposed-calibration diagnostic");
  need(input.source_pins&&input.new_head_sha256==="6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27","previously frozen head");
  const ints=input.intervals;
  need(ints.length===2&&JSON.stringify(ints.map(r=>r.argument))==="[[-5,2],[-5,1]]"&&ints.every(r=>r.interval.denominator_power===160),"same eta5 exact interval atoms");
  const lo=[Q(1),...ints.map(r=>Q(r.interval.lo,1n<<160n))],hi=[Q(1),...ints.map(r=>Q(r.interval.hi,1n<<160n))];
  const counts=[0,0,0],rows=[],oldErrors=[0,0],newErrors=[0,0],leftChanges=[],rightChanges=[];
  for(let i=0;i<128;i++){
    const p=input.pairs[i];need(p.pair===i&&p.labels.length===2&&p.original_classes.length===2&&p.new_left_class>=0&&p.new_left_class<=9,"fixed pair record");
    need([...p.labels,...p.original_classes,p.new_left_class].every(x=>Number.isInteger(x)&&x>=0&&x<=9),"class domain");
    const old=p.original_classes.map((c,j)=>Number(c!==p.labels[j]));
    const classes=[p.new_left_class,p.original_classes[1]],fresh=classes.map((c,j)=>Number(c!==p.labels[j]));
    const before=2-old[0]-old[1],after=2-fresh[0]-fresh[1],delta=fresh[0]-old[0];
    const coeff=[0,1,2].map(k=>Number(after===k)-Number(before===k));
    const algebra=old[1]===0?[0,delta,-delta]:[delta,-delta,0];
    need(coeff.every((c,j)=>c===algebra[j]),"exact joint marginal polynomial identity");
    for(let k=0;k<3;k++)counts[k]+=coeff[k];
    for(let j=0;j<2;j++){oldErrors[j]+=old[j];newErrors[j]+=fresh[j];}
    need(fresh[1]===old[1]&&classes[1]===p.original_classes[1],"pathwise retained right output");
    leftChanges.push(delta);rightChanges.push(fresh[1]-old[1]);
    rows.push({pair:i,original_classes:p.original_classes,new_classes:classes,original_errors:old,new_errors:fresh,old_correct:before,new_correct:after,delta_coefficients:coeff});
  }
  const vertices=[];let worstLo=null,worstHi=null;
  for(let i=0;i<128;i++){let l=Q(0),h=Q(0);
    for(let k=0;k<3;k++){const a=Q(511*counts[k]+128*rows[i].delta_coefficients[k],65536);
      l=add(l,mul(a,a.n>=0n?lo[k]:hi[k]));h=add(h,mul(a,a.n>=0n?hi[k]:lo[k]));}
    if(worstLo===null||cmp(l,worstLo)>0)worstLo=l;if(worstHi===null||cmp(h,worstHi)>0)worstHi=h;
    vertices.push([out(l),out(h)]);
  }
  const supports=[leftChanges,rightChanges].map(ds=>Q(511*ds.reduce((a,b)=>a+b,0)+128*Math.max(...ds),65536));
  need(supports[1].n===0n,"exact same-law right-risk equality");
  const strict=worstHi.n<0n,safe=supports.every(x=>x.n<=0n);
  const one=(correct,side)=>rows.reduce((sum,row)=>add(sum,mul(Q(1,128),side[row[correct]])),Q(0));
  return {schema:"hepta.pen-pair.anchor-retained-diagnostic-result.v1",source_pins:input.source_pins,scope:"One fixed post-failure mechanism diagnostic on historically exposed calibration; not independent generalization or a deployment acceptance.",contexts:128,allocation:[4,8],head_sha256:input.new_head_sha256,original_errors:oldErrors,new_errors:newErrors,per_output_error_support:supports.map(out),strict_moment_improvement:strict,errors_nonincrease:safe,retained_sample_joint_gate:strict&&safe,right_classes_identical:128,polynomial_identities_checked:128,moment_vertices:vertices,worst_moment_delta_lower:out(worstLo),worst_moment_delta_upper:out(worstHi),same_mu_CE_gain_lower:strict?out(Q(-worstHi.n,5n*worstHi.d)):null,baseline_uniform_moment:[out(one("old_correct",lo)),out(one("old_correct",hi))],candidate_uniform_moment:[out(one("new_correct",lo)),out(one("new_correct",hi))],rows,old_original_forwards:0,new_head_forwards:0,new_fits:0,new_exp_log_calls:0,test_shards_read:0,native_candidate_executed:false,failure_inclusive_consumer_implemented:false,physical_price:null,independent_generalization:null};
}
