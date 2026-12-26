const verifyNonlinearR3RetainedValues = function(input,result){
 const need=(ok,why)=>{if(!ok)throw Error(why);};
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
 const q=(n,d=1n)=>{if(typeof n==="string"){const z=n.split("/");return q(BigInt(z[0]),z[1]?BigInt(z[1]):1n);}need(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
 const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),cmp=(a,b)=>{const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;};
 const str=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+a[1],abs=a=>a[0]<0n?neg(a):a;
 need(result.complete&&result.first_error===null&&result.calls.length===7&&result.checks.length===28&&result.checks.every(x=>x.passed),"fixed actual completion");
 need(JSON.stringify(result.inputs)===JSON.stringify(input),"actual inputs equal frozen inputs");
 const checked=[];
 for(let k=0;k<3;k++){
  const model=input.models[k].model,actual=result.calls[k].result;
  need(actual.complete&&actual.first_error===null,"completed finite model");
  const states=new Map(model.states.map(s=>[s.id,s])),old=new Map(),neo=new Map(),best=new Map(),rows=new Map(actual.records.map(r=>[r.state,r]));
  for(const s of [...model.states].sort((a,b)=>a.rank-b.rank)){
   const r=rows.get(s.id);need(!!r,"result state");
   if(s.terminal!==null){old.set(s.id,q(s.terminal));neo.set(s.id,q(s.terminal));best.set(s.id,q(s.terminal));}
   else{
    const actions=s.actions.filter(a=>a.atoms.every(z=>z.cost.every((v,j)=>cmp(add(q(v),q(states.get(z.child).budget[j])),q(s.budget[j]))<=0)));
    function f(a,values){let x=q(a.offset);if(a.kind==="constant")return x;
     if(a.kind==="quadratic"){const v=values.get(a.atoms[0].child);return add(x,add(v,mul(q(a.coefficient),mul(v,v))));}
     need(a.kind==="mean_square","known mathematical profile");
     const v=values.get(a.atoms[0].child),w=values.get(a.atoms[1].child),d=sub(w,v);
     return add(x,add(mul(q("1/2"),add(v,w)),mul(q(a.coefficient),mul(d,d))));
    }
    const a=actions.find(a=>a.name===s.incumbent),b=actions.find(a=>a.name===s.candidate);need(a&&b,"common feasible actions");
    old.set(s.id,f(a,old));neo.set(s.id,f(b,neo));
    const vals=actions.map(a=>f(a,best));best.set(s.id,vals.reduce((a,b)=>cmp(a,b)>=0?a:b));
   }
   need(str(old.get(s.id))===r.old&&str(neo.get(s.id))===r.candidate&&str(best.get(s.id))===r.optimum,"independent exact value");
   need(cmp(abs(sub(old.get(s.id),q(s.critic))),q(r.E))<=0,"reported error covers true value");
   need(cmp(q(r.L),sub(neo.get(s.id),old.get(s.id)))<=0,"reported signed lower bound");
  }
  const root=rows.get(model.root),gain=sub(neo.get(model.root),old.get(model.root));
  need(str(gain)===actual.summary.gain&&actual.summary.accept_in_explicit_finite_model===(cmp(q(root.L),q("0"))>0),"root actual claim");
  checked.push({name:input.models[k].name,states:rows.size,old:str(old.get(model.root)),candidate:str(neo.get(model.root)),gain:str(gain),reported_lower:root.L});
 }
 const errors=["nonnegative_Jacobian_interval","true_value_box_closed","nonempty_feasible_menu","same_joint_duration_and_child_clock"];
 errors.forEach((code,j)=>need(result.calls[j+3].result.complete===false&&result.calls[j+3].result.first_error.code===code,"specified rejection retained"));
 need(str(add(q("1/128"),mul(q("3/4"),q("1/16"))))==="7/128","F1 E arithmetic");
 need(str(add(q("-7/64"),mul(q("1/4"),q("7/8"))))==="7/64","F1 signed lower arithmetic");
 need(cmp(q("-1"),q("-7/4"))>0&&cmp(q("-2"),q("-7/4"))<0,"F2 wrong sign counterexample");
 const f=(a,b)=>add(mul(q("1/2"),add(a,b)),mul(q("1/8"),mul(sub(a,b),sub(a,b))));
 need(str(f(f(q("0"),q("1")),f(q("1/2"),q("1/2"))))==="289/512","F3 grouping A");
 need(str(f(f(q("0"),q("1/2")),f(q("1/2"),q("1"))))==="9/16","F3 grouping B");
 return{schema:"hepta.root.nonlinear-r3-independent-value-check.v1",accepted:true,completed_models:3,states:checked.reduce((n,x)=>n+x.states,0),exact_values:checked,specified_rejections:errors,original_candidate_calls:0,model_calls:0,scope:"Independent exact mathematical value comparison of retained results; no candidate or old qualification replay."};
};
