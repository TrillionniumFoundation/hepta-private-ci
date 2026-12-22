function verifyFiniteTreeTotalGradient(input,I){
"use strict";
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error("finite total-gradient check: "+m);};
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
need(pins.core.git_blob==="b65c2081714fc07dc75fe94e8bc55b16b0ed3320","whole frozen core");
need(pins.finiteProof.git_blob==="ff91bf0378059ce39be377721ef6d3e8669b5903","actual prior finite proof");
const C=eval("("+input.core+")")(),F=eval("("+input.fixtures+")");
const D=4,z=()=>Array(D).fill(0);
const dual=(v,d)=>({v,d:d===undefined?z():d.slice()});
const add=(a,b)=>dual(a.v+b.v,a.d.map((u,k)=>u+b.d[k]));
const neg=a=>dual(-a.v,a.d.map(v=>-v)),sub=(a,b)=>add(a,neg(b));
const mul=(a,b)=>dual(a.v*b.v,a.d.map((u,k)=>u*b.v+a.v*b.d[k]));
const div=(a,b)=>dual(a.v/b.v,a.d.map((u,k)=>(u*b.v-a.v*b.d[k])/(b.v*b.v)));
const exp=a=>{const e=Math.exp(a.v);return dual(e,a.d.map(u=>e*u));};
function independentForward(tree,arm){
 const nodes=Object.fromEntries(tree.nodes.map(n=>[n.id,n])),cache={};
 function evalNode(id){
  if(cache[id])return cache[id];const n=nodes[id];
  if(n.kind==="leaf")return cache[id]=dual(n.value,n.derivative);
  let w;
  if(n.law.kind==="weights")w=n.law.values.map((v,j)=>dual(v,n.law.jacobian[j]));
  else{
   const ex=n.law.logits.map((v,j)=>exp(dual(v,n.law.jacobian[j]))),sum=ex.reduce(add,dual(0));
   const floor=n.law.floors||ex.map(()=>0),scale=1-floor.reduce((a,b)=>a+b,0);
   w=ex.map((v,j)=>add(dual(floor[j]),mul(dual(scale),div(v,sum))));
  }
  const W=w.reduce(add,dual(0)),p=w.map(v=>div(v,W)),y=n.children.map(evalNode);
  const mu=p.map((q,j)=>mul(q,y[j])).reduce(add,dual(0));
  if(arm==="mean")return cache[id]=mu;
  const second=p.map((q,j)=>mul(q,mul(y[j],y[j]))).reduce(add,dual(0));
  const rhs=sub(mu,mul(dual(1/4),sub(second,mul(mu,mu))));
  let u=rhs.v;for(let k=0;k<18;k++)u-=(9*u/8+u*u*u/64-rhs.v)/(9/8+3*u*u/64);
  need(Math.abs(9*u/8+u*u*u/64-rhs.v)<4e-15,"independent Newton inverse residual");
  return cache[id]=dual(u,rhs.d.map(v=>v/(9/8+3*u*u/64)));
 }
 return tree.roots.map(r=>mul(dual(r.weight),evalNode(r.id))).reduce(add,dual(0));
}
const rows=[],points=[[0,0,0,0],[0.1,-0.2,0.3,0.25],[-0.3,0.2,-0.1,-0.5]],steps=[2**-12,2**-16,2**-20];
let maxDual=0,maxScore=0,maxFD=0,totalPaths=0;
for(const fixture of["shared","partition","rational"])for(const theta of points){
 if(fixture==="rational"&&theta[0]!==0)continue;
 for(const arm of["mean","ndu"]){
  const tree=F(theta,fixture),r=C.sharedGradient(tree,D,arm),d=independentForward(tree,arm),lr=C.exactPathScoreExpectation(tree,D,arm);
  const dualError=Math.max(...r.gradient.map((v,k)=>Math.abs(v-d.d[k]))),scoreError=Math.max(...r.gradient.map((v,k)=>Math.abs(v-lr.gradient[k])));
  need(Math.abs(r.forward.value-d.v)<=4e-15&&dualError<4e-13,"independent dual and reverse agree");
  need(scoreError<4e-13,"complete path-score expectation and reverse agree");
  maxDual=Math.max(maxDual,dualError);maxScore=Math.max(maxScore,scoreError);totalPaths+=lr.path_count;
  if(fixture!=="rational")need(Math.abs(r.gradient[3])<1e-13,"common logit shift / common mass scale gives zero");
  const fd=[];
  for(let k=0;k<D;k++)for(const epsilon of steps){
   const lo=theta.slice(),hi=theta.slice();lo[k]-=epsilon;hi[k]+=epsilon;
   const lower=C.evaluate(F(lo,fixture),arm).value,upper=C.evaluate(F(hi,fixture),arm).value;
   const estimate=(upper-lower)/(2*epsilon),error=Math.abs(estimate-r.gradient[k]);
   const allowance=epsilon===steps[0]?2e-6:epsilon===steps[1]?1e-7:2e-8;
   need(error<allowance,"registered central difference comparison");
   maxFD=Math.max(maxFD,error);fd.push({parameter:k,epsilon,estimate,analytic:r.gradient[k],absolute_error:error,tolerance:allowance});
  }
  rows.push({fixture,theta,arm,value:r.forward.value,reverse:r.gradient,independent_dual:d.d,path_score_expectation:lr.gradient,
   dual_absolute_error:dualError,score_absolute_error:scoreError,complete_path_count:lr.path_count,finite_differences:fd});
 }
}
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
function Q(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}need(b!==0n,"nonzero exact denominator");const g=gcd(a,b);return[a/g,b/g];}
const qa=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),qn=a=>[-a[0],a[1]],qs=(a,b)=>qa(a,qn(b));
const qm=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),qd=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),eq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
const lt=(a,b)=>a[0]*b[1]<b[0]*a[1],le=(a,b)=>!lt(b,a),abs=a=>a[0]<0n?qn(a):a,pair=a=>a.map(String),num=a=>Number(a[0])/Number(a[1]);
const zero=Q(0),one=Q(1),half=Q(1,2),quarter=Q(1,4);
const sumq=xs=>xs.reduce(qa,zero),sq=a=>qm(a,a),h=u=>qa(qm(Q(9,8),u),qd(qm(sq(u),u),Q(64))),hp=u=>qa(Q(9,8),qm(Q(3,64),sq(u)));
function exactLocal(y,p,dy,dp,u){
 const mu=sumq(p.map((v,j)=>qm(v,y[j]))),second=sumq(p.map((v,j)=>qm(v,sq(y[j])))),variance=qs(second,sq(mu)),ce=qs(mu,qm(quarter,variance));
 need(eq(h(u),ce),"exact rational inverse point");
 const A=y.map((v,j)=>qd(qm(p[j],qs(one,qd(qs(v,mu),Q(2)))),hp(u)));
 const B=y.map(v=>qd(qs(qm(qa(one,qd(mu,Q(2))),v),qd(sq(v),Q(4))),hp(u)));
 const vy=sumq(A.map((v,j)=>qm(v,dy[j]))),vp=sumq(B.map((v,j)=>qm(v,dp[j])));
 return {u,mu,variance,ce,A,B,dy:vy,dp:vp,total:qa(vy,vp)};
}
const old=exactLocal([Q(227,512),Q(355,512)],[half,half],[one,Q(-2)],[Q(-1),one],half);
need(eq(old.dy,Q(-104,291))&&eq(old.dp,Q(64,291))&&eq(old.total,Q(-40,291)),"known exact dy plus dp fixture");
need(!eq(old.dy,old.total)&&!eq(old.dp,old.total),"each omitted path is caught");
const a=Q(227,512),b=Q(355,512),dd=Q(1,16),center=qa(h(a),qd(sq(dd),Q(4)));
const child=exactLocal([qs(center,dd),qa(center,dd)],[half,half],[Q(1,3),Q(-2,5)],[Q(-1),one],a);
const root=exactLocal([a,b],[half,half],[child.total,Q(3,7)],[Q(2),Q(-2)],half);
const numeric=C.sharedGradient(F([0,0,0,0],"rational"),4,"ndu");
need(Math.abs(numeric.gradient[0]-num(root.total))<2e-15,"complete two-level rational derivative matches executable reverse");
const noDpChild=exactLocal([qs(center,dd),qa(center,dd)],[half,half],[Q(1,3),Q(-2,5)],[zero,zero],a);
const noDpRoot=exactLocal([a,b],[half,half],[noDpChild.total,Q(3,7)],[zero,zero],half);
need(!eq(noDpRoot.total,root.total),"nested frozen-p mutant differs");
const inverseBits=104n,den=1n<<inverseBits;
let comparisons=0;
function inv(rhs){
 let low=0n,high=den;
 const cmp=k=>{comparisons++;return (72n*k*den*den+k*k*k)*rhs[1]-rhs[0]*(64n*den*den*den);};
 while(low<high){const mid=(low+high+1n)>>1n;if(cmp(mid)<=0n)low=mid;else high=mid-1n;}
 const l=Q(low,den);return[l,cmp(low)===0n?l:Q(low+1n,den)];
}
function ceAt(y,p){
 const mu=sumq(y.map((v,j)=>qm(p[j],v))),v=qs(sumq(y.map((v,j)=>qm(p[j],sq(v)))),sq(mu));
 return qs(mu,qm(quarter,v));
}
function intervalAt(t){
 const ys=[qa(qs(center,dd),qd(t,Q(3))),qa(qa(center,dd),qm(Q(-2,5),t))],p=[qs(half,t),qa(half,t)];
 need(ys.every(v=>le(zero,v)&&le(v,one))&&p.every(v=>lt(zero,v)),"exact perturbed child cube/positive law");
 const ci=inv(ceAt(ys,p)),right=qa(b,qm(Q(3,7),t)),rp=[qa(half,qm(Q(2),t)),qs(half,qm(Q(2),t))];
 need(le(zero,right)&&le(right,one)&&rp.every(v=>lt(zero,v)),"exact perturbed root domain");
 return[inv(ceAt([ci[0],right],rp))[0],inv(ceAt([ci[1],right],rp))[1]];
}
const exactFD=[];
for(const power of[8,12,16,20]){
 const e=Q(1,1n<<BigInt(power)),lo=intervalAt(qn(e)),hi=intervalAt(e);
 const bracket=[qd(qs(hi[0],lo[1]),qm(Q(2),e)),qd(qs(hi[1],lo[0]),qm(Q(2),e))];
 const tol=qm(Q(64),sq(e));
 need(le(abs(qs(bracket[0],root.total)),tol)&&le(abs(qs(bracket[1],root.total)),tol),"exact inverse-interval finite difference is close at frozen step");
 exactFD.push({epsilon:pair(e),central_difference_interval:bracket.map(pair),analytic:pair(root.total),finite_checked_tolerance:pair(tol),uniform_error_theorem_claimed:false});
}
const r=[half,Q(1,8),Q(1,8),Q(1,8),Q(1,8)],floors=Array(5).fill(Q(1,16)),scale=Q(11,16),q=r.map((v,j)=>qa(floors[j],qm(scale,v))),y=[zero,quarter,half,Q(3,4),one];
const mu=sumq(q.map((v,j)=>qm(v,y[j]))),B=y.map(v=>qs(qm(qa(one,qd(mu,Q(2))),v),qd(sq(v),Q(4))));
const rMean=sumq(r.map((v,j)=>qm(v,B[j]))),qMean=sumq(q.map((v,j)=>qm(v,B[j])));
const correct=r.map((v,j)=>qm(qm(scale,v),qs(B[j],rMean))),wrong=r.map((v,j)=>qm(qm(scale,v),qs(B[j],qMean)));
need(eq(sumq(correct),zero)&&!eq(sumq(wrong),zero),"coverage simplex wrong-centering mutant violates common-shift invariance");
const omittedScale=r.map((v,j)=>qm(v,qs(B[j],rMean)));
need(correct.some((v,j)=>!eq(v,omittedScale[j])),"coverage scale omission caught");
const normalizedWeights=[Q(1),Q(2)],W=Q(3),pp=normalizedWeights.map(v=>qd(v,W)),vv=[Q(1,4),Q(3,4)];
const mm=sumq(pp.map((v,j)=>qm(v,vv[j]))),bb=vv.map(v=>qs(qm(qa(one,qd(mm,Q(2))),v),qd(sq(v),Q(4)))),avg=sumq(pp.map((v,j)=>qm(v,bb[j])));
const proper=sumq(bb.map((v,j)=>qm(qd(qs(v,avg),W),normalizedWeights[j]))),bad=sumq(bb.map((v,j)=>qm(v,normalizedWeights[j])));
need(eq(proper,zero)&&!eq(bad,zero),"raw weight normalization mutation caught");
const rejection=[];
function rejected(name,modify){
 const t=F([0,0,0,0],"shared");modify(t);let error=null;try{C.sharedGradient(t,4);}catch(e){error=String(e.message);}need(error!==null,"reject "+name);rejection.push({name,error});
}
rejected("cycle",t=>{t.nodes.find(n=>n.id==="i0").children[0]="r0";});
rejected("duplicate public information key",t=>{t.nodes.find(n=>n.id==="r1").publicKey="external-observable-root-0";});
rejected("negative probability weight",t=>{t.nodes.find(n=>n.id==="i1").law.values[0]=-1;});
rejected("utility outside domain",t=>{t.nodes[0].value=1.01;});
rejected("missing shared Jacobian",t=>{delete t.nodes[0].derivative;});
rejected("external roots not normalized",t=>{t.roots[0].weight=1;});
const stepMutant={parameter:["1","4"],serialized_utility_local_constant:["0","1"],true_serialized_derivative:["0","1"],straight_through_derivative_at_zero:["8","9"],new_frozen_protocol_defect_claimed:false};
need(!eq(zero,Q(8,9)),"integer utility straight-through is not true derivative");
return {schema:"hepta.finite-tree-total-gradient-check.v1",passed:true,checks,input_pins:pins,
 numeric_scope:"Independent finite reference calculations, not native model or encoder execution.",
 independent_methods:["reverse graph accumulation","dual forward using second moment and Newton inverse","complete path-score expectation","centered parameter differences","exact rational point derivatives and 104-bit inverse intervals"],
 numeric_summary:{cases:rows.length,total_complete_paths:totalPaths,max_dual_error:maxDual,max_score_error:maxScore,max_finite_difference_error:maxFD},numeric_rows:rows,
 exact_local:{value_path:pair(old.dy),probability_path:pair(old.dp),complete:pair(old.total)},
 exact_nested:{child:pair(child.total),root:pair(root.total),frozen_probability_mutant:pair(noDpRoot.total),finite_differences:exactFD,inverse_grid_bits:104,inverse_comparisons:comparisons},
 coverage_counterexample:{r:r.map(pair),q:q.map(pair),CE_logit_gradient:correct.map(pair),wrong_q_centered_gradient:wrong.map(pair),wrong_common_shift_derivative:pair(sumq(wrong)),omitted_scale_gradient:omittedScale.map(pair)},
 raw_weight_normalization_counterexample:{correct_scale_derivative:pair(proper),omitted_normalization_derivative:pair(bad)},
 integer_serialization_counterexample:stepMutant,expected_rejections:rejection,
 exact_conditional_values_required_for_score_estimator:true,learned_critic_unbiasedness_claimed:false,
 actual_model_training_or_NDU_gain_claimed:false,foundation_forward_or_VJP_calls:0,H_calls:0,ref_changes:0};
}