"use strict";
// Six artificial finite algebra checks. No files, models, data or native calls.
// The caller supplies the unchanged predeclared plan. All arithmetic is BigInt.
function verifyCellAllocationExamples(plan) {
  const gcd = (a,b) => { a=a<0n?-a:a; b=b<0n?-b:b; while(b){const r=a%b;a=b;b=r;} return a; };
  const q = (n,d=1n) => { n=BigInt(n);d=BigInt(d); if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g]; };
  const parse = s => { const a=String(s).split("/");if(a.length>2)throw Error("rational format");return q(a[0],a[1]??"1"); };
  const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]);
  const div=(a,b)=>q(a[0]*b[1],a[1]*b[0]);
  const cmp=(a,b)=>{const z=a[0]*b[1]-b[0]*a[1];return z<0n?-1:z>0n?1:0;};
  const str=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
  const sum=a=>a.reduce(add,q(0));
  const check=(actual,want,label)=>{if(typeof actual==="boolean"){if(actual!==want)throw Error(label);}else if(cmp(actual,parse(want))!==0)throw Error(label+": "+str(actual)+" != "+want);};
  if(plan.schema!=="hepta.cell-instance-ndu.exact-examples-plan.v1"||plan.cases.length!==6)throw Error("original six-case plan");
  const results=[];
  const finish=(index,observed,rows,details)=>{const c=plan.cases[index];const encoded={};for(const [k,w] of Object.entries(c.expected)){if(!(k in observed))throw Error("missing "+k);check(observed[k],w,c.id+"/"+k);encoded[k]=typeof observed[k]==="boolean"?observed[k]:str(observed[k]);}results.push({id:c.id,passed:true,enumeration_rows:rows,observed:encoded,details});};
  {
    const c=plan.cases[0],p=parse(c.inputs.single_accuracy),prior=parse(c.inputs.prior);
    check(prior,"1/2","E1 symmetric prior");
    let independent=q(0),mass=q(0);const marginals=[q(0),q(0),q(0)];
    for(let y=0;y<2;y++)for(let mask=0;mask<8;mask++){
      const reports=[mask&1,(mask>>1)&1,(mask>>2)&1];let prob=y?prior:sub(q(1),prior);
      for(let i=0;i<3;i++)prob=mul(prob,reports[i]===y?p:sub(q(1),p));
      mass=add(mass,prob);if((reports.reduce((a,b)=>a+b,0)>=2?1:0)===y)independent=add(independent,prob);
      for(let i=0;i<3;i++)if(reports[i]===y)marginals[i]=add(marginals[i],prob);
    }
    let copies=q(0),copyMass=q(0);const copyMarginals=[q(0),q(0),q(0)];
    for(let y=0;y<2;y++)for(let a=0;a<2;a++){
      const prob=mul(y?prior:sub(q(1),prior),a===y?p:sub(q(1),p));copyMass=add(copyMass,prob);
      if(a===y){copies=add(copies,prob);for(let i=0;i<3;i++)copyMarginals[i]=add(copyMarginals[i],prob);}
    }
    check(mass,"1","E1 independent mass");check(copyMass,"1","E1 copy mass");
    for(const v of [...marginals,...copyMarginals])check(v,c.inputs.single_accuracy,"E1 marginals");
    const cost=mul(parse(c.inputs.new_instances),parse(c.inputs.cost_per_new_instance));
    finish(0,{baseline_accuracy:p,independent_accuracy:independent,copy_accuracy:copies,incremental_cost:cost,independent_net:sub(sub(independent,p),cost),copy_net:sub(sub(copies,p),cost)},20,{independent_marginals:marginals.map(str),copy_marginals:copyMarginals.map(str)});
  }
  {
    const c=plan.cases[1],pa=parse(c.inputs.a_accuracy),pb=parse(c.inputs.b_accuracy),prior=parse(c.inputs.prior);
    let bayes=q(0),majority=q(0),mass=q(0);const decisions=[];
    const joint=(y,a,b)=>mul(mul(y?prior:sub(q(1),prior),a===y?pa:sub(q(1),pa)),b===y?pb:sub(q(1),pb));
    for(let a=0;a<2;a++)for(let b=0;b<2;b++){
      const pred=cmp(joint(1,a,b),joint(0,a,b))>0?1:0,maj=(a+a+b>=2?1:0);if(pred!==b||maj!==a)throw Error("E2 decision");
      decisions.push({a,b,bayes:pred,duplicated_majority:maj});
      for(let y=0;y<2;y++){const prob=joint(y,a,b);mass=add(mass,prob);if(pred===y)bayes=add(bayes,prob);if(maj===y)majority=add(majority,prob);}
    }
    check(mass,"1","E2 mass");finish(1,{bayes_accuracy:bayes,duplicate_majority_accuracy:majority,difference:sub(majority,bayes)},8,{decisions});
  }
  {
    const c=plan.cases[2],rows=[];check(parse(c.inputs.a_one),"1/2","E3 a");check(parse(c.inputs.b_one),"1/2","E3 b");if(c.inputs.independent!==true)throw Error("E3 independence");
    for(let a=0;a<2;a++)for(let b=0;b<2;b++)rows.push({a,b,y:a^b,p:q(1,4)});
    const best=key=>{const groups=new Map();for(const r of rows){const k=key(r),m=groups.get(k)??[q(0),q(0)];m[r.y]=add(m[r.y],r.p);groups.set(k,m);}return sum([...groups.values()].map(m=>cmp(m[0],m[1])>=0?m[0]:m[1]));};
    const zero=best(()=>"none"),one=best(r=>r.a),other=best(r=>r.b),both=best(r=>r.a+":"+r.b),cost=parse(c.inputs.cost_per_observation);
    check(other,"1/2","E3 second one-bit observation");
    finish(2,{zero_accuracy:zero,one_accuracy:one,both_accuracy:both,one_net:sub(sub(one,zero),cost),both_net:sub(sub(both,zero),mul(q(2),cost))},4,{each_single_observation_accuracy:str(other)});
  }
  {
    const c=plan.cases[3],compute=parse(c.inputs.parallel_compute_seconds),serial=parse(c.inputs.serial_commit_seconds),deadline=parse(c.inputs.deadline_seconds),aggregation=parse(c.inputs.aggregation_seconds);
    if(c.inputs.all_results_required!==true)throw Error("E4 required results");
    const total=n=>add(add(compute,mul(q(n),serial)),aggregation),one=total(1),two=total(2);
    finish(3,{one_seconds:one,two_seconds:two,one_admitted:cmp(one,deadline)<=0,two_admitted:cmp(two,deadline)<=0},2,{scope:"Artificial service model; no actual timing sample."});
  }
  {
    const c=plan.cases[4],sigma=parse(c.inputs.sigma_squared),rho=parse(c.inputs.rho),cost=parse(c.inputs.incremental_cost);
    const variance=n=>{let z=q(0);for(let i=0;i<n;i++)for(let j=0;j<n;j++)z=add(z,i===j?sigma:mul(sigma,rho));return div(z,q(n*n));};
    const n=Number(c.inputs.n_before),next=Number(c.inputs.n_after);if(n!==2||next!==3)throw Error("E5 fixed dimensions");
    const before=variance(n),after=variance(next),reduction=sub(before,after),formula=div(mul(sigma,sub(q(1),rho)),q(n*(n+1)));
    check(reduction,str(formula),"E5 marginal formula");
    finish(4,{before_variance:before,after_variance:after,reduction,net:sub(reduction,cost)},13,{scope:"13 covariance terms, not samples."});
  }
  {
    const c=plan.cases[5],prob=parse(c.inputs.pair_probability);const values=c.inputs.x1_values.map(parse),other=c.inputs.x2_values.map(parse);if(c.inputs.independent!==true||c.inputs.readout!=="affine")throw Error("E6 model");
    let mx=q(0),my=q(0),xx=q(0),yy=q(0),xy=q(0),mass=q(0),newMse=q(0);
    for(const x of values)for(const y of other){mass=add(mass,prob);mx=add(mx,mul(prob,x));my=add(my,mul(prob,y));xx=add(xx,mul(prob,mul(x,x)));yy=add(yy,mul(prob,mul(y,y)));xy=add(xy,mul(prob,mul(x,y)));const err=sub(y,y);newMse=add(newMse,mul(prob,mul(err,err)));}
    for(const [name,value,want] of [["mass",mass,"1"],["E[x1]",mx,"0"],["E[x2]",my,"0"],["E[x1^2]",xx,"1"],["E[x2^2]",yy,"1"],["E[x1*x2]",xy,"0"]])check(value,want,"E6 "+name);
    // These exact moments give MSE(a,b)=a^2+b^2+1 for arbitrary real a,b.
    const duplicate=yy,gain=sub(duplicate,newMse),cost=parse(c.inputs.new_cost);
    finish(5,{best_duplicate_mse:duplicate,new_mse:newMse,utility_gain:gain,net:sub(gain,cost)},4,{moments:{mean_x1:str(mx),mean_x2:str(my),x1_square:str(xx),x2_square:str(yy),cross:str(xy)},global_minimum_argument:"MSE(a,b)=a^2+b^2+1; duplicate features only change the combined coefficient a."});
  }
  return {schema:"hepta.cell-instance-ndu.exact-algebra-results.v1",status:"SIX_CONDITIONAL_ALGEBRA_EXAMPLES_MATCH",arithmetic:"normalized BigInt rational; exact finite enumeration and stated square-completion argument",cases:results,model_calls:0,native_calls:0,formal_data_reads:0,scheduler_changes:0,production_accuracy_cost_or_RSI_claim:false};
}
