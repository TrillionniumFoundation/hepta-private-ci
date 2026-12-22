function verifyPhysicalClockExact(input,I){
"use strict";
let checks=0,inverseCalls=0,inverseComparisons=0;
const need=(v,m)=>{checks++;if(!v)throw Error("physical clock exact: "+m);};
need(I.pinText(input.proof).git_blob==="7a35f23e86f43e6d65611864b34b8fcaa62ddbb5","complete fixed proof");
need(I.pinText(input.protocol).git_blob==="c0f7f83b75352d40751b8c128b25117f60d0c632","complete fixed finite protocol");
const P=JSON.parse(input.protocol);
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b)[a,b]=[b,a%b];return a;}
function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero rational denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return{n:n/g,d:d/g};}
const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>Q(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>Q(a.n*b.n,a.d*b.d),div=(a,b)=>Q(a.n*b.d,a.d*b.n),sq=a=>mul(a,a);
const cmp=(a,b)=>{const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;},eq=(a,b)=>cmp(a,b)===0,le=(a,b)=>cmp(a,b)<=0,lt=(a,b)=>cmp(a,b)<0;
const parse=a=>Q(a[0],a[1]),show=a=>[a.n.toString(),a.d.toString()],one=Q(1),zero=Q(0),half=Q(1,2);
const k=x=>add(div(x,Q(8)),div(mul(sq(x),x),Q(64))),h=(dt,x)=>add(x,mul(dt,k(x)));
const sum=a=>a.reduce(add,zero),m=Q(1,8),Lk=Q(11,64);
function moments(p,y){
 need(p.length===y.length&&p.every(q=>le(zero,q))&&eq(sum(p),one),"complete unit probability law");
 const mean=sum(p.map((q,j)=>mul(q,y[j]))),second=sum(p.map((q,j)=>mul(q,sq(y[j]))));
 return{mean,variance:sub(second,sq(mean))};
}
function CE(p,y,lambda){const z=moments(p,y);return{...z,value:sub(z.mean,mul(lambda,z.variance))};}
function invert(dt,rhs){
 inverseCalls++;const scale=1n<<BigInt(P.inverse_bits),tau=Q(1,scale);
 need(le(h(dt,zero),rhs)&&le(rhs,h(dt,one)),"exact inverse input bracket");
 let lo=0n,hi=scale;
 while(hi-lo>1n){
  const mid=(lo+hi)/2n,c=cmp(h(dt,Q(mid,scale)),rhs);inverseComparisons++;
  if(c===0){lo=mid;hi=mid;break;}
  if(c<0)lo=mid;else hi=mid;
 }
 const lower=Q(lo,scale),upper=Q(hi,scale);
 need(le(h(dt,lower),rhs)&&le(rhs,h(dt,upper)),"whole rational inverse enclosure");
 need(le(sub(upper,lower),tau),"fixed inverse width");
 return{lower,upper,tau};
}
const cube=[];
for(const interval of P.intervals){
 const ell=parse(interval.lower),upper=parse(interval.upper),D=sub(upper,ell),points=P.value_fraction_indices.map(j=>add(ell,mul(D,Q(j,2))));
 for(const l0 of P.risk_coefficients)for(const p0 of P.first_probabilities)for(const y0 of points)for(const y1 of points){
  const lambda=parse(l0),p=[parse(p0),sub(one,parse(p0))],ys=[y0,y1],z=CE(p,ys,lambda);
  need(le(mul(Q(2),mul(lambda,D)),one),"registered interval monotonicity range");
  need(le(zero,z.variance)&&eq(z.variance,mul(mul(p[0],p[1]),sq(sub(y1,y0)))),"exact complete two-point variance");
  need(le(ell,z.value)&&le(z.value,upper),"CE invariant interval");
  const shifted=sub(z.mean,ell);
  need(le(z.variance,mul(shifted,sub(D,shifted))),"sharp interval variance bound");
  const deriv=ys.map((y,j)=>mul(p[j],sub(one,mul(Q(2),mul(lambda,sub(y,z.mean))))));
  need(deriv.every(a=>le(zero,a))&&eq(sum(deriv),one),"nonnegative value derivatives with row sum one");
  const move=Q(1,8),translated=CE(p,ys.map(y=>add(y,move)),lambda);
  need(eq(translated.value,add(z.value,move))&&eq(translated.variance,z.variance),"unconditional translation identity");
  for(let j=0;j<2;j++){
   const changed=ys.slice(),next=add(changed[j],div(D,Q(4)));
   if(le(next,upper)){changed[j]=next;need(le(z.value,CE(p,changed,lambda).value),"actual finite coordinate increase preserves CE");}
  }
  const timeRows=[];
  for(const dt0 of P.steps)for(const rewardIndex of P.reward_interpolation_indices){
   const dt=parse(dt0),rate=add(k(ell),mul(sub(k(upper),k(ell)),Q(rewardIndex,2))),rhs=add(z.value,mul(dt,rate));
   need(le(h(dt,ell),rhs)&&le(rhs,h(dt,upper)),"implicit step has its entire image inside the interval");
   need(le(mul(D,add(one,mul(m,dt))),sub(h(dt,upper),h(dt,ell))),"cubic inverse slope bound on signed interval");
   timeRows.push({dt:show(dt),reward:show(rate),rhs:show(rhs),h_lower:show(h(dt,ell)),h_upper:show(h(dt,upper))});
  }
  cube.push({interval:[show(ell),show(upper)],lambda:show(lambda),probabilities:p.map(show),values:ys.map(show),mean:show(z.mean),variance:show(z.variance),CE:show(z.value),value_derivatives:deriv.map(show),time_rows:timeRows});
 }
}
need(cube.length===162,"entire frozen invariant interval grid");
const counterLambda=Q(3,4),counterP=[Q(3,4),Q(1,4)],before=CE(counterP,[zero,Q(15,16)],counterLambda),after=CE(counterP,[zero,one],counterLambda);
need(eq(before.value,Q(1815,16384))&&eq(after.value,Q(1792,16384))&&eq(sub(after.value,before.value),Q(-23,16384)),"explicit loss of monotonicity past sharp threshold");
const highDerivative=mul(Q(1,4),sub(one,mul(Q(2),mul(counterLambda,sub(one,after.mean)))));
need(eq(highDerivative,Q(-1,32)),"negative high-outcome derivative at threshold counterexample");
const varianceScaling=[],spatial=[],lambda=Q(1,4),sigma=Q(1,4),base=half,signProb=[half,half];
for(const n of P.diffusion_scale_exponents){
 const dt=Q(1,4n**BigInt(n)),sqrtDt=Q(1,2n**BigInt(n)),amplitude=mul(sigma,sqrtDt),ys=[sub(base,amplitude),add(base,amplitude)],z=moments(signProb,ys),rate=Q(41,512);
 need(ys.every(y=>le(zero,y)&&le(y,one)),"whole finite diffusion support in value cube");
 need(eq(z.mean,base)&&eq(z.variance,div(dt,Q(16))),"exact diffusive variance scales once");
 need(le(zero,rate)&&le(rate,k(one)),"proper running reward bound");
 const correct=sub(add(z.mean,mul(dt,rate)),mul(lambda,z.variance)),extra=sub(add(z.mean,mul(dt,rate)),mul(mul(lambda,dt),z.variance)),inflated=sub(add(z.mean,mul(dt,rate)),div(mul(lambda,z.variance),dt));
 need(eq(correct,h(dt,base)),"correct variance scaling exact constant local value");
 const extraResidual=sub(extra,h(dt,base)),inflatedResidual=sub(inflated,h(dt,base));
 need(eq(extraResidual,div(mul(dt,sub(one,dt)),Q(64)))&&eq(inflatedResidual,div(sub(dt,one),Q(64))),"both wrong variance scale residuals exact");
 if(n>0)need(lt(zero,extraResidual)&&lt(inflatedResidual,zero),"wrong scales change local value in opposite directions");
 const right=invert(dt,correct),wrongExtra=invert(dt,extra),wrongInflated=invert(dt,inflated);
 need(eq(right.lower,base)&&eq(right.upper,base),"exact correct implicit root");
 varianceScaling.push({exponent:n,dt:show(dt),values:ys.map(show),mean:show(z.mean),variance:show(z.variance),reward:show(rate),correct_rhs:show(correct),extra_delta_risk_residual:show(extraResidual),risk_over_delta_residual:show(inflatedResidual),correct_inverse:[show(right.lower),show(right.upper)],extra_delta_inverse:[show(wrongExtra.lower),show(wrongExtra.upper)],risk_over_delta_inverse:[show(wrongInflated.lower),show(wrongInflated.upper)]});
 const beta=Q(1,8),linear=Q(1,4),quadratic=Q(1,8),phi=x=>add(base,add(mul(linear,x),mul(quadratic,sq(x))));
 const xs=[sub(mul(beta,dt),amplitude),add(mul(beta,dt),amplitude)],v=xs.map(phi),mom=moments(signProb,v),A=Q(5,128),Gamma=Q(1,256),spatialReward=Q(27,1024);
 need(v.every(y=>le(zero,y)&&le(y,one)),"nonconstant spatial witness whole support");
 need(eq(mom.mean,add(base,add(mul(A,dt),div(sq(dt),Q(512))))),"nonconstant mean exact second-order term");
 const varianceExpected=add(div(dt,Q(256)),add(div(sq(dt),Q(1024)),div(mul(sq(dt),dt),Q(16384))));
 need(eq(mom.variance,varianceExpected),"nonconstant spatial variance full cubic expression");
 need(eq(sub(add(A,spatialReward),add(k(base),mul(lambda,Gamma))),zero),"correct diffusion PDE sign locally cancels");
 const spatialRhs=sub(add(mom.mean,mul(dt,spatialReward)),mul(lambda,mom.variance)),residual=sub(spatialRhs,h(dt,base)),expected=mul(div(sub(Q(112),dt),Q(65536)),sq(dt));
 need(eq(residual,expected)&&lt(zero,residual)&&le(residual,mul(Q(7,4096),sq(dt))),"full local order-two residual with variance correction");
 const inv=invert(dt,spatialRhs),c=div(one,add(one,mul(m,dt))),upperError=mul(c,mul(Q(7,4096),sq(dt)));
 need(le(base,inv.lower)&&le(sub(inv.upper,base),add(upperError,inv.tau)),"implicit inverse preserves residual contraction with explicit rounding allowance");
 spatial.push({exponent:n,dt:show(dt),states:xs.map(show),values:v.map(show),mean:show(mom.mean),variance:show(mom.variance),A_phi:show(A),Gamma:show(Gamma),reward:show(spatialReward),rhs:show(spatialRhs),rhs_minus_h_base:show(residual),inverse:[show(inv.lower),show(inv.upper)],value_error_upper_bound:show(upperError),inverse_grid_tolerance:show(inv.tau)});
}
const regularity=[],v0=Q(1,4),r0=k(v0),T=Q(1,256),minValue=Q(1023,4096),maxReward=add(Q(3,32),k(v0));
need(eq(maxReward,Q(513,4096))&&le(maxReward,k(one))&&lt(zero,minValue),"C1 counterexample preserves interval and running reward constraints");
let previousRatio=zero;
for(const n of P.regularity_exponents){
 const dt=Q(1,4n**BigInt(n)),deltaPower=Q(1,8n**BigInt(n)),next=sub(v0,deltaPower),rhs=add(next,mul(dt,r0)),residual=sub(rhs,h(dt,v0)),inv=invert(dt,rhs);
 need(le(dt,T)&&le(minValue,next)&&le(next,v0),"complete C1 counterexample interval");
 need(eq(residual,neg(deltaPower)),"exact order-three-halves local residual");
 const lowerDifference=div(deltaPower,add(one,mul(Lk,dt))),upperDifference=div(deltaPower,add(one,mul(m,dt))),ratio=div(lowerDifference,sq(dt));
 need(eq(ratio,div(Q(2n**BigInt(n)),add(one,mul(Lk,dt))))&&lt(previousRatio,ratio),"order-two residual ratio lower bound increases");
 previousRatio=ratio;
 need(le(sub(v0,upperDifference),add(inv.lower,inv.tau))&&le(inv.upper,add(sub(v0,lowerDifference),inv.tau)),"full inverse enclosure agrees with sharp local Lipschitz bounds");
 need(lt(inv.upper,v0),"actual implicit residual is nonzero");
 regularity.push({exponent:n,dt:show(dt),value_at_zero:show(v0),value_at_delta:show(next),reward_at_zero:show(r0),rhs:show(rhs),rhs_minus_h_value_at_zero:show(residual),inverse:[show(inv.lower),show(inv.upper)],value_loss_lower:show(lowerDifference),value_loss_upper:show(upperDifference),loss_over_delta_squared_lower:show(ratio),inverse_tolerance:show(inv.tau)});
}
const errorRows=[],E=Q(3,7);
for(const n of P.uniform_error_counts){
 const dt=Q(1,n),c=div(one,add(one,mul(m,dt)));let error=zero,cPower=one;
 for(let j=0;j<n;j++){error=mul(c,add(error,mul(E,sq(dt))));cPower=mul(cPower,c);}
 const exact=mul(div(mul(E,dt),m),sub(one,cPower));
 need(eq(error,exact)&&le(error,mul(E,dt)),"complete geometric propagation equals uniform first-order bound");
 errorRows.push({steps:n,dt:show(dt),E:show(E),m:show(m),step_contraction:show(c),propagated_error:show(error),closed_form:show(exact),ET_delta_bound:show(mul(E,dt))});
}
const mesh=P.nonuniform_steps.map(parse);
need(eq(sum(mesh),one),"whole nonuniform horizon");
let backward=zero;for(const dt of mesh.slice().reverse())backward=div(add(backward,mul(E,sq(dt))),add(one,mul(m,dt)));
let forward=zero,product=one;
for(const dt of mesh){product=div(product,add(one,mul(m,dt)));forward=add(forward,mul(mul(E,sq(dt)),product));}
need(eq(backward,forward)&&le(backward,mul(E,mesh.reduce((a,b)=>cmp(a,b)>0?a:b))),"independent forward/backward nonuniform error formula");
return{schema:"hepta.physical-clock.exact-result.v1",passed:true,checks,inverse_calls:inverseCalls,inverse_comparisons:inverseComparisons,input_pins:{proof:I.pinText(input.proof),protocol:I.pinText(input.protocol)},invariant_interval_rows:cube.length,invariant_time_rows:cube.reduce((n,r)=>n+r.time_rows.length,0),cube_rows:cube,sharp_monotonicity_counterexample:{lambda:show(counterLambda),probabilities:counterP.map(show),before:show(before.value),after:show(after.value),change:show(sub(after.value,before.value)),high_value_derivative:show(highDerivative)},variance_scaling_rows:varianceScaling,nonconstant_spatial_rows:spatial,C1_time_regularity_rows:regularity,uniform_error_rows:errorRows,nonuniform_error:{mesh:mesh.map(show),E:show(E),backward:show(backward),forward:show(forward),max_step_bound:show(mul(E,mesh.reduce((a,b)=>cmp(a,b)>0?a:b)))},scope:{exact_arithmetic:true,finite_checks_not_uniform_proof:true,H:0,Python:0,models:0,foundation_encoders:0,HIA:0,optimizers:0,old_registration_changes:0}};
}
