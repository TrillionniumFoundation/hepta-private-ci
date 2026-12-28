"use strict";
function runEventInnovationReference() {
 const caps={atoms:34,drivers:33,rational_operations:1000000,gcd_steps:8000000,integer_bits:4096};
 const count={rational_operations:0,gcd_steps:0,peak_integer_bits:0},checks=[],results=[];
 let first_error=null,current=null;
 function bits(x){return (x<0n?-x:x).toString(2).length;}
 function Q(n,d=1n){
  n=BigInt(n);d=BigInt(d);
  if(++count.rational_operations>caps.rational_operations)throw Error("rational_budget");
  if(d===0n)throw Error("zero_denominator");
  if(d<0n){n=-n;d=-d;}
  count.peak_integer_bits=Math.max(count.peak_integer_bits,bits(n),bits(d));
  if(count.peak_integer_bits>caps.integer_bits)throw Error("integer_bound");
  let a=n<0n?-n:n,b=d;
  while(b){if(++count.gcd_steps>caps.gcd_steps)throw Error("gcd_budget");const z=a%b;a=b;b=z;}
  return {n:n/a,d:d/a};
 }
 const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
 const sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
 const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
 const div=(a,b)=>Q(a.n*b.d,a.d*b.n);
 const eq=(a,b)=>a.n===b.n&&a.d===b.d;
 const parse=s=>{const a=String(s).split("/");if(a.length>2)throw Error("rational_syntax");return Q(a[0],a[1]??"1");};
 const zero=Q(0),one=Q(1);
 const sum=xs=>xs.reduce(add,zero),sq=x=>mul(x,x);
 const repr=x=>x.n.toString()+"/"+x.d.toString();
 const encode=x=>Array.isArray(x)?x.map(encode):x&&typeof x==="object"&&"n" in x&&"d" in x?repr(x):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,encode(v)])):x;
 const ck=(id,ok)=>{checks.push({id,pass:!!ok});if(!ok)throw Error("check:"+id);};
 class Rejected extends Error {constructor(code,trace){super(code);this.code=code;this.trace=trace;}}
 function weighted(p,x){return sum(x.map((v,i)=>mul(p[i],v)));}
 function makeBasis(k,d,shift=0){return Array.from({length:k},(_,i)=>Array.from({length:d},(_,j)=>String((i===j?1:0)+shift)));}
 const u34=Array(32).fill("-2").concat(["-1","-3"]);
 const cases=[
  {id:"complete_four",p:["1/10","2/10","3/10","4/10"],u:["-4","-1","-3","0"],g:makeBasis(4,3),expected_residual:"0",pilot_dimension_allowed:true},
  {id:"compressed_four",p:["1/10","2/10","3/10","4/10"],u:["-4","-1","-3","0"],g:makeBasis(4,1),positive_residual:true,pilot_dimension_allowed:true},
  {id:"thirtytwo_of_thirtyfour",p:Array(34).fill("1/34"),u:u34,g:makeBasis(34,32),expected_residual:"1/17",expected_mean:"-2",expected_zero_cross:true,pilot_dimension_allowed:true},
  {id:"complete_thirtyfour_outside_pilot",p:Array(34).fill("1/34"),u:u34,g:makeBasis(34,33),expected_residual:"0",pilot_dimension_allowed:false},
  {id:"raw_affine_centering",p:["1/5","2/5","2/5"],u:["-3","-1","-2"],g:[["3","7"],["5","8"],["4","10"]],expected_residual:"0",pilot_dimension_allowed:true},
  {id:"deterministic",p:["1"],u:["-5/2"],g:[[]],expected_residual:"0",pilot_dimension_allowed:true},
  {id:"duplicate_driver_reject",p:["1/3","1/3","1/3"],u:["-3","-2","-1"],g:[["1","1"],["0","0"],["0","0"]],expected_rejection:"covariance_not_positive_definite",pilot_dimension_allowed:true},
  {id:"zero_probability_support_reject",p:["1/2","1/2","0"],u:["-3","-2","-1"],g:makeBasis(3,2),expected_rejection:"nonpositive_declared_support",pilot_dimension_allowed:true}
 ];
 function analyze(c){
  const k=c.p.length,d=c.g[0].length;
  if(k<1||k>caps.atoms||d>caps.drivers||c.u.length!==k||c.g.length!==k||c.g.some(x=>x.length!==d))throw Error("shape");
  ck(c.id+":pilot-dimension-label",(d<=32)===c.pilot_dimension_allowed);
  const p=c.p.map(parse),u=c.u.map(parse),g=c.g.map(row=>row.map(parse));
  const trace={input:c,k,d,p,u,g};
  current=trace;
  if(p.some(x=>x.n<=0n))throw new Rejected("nonpositive_declared_support",trace);
  ck(c.id+":probability-normalized",eq(sum(p),one));
  ck(c.id+":utility-box",u.every(x=>x.n<=0n&&x.n>=-4n*x.d));
  const mu=weighted(p,u),gm=Array.from({length:d},(_,j)=>weighted(p,g.map(x=>x[j])));
  const uc=u.map(x=>sub(x,mu)),m=g.map(row=>row.map((x,j)=>sub(x,gm[j])));
  const Sigma=Array.from({length:d},(_,j)=>Array.from({length:d},(_,l)=>weighted(p,m.map(row=>mul(row[j],row[l])))));
  const B=Array.from({length:d},(_,j)=>weighted(p,uc.map((x,i)=>mul(x,m[i][j]))));
  const variance=weighted(p,uc.map(sq));
  Object.assign(trace,{mu,raw_driver_mean:gm,utility_centered:uc,driver_centered:m,Sigma,B,variance});
  ck(c.id+":centered-means",eq(weighted(p,uc),zero)&&Array.from({length:d},(_,j)=>eq(weighted(p,m.map(row=>row[j])),zero)).every(Boolean));
  const L=Array.from({length:d},(_,i)=>Array.from({length:d},(_,j)=>i===j?one:zero)),D=[];
  trace.L=L;trace.D=D;
  for(let j=0;j<d;j++){
   const pivot=sub(Sigma[j][j],sum(Array.from({length:j},(_,t)=>mul(sq(L[j][t]),D[t]))));
   D.push(pivot);
   if(pivot.n<=0n)throw new Rejected("covariance_not_positive_definite",trace);
   for(let i=j+1;i<d;i++)L[i][j]=div(sub(Sigma[i][j],sum(Array.from({length:j},(_,t)=>mul(mul(L[i][t],D[t]),L[j][t])))),pivot);
  }
  const rebuilt=Array.from({length:d},(_,i)=>Array.from({length:d},(_,j)=>sum(Array.from({length:d},(_,t)=>mul(mul(L[i][t],D[t]),L[j][t])))));
  ck(c.id+":factorization",rebuilt.every((row,i)=>row.every((x,j)=>eq(x,Sigma[i][j]))));
  const y=[],v=[],Z=Array(d).fill(zero);
  for(let i=0;i<d;i++){y[i]=sub(B[i],sum(Array.from({length:i},(_,j)=>mul(L[i][j],y[j]))));v[i]=div(y[i],D[i]);}
  for(let i=d-1;i>=0;i--)Z[i]=sub(v[i],sum(Array.from({length:d-i-1},(_,k)=>{const j=i+1+k;return mul(L[j][i],Z[j]);})));
  const predicted=m.map(row=>sum(row.map((x,j)=>mul(Z[j],x))));
  const residual=uc.map((x,i)=>sub(x,predicted[i]));
  const normal=Array.from({length:d},(_,j)=>sub(sum(Z.map((z,i)=>mul(z,Sigma[i][j]))),B[j]));
  const residual_mean=weighted(p,residual);
  const orthogonal=Array.from({length:d},(_,j)=>weighted(p,residual.map((x,i)=>mul(x,m[i][j]))));
  const residual_variance=weighted(p,residual.map(sq));
  const explained=weighted(p,predicted.map(sq));
  const W=Z.map((x,j)=>add(x,Q(j+1,d+1))),difference=W.map((x,j)=>sub(x,Z[j]));
  const alternate_error=weighted(p,uc.map((x,i)=>sq(sub(x,sum(m[i].map((v,j)=>mul(W[j],v)))))));
  const excess=sum(difference.map((x,i)=>mul(x,sum(difference.map((y,j)=>mul(y,Sigma[i][j]))))));
  const determinant=D.reduce(mul,one);
  Object.assign(trace,{triangular_forward:y,triangular_scaled:v,Z,predicted,residual,normal_equation_residual:normal,residual_mean,orthogonal_cross_moment:orthogonal,residual_variance,explained_variance:explained,comparison_coefficient:W,comparison_error:alternate_error,projection_excess:excess,determinant});
  ck(c.id+":normal-equation",normal.every(x=>eq(x,zero)));
  ck(c.id+":orthogonal-residual",eq(residual_mean,zero)&&orthogonal.every(x=>eq(x,zero)));
  ck(c.id+":variance-decomposition",eq(variance,add(explained,residual_variance)));
  ck(c.id+":projection-optimality",eq(alternate_error,add(residual_variance,excess))&&excess.n>=0n);
  if(c.expected_residual!==undefined)ck(c.id+":fixed-residual",eq(residual_variance,parse(c.expected_residual)));
  if(c.positive_residual)ck(c.id+":positive-residual",residual_variance.n>0n);
  if(c.expected_mean!==undefined)ck(c.id+":fixed-mean",eq(mu,parse(c.expected_mean)));
  if(c.expected_zero_cross)ck(c.id+":zero-B-and-Z",B.every(x=>eq(x,zero))&&Z.every(x=>eq(x,zero)));
  if(["complete_four","complete_thirtyfour_outside_pilot"].includes(c.id)){
   ck(c.id+":determinant-product",eq(determinant,p.reduce(mul,one)));
   ck(c.id+":explicit-full-basis",Z.every((x,j)=>eq(x,sub(u[j],u.at(-1)))));
  }
  if(c.id==="thirtytwo_of_thirtyfour"){
   const all=Sigma.map(row=>sum(row)),diff=Sigma.map(row=>sub(row[0],row[1]));
   ck(c.id+":ones-eigenvector",all.every(x=>eq(x,parse("1/578"))));
   ck(c.id+":orthogonal-eigenvector",diff.every((x,i)=>eq(x,parse(i===0?"1/34":i===1?"-1/34":"0"))));
   ck(c.id+":condition-number",eq(div(parse("1/34"),parse("1/578")),Q(17)));
   ck(c.id+":hidden-two-atoms",residual.slice(0,32).every(x=>eq(x,zero))&&eq(residual[32],one)&&eq(residual[33],Q(-1)));
  }
  const estimated_next=predicted.map(x=>add(mu,x)),estimated_mean=weighted(p,estimated_next);
  const E=Q(5,4),phi=x=>div(mul(mul(Q(4),E),x),sub(Q(4),mul(sub(E,one),x)));
  const qtrue=phi(mu),qprojected=phi(estimated_mean);
  Object.assign(trace,{estimated_next,estimated_mean,riccati_E:E,true_row_value:qtrue,projected_same_mean_row_value:qprojected});
  ck(c.id+":mean-before-flow-preserved",eq(mu,estimated_mean)&&eq(qtrue,qprojected));
  trace.complete=true;trace.rejected=false;
  return trace;
 }
 const started=Date.now();
 try{
  for(const c of cases){
   current={input:c};
   try {
    const result=analyze(c);
    if(c.expected_rejection)throw Error("expected_rejection_not_observed:"+c.id);
    results.push(result);
   } catch(error) {
    if(error instanceof Rejected&&error.code===c.expected_rejection){
     ck(c.id+":fixed-rejection",true);
     results.push({...error.trace,complete:true,rejected:true,rejection:error.code});
    } else throw error;
   }
  }
  ck("fixed-case-count",results.length===8);
  ck("accepted-reference-count",results.filter(x=>!x.rejected).length===6);
  ck("rejected-reference-count",results.filter(x=>x.rejected).length===2);
 }catch(error){first_error={name:error.name,message:error.message,partial:current};}
 return encode({schema:"hepta.ndu.event-innovation-rational-reference.v1",complete:first_error===null,first_error,caps,count,checks,results,passed:checks.filter(x=>x.pass).length,failed:checks.filter(x=>!x.pass).length,executions:1,RNG_calls:0,H_calls:0,Rust_tests:0,HIA_calls:0,natural_training:0,elapsed_ms:Date.now()-started,scalar_reference_only:true,notes:["Dimensions up to33 are used only for a mathematical counterfactual; current pilot remains <=32.","This finite conditional-law algebra reference does not establish population calibration or an operational FBSDE solver."]});
}
return {runEventInnovationReference};
