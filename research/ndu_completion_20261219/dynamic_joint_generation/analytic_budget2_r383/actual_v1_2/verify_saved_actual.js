function verifyAnalyticActual(rows) {
  let checks=0;
  const assert=(ok,label)=>{if(!ok)throw Error(label);checks++;};
  const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;};
  const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
  const read=x=>{const n=BigInt(x.numerator),d=BigInt(x.denominator);assert(d>0n&&gcd(n,d)===1n,"canonical rational");return[n,d];};
  const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>Q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
  const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
  const cmp=(a,b)=>{const x=a[0]*b[1]-b[0]*a[1];return x>0n?1:x<0n?-1:0;};
  const sum=xs=>xs.reduce(add,Q(0)),pairEq=(a,b)=>eq(a[0],b[0])&&eq(a[1],b[1]);
  const Z=Q(0),O=Q(1),beta=Q("3602879701896397","36028797018963968"),rate=Q(-1,64);
  assert(rows.length===3&&rows.every((r,i)=>r.stream_index===i),"three records");
  const j=rows[1].journal,s=rows[2];
  assert(rows[1].status==="PASS"&&j.status==="QUALIFIED"&&s.status==="QUALIFIED_CONSTRUCTED_ANALYTIC_BUDGET2","complete statuses");
  assert(j.risks.length===2&&j.inverses.length===4,"fixed scope");
  const rhs={};
  for(const [i,row] of j.risks.entries()){
    const name=i===0?"STAR":"EDGE",p=row.probabilities.map(read),y=row.payoffs.map(read),x=read(row.x),a=Q(7,8),t=mul(x,sub(O,x)),aat=mul(mul(a,a),t);
    assert(row.id===name&&row.status==="RISK_ENCLOSED","risk order");
    const expected=[add(sub(O,a),aat),sub(mul(a,x),aat),sub(mul(a,sub(O,x)),aat),aat];
    assert(p.every((v,k)=>eq(v,expected[k]))&&eq(sum(p),O),"joint law");
    const mean=sum(p.map((v,k)=>mul(v,y[k]))),second=sum(p.map((v,k)=>mul(v,mul(y[k],y[k])))),variance=sub(second,mul(mean,mean));
    assert(eq(mean,read(row.mean))&&eq(second,read(row.second_moment))&&eq(variance,read(row.variance)),"full moments");
    assert(eq(add(O,variance),Q(row.radical_n,BigInt(row.radical_d)**2n)),"same radical");
    const integer=BigInt(row.integer_radicand),k=BigInt(row.integer_sqrt);
    assert(integer===(BigInt(row.radical_n)<<256n),"radicand input");
    assert(k*k<=integer&&(k+1n)*(k+1n)>integer,"integer square enclosure");
    const psi=row.sqrt_band.map(read),d=BigInt(row.radical_d)<<128n;
    assert(eq(psi[0],Q(k,d))&&eq(psi[1],Q(k+1n,d)),"radical endpoints");
    const lo=sub(add(mean,rate),mul(beta,sub(psi[1],O))),hi=sub(add(mean,rate),mul(beta,sub(psi[0],O)));
    assert(pairEq(row.rhs_band.map(read),[lo,hi])&&cmp(lo,hi)<=0,"risk band");
    rhs[name+"_LO"]=lo;rhs[name+"_HI"]=hi;
  }
  const bands={};let steps=0,totalH=0,totalOps=0;
  for(const [index,row] of j.inverses.entries()){
    assert(row.id===["STAR_LO","STAR_HI","EDGE_LO","EDGE_HI"][index]&&row.status==="VERIFIED","inverse order");
    const inv=row.journal,res=row.result,r=rhs[row.id];
    assert(eq(read(row.rhs),r)&&inv.rhs.every(x=>eq(read(x),r))&&res.rhs.every(x=>eq(read(x),r)),"same RHS");
    assert(inv.target==="SOURCE_COEFFICIENT_REAL_LIFT"&&inv.status==="ENCLOSED"&&inv.output_bits===82,"target and bits");
    const lowH=inv.domain_lower_h_interval.map(read);
    assert(cmp(lowH[0],lowH[1])<=0&&cmp(lowH[1],r)<=0&&cmp(r,Z)<=0,"supplied certified domain");
    let previous=[Q(-4),Z];
    for(const [i,step] of inv.steps.entries()){
      const before=step.before.map(read),after=step.after.map(read),middle=read(step.middle),hb=step.h_interval.map(read);
      assert(step.iteration===i&&pairEq(before,previous),"inverse prefix");
      assert(eq(middle,div(add(before[0],before[1]),Q(2)))&&cmp(hb[0],hb[1])<=0,"midpoint and ordered H");
      if(step.branch==="ROOT_RIGHT")assert(cmp(hb[1],r)<0&&pairEq(after,[middle,before[1]]),"right branch");
      else if(step.branch==="ROOT_LEFT")assert(cmp(hb[0],r)>0&&pairEq(after,[before[0],middle]),"left branch");
      else throw Error("unexpected overlap: not asserted by this saved-run verifier");
      assert(cmp(before[0],after[0])<=0&&cmp(after[0],after[1])<=0&&cmp(after[1],before[1])<=0,"nesting");
      previous=after;steps++;
    }
    assert(inv.steps.length===84&&res.iterations===84,"observed finite steps");
    assert(pairEq(res.bracket.map(read),previous)&&eq(read(res.width),sub(previous[1],previous[0]))&&cmp(read(res.width),Q(1,1n<<82n))<=0,"point enclosure");
    assert(JSON.stringify(res)===JSON.stringify(inv.result),"identical inverse result");
    assert(JSON.stringify(inv.work)===JSON.stringify(res.work),"unique work record");
    assert(inv.work.h_calls===85&&inv.work.working_bits===106&&inv.work.maximum_integer_bits===239,"engine counts");
    totalH+=inv.work.h_calls;totalOps+=inv.work.operations;bands[row.id]=previous;
  }
  const combined=j.result.combined;
  for(const name of ["STAR","EDGE"]){
    const b=[bands[name+"_LO"][0],bands[name+"_HI"][1]];
    assert(pairEq(combined[name].band.map(read),b)&&eq(read(combined[name].width),sub(b[1],b[0])),"combined band");
    assert(cmp(read(combined[name].width),Q(1,1n<<80n))<=0,"combined tolerance");
  }
  const gap=sub(read(combined.STAR.band[0]),read(combined.EDGE.band[1]));
  assert(eq(gap,read(j.result.strict_separation_lower))&&cmp(gap,Q(1,25))>0,"strict separation");
  assert(totalH===340&&totalH===j.result.actual_H_evaluations&&totalOps===j.result.actual_dyadic_operations,"actual work sum");
  assert(j.result.STOP_value===null&&!j.result.full_original_action_optimum_established&&j.result.model_Torch_training_provider_calls===0,"scope");
  return {status:"PASS",checks,retained_inverse_steps:steps,actual_H_evaluations:totalH,actual_dyadic_operations:totalOps,
    reference_new_sqrt:0,reference_new_H:0,reference_model_calls:0,
    H_interval_scope:"Branch/width replay over complete supplied intervals from unchanged previously qualified strict-H source; no independent H reevaluation."};
}
