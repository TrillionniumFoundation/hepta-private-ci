function finiteControlAndSamplingSupplement(){
"use strict";
const fail=m=>{throw Error("finite control/sample supplement: "+m);};
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
function Q(a,b=1n){a=BigInt(a);b=BigInt(b);if(b===0n)fail("zero denominator");if(b<0n){a=-a;b=-b;}const g=gcd(a,b);return[a/g,b/g];}
const A=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
const N=a=>[-a[0],a[1]],S=(a,b)=>A(a,N(b));
const M=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),D=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
const C=(a,b)=>{const k=a[0]*b[1]-b[0]*a[1];return k<0n?-1:k>0n?1:0;};
const P=a=>a.map(String),zero=Q(0),one=Q(1);
function read(pair){
 if(!Array.isArray(pair)||pair.length!==2||!pair.every(x=>typeof x==="string"&&x.length<=256&&/^-?(0|[1-9][0-9]*)$/.test(x)))fail("bounded rational pair");
 return Q(pair[0],pair[1]);
}
function envelope(branches,direction){
 if(!Array.isArray(branches)||branches.length<1||branches.length>32||
    !Array.isArray(direction)||direction.length<1||direction.length>16)fail("finite fixed control/parameter dimensions");
 const d=direction.map(read),ids=new Set();
 const rows=branches.map(row=>{
  if(!row||typeof row.id!=="string"||!row.id.length||ids.has(row.id))fail("unique finite control");
  ids.add(row.id);const v=read(row.value);
  if(C(v,zero)<0||C(v,one)>0||!Array.isArray(row.gradient)||row.gradient.length!==d.length)fail("cube value and complete derivative");
  const g=row.gradient.map(read);
  return {id:row.id,value:v,gradient:g,directional:g.reduce((s,x,k)=>A(s,M(x,d[k])),zero)};
 });
 let value=rows[0].value;for(const row of rows)if(C(row.value,value)>0)value=row.value;
 const active=rows.filter(row=>C(row.value,value)===0);
 let derivative=active[0].directional;for(const row of active)if(C(row.directional,derivative)>0)derivative=row.directional;
 const gradient=active[0].gradient;
 const same=active.every(row=>row.gradient.every((x,k)=>C(x,gradient[k])===0));
 return {value:P(value),active:active.map(row=>row.id),directional_derivative:P(derivative),
   classical_gradient_available:same,gradient:same?gradient.map(P):null,
   active_gradients:active.map(row=>({id:row.id,gradient:row.gradient.map(P)})),
   assumptions:"finite fixed feasible controls and C1 branch values at this point; no parameter-dependent action set or shared-policy relaxation"};
}
const h=x=>A(M(Q(9,8),x),M(Q(1,64),M(M(x,x),x)));
const hp=x=>A(Q(9,8),M(Q(3,64),M(x,x)));
function inverseBounds(rhs){
 if(C(rhs,zero)<0||C(rhs,one)>0)fail("inverse cube RHS");
 const scale=1n<<120n;let lo=0n,hi=scale;
 while(hi-lo>1n){const mid=(lo+hi)>>1n;if(C(h(Q(mid,scale)),rhs)<=0)lo=mid;else hi=mid;}
 const lower=Q(lo,scale),upper=C(h(lower),rhs)===0?lower:Q(hi,scale);
 if(C(h(lower),rhs)>0||C(h(upper),rhs)<0)fail("direct polynomial bracket");
 return[lower,upper];
}
const scaleInterval=(q,b)=>[M(q,b[0]),M(q,b[1])];
const addInterval=(a,b)=>[A(a[0],b[0]),A(a[1],b[1])];
const subtractInterval=(a,b)=>[S(a[0],b[1]),S(a[1],b[0])];
const asInterval=a=>a.map(P);
function verify(){
 let checks=0;const need=(v,m)=>{checks++;if(!v)fail(m);};
 const branches=[
  {id:"left",value:["1","2"],gradient:[["1","4"]]},
  {id:"right",value:["1","2"],gradient:[["-1","4"]]}
 ];
 const plus=envelope(branches,[["1","1"]]),minus=envelope(branches,[["-1","1"]]);
 need(!plus.classical_gradient_available&&plus.active.length===2,"tie has no common classical gradient");
 need(C(read(plus.directional_derivative),Q(1,4))===0&&C(read(minus.directional_derivative),Q(1,4))===0,"both one-sided directions increase");
 need(C(M(read(branches[0].gradient[0]),Q(-1)),read(minus.directional_derivative))!==0,"fixed first tie gradient is wrong in negative direction");
 const finite=[];
 for(const power of[4,8,16,24]){
  const eps=Q(1,1n<<BigInt(power)),base=Q(1,2);
  const point=t=>C(A(base,M(Q(1,4),t)),S(base,M(Q(1,4),t)))>=0?A(base,M(Q(1,4),t)):S(base,M(Q(1,4),t));
  const right=D(S(point(eps),base),eps),left=D(S(point(N(eps)),base),eps),central=D(S(point(eps),point(N(eps))),M(Q(2),eps));
  need(C(right,Q(1,4))===0&&C(left,Q(1,4))===0,"exact directional difference at a tie");
  need(C(central,zero)===0,"centered finite difference hides the cusp");
  finite.push({epsilon:P(eps),positive_direction:P(right),negative_direction:P(left),centered_difference:P(central)});
 }
 const unique=envelope([
  {id:"a",value:["3","4"],gradient:[["-2","3"]]},
  {id:"b",value:["1","2"],gradient:[["7","1"]]}
 ],[["3","1"]]);
 need(unique.classical_gradient_available&&C(read(unique.directional_derivative),Q(-2))===0,"strict finite active branch");
 const common=envelope([{id:"a",value:["1","2"],gradient:[["1","3"]]},{id:"b",value:["1","2"],gradient:[["1","3"]]}],[["-3","1"]]);
 need(common.classical_gradient_available&&C(read(common.gradient[0]),Q(1,3))===0,"coincident first derivatives at a tie");
 const failed=[];
 for(const [name,f]of[
  ["duplicate controls",()=>envelope([branches[0],branches[0]],[["1","1"]])],
  ["out-of-cube",()=>envelope([{id:"a",value:["2","1"],gradient:[["0","1"]]}],[["1","1"]])],
  ["zero denominator",()=>envelope([{id:"a",value:["1","0"],gradient:[["0","1"]]}],[["1","1"]])],
  ["shape mismatch",()=>envelope(branches,[["1","1"],["2","1"]])]
 ]){let got=false;try{f();}catch(e){got=e instanceof Error;}need(got,name);failed.push(name);}
 // Y is Bernoulli(1/2), kappa=1/4. Two samples use unbiased sample variance.
 const trueCE=Q(7,16),CE00=zero,CE11=one,CEmixed=Q(3,8);
 const meanCE=A(M(Q(1,4),CE00),A(M(Q(1,4),CE11),M(Q(1,2),CEmixed)));
 need(C(meanCE,trueCE)===0,"unbiased CE before inverse");
 const u=inverseBounds(trueCE),u1=inverseBounds(one),um=inverseBounds(CEmixed);
 for(const [rhs,bounds]of[[trueCE,u],[one,u1],[CEmixed,um]]){
  need(C(h(bounds[0]),rhs)<=0&&C(h(bounds[1]),rhs)>=0,"full exact inverse bracket");
  need(C(S(bounds[1],bounds[0]),Q(1,1n<<120n))<=0,"120-bit enclosure width");
 }
 const plugin=addInterval(scaleInterval(Q(1,4),u1),scaleInterval(Q(1,2),um));
 const pluginBias=subtractInterval(plugin,u);
 need(C(pluginBias[1],zero)<0,"unbiased CE plus inverse is strictly biased");
 // At p=1/2 the batch expectation derivative is u1, whereas dU/dp=1/h'(U).
 const trueDerivative=[D(one,hp(u[1])),D(one,hp(u[0]))];
 const derivativeBias=subtractInterval(u1,trueDerivative);
 need(C(derivativeBias[1],zero)<0,"unbiased sample score differentiates plugin expectation, not true NDU");
 const oneSample=scaleInterval(Q(1,2),u1),oneSampleBias=subtractInterval(oneSample,u);
 need(C(oneSampleBias[0],zero)>0,"one sample empirical variance zero has different positive objective bias");
 const ordinaryRewardBias=subtractInterval([one,one],trueDerivative);
 need(C(ordinaryRewardBias[0],zero)>0,"ordinary terminal reward score misses recursive risk and inverse derivative");
 const gradientCE=A(Q(3,4),M(Q(1,2),Q(1,2)));
 need(C(gradientCE,one)===0,"true CE derivative at p=1/2");
 const wrongBiasedVarianceMean=A(M(Q(1,4),one),M(Q(1,2),Q(7,16)));
 need(C(S(wrongBiasedVarianceMean,trueCE),Q(1,32))===0,"two-sample variance normalized by sample count adds CE bias");
 return{schema:"hepta.finite-control-ties-and-sampling-bias.v1",passed:true,checks,
  fixed_control_envelope:{positive_direction:plus,negative_direction:minus,unique,common_gradient:common,exact_finite_differences:finite},
  sample_law:{kind:"two independent Bernoulli outputs",p:["1","2"],kappa:["1","4"],outcomes:[
   {sample:"00",probability:["1","4"],unbiased_variance:["0","1"],CE:P(CE00)},
   {sample:"11",probability:["1","4"],unbiased_variance:["0","1"],CE:P(CE11)},
   {sample:"01 or 10",probability:["1","2"],unbiased_variance:["1","2"],CE:P(CEmixed)}]},
  exact_mean_CE:P(meanCE),true_CE:P(trueCE),
  inverse_intervals_120bit:{true_NDU:asInterval(u),inverse_one:asInterval(u1),inverse_mixed_CE:asInterval(um)},
  plug_in_objective_interval:asInterval(plugin),plug_in_objective_bias_interval:asInterval(pluginBias),
  true_gradient_interval:asInterval(trueDerivative),plug_in_gradient_interval:asInterval(u1),
  plug_in_gradient_bias_interval:asInterval(derivativeBias),
  one_sample_objective_bias_interval:asInterval(oneSampleBias),
  ordinary_terminal_reward_score_gradient_bias_interval:asInterval(ordinaryRewardBias),
  expected_rejections:failed,
  full_actual_decoder_native_execution:false,unbiased_learned_critic_or_Monte_Carlo_inverse_claim:false,
  no_change_to_frozen_R3:true,H_calls:0,ref_changes:0};
}
return{envelope,verify};
}
