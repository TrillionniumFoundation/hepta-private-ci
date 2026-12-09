"use strict";

function prefixScoreReference(){
  function gcd(a,b){return b===0n?(a<0n?-a:a):gcd(b,a%b);}
  class F{constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);this.n=n/g;this.d=d/g;}
  a(x){return new F(this.n*x.d+this.d*x.n,this.d*x.d)}s(x){return new F(this.n*x.d-this.d*x.n,this.d*x.d)}
  m(x){return new F(this.n*x.n,this.d*x.d)}v(x){return new F(this.n*x.d,this.d*x.n)}
  eq(x){return this.n===x.n&&this.d===x.d}toJSON(){return this.n+"/"+this.d}}
  const f=(n,d=1)=>new F(n,d),zero=f(0),one=f(1),theta=f(3,4),p=f(1,3),phi=f(0),three=()=>[zero,zero,zero];
  const vadd=(a,b)=>a.map((x,i)=>x.a(b[i])),times=(a,c)=>a.map(x=>x.m(c));
  const path=[];let mean=zero,sumMass=zero;
  for(const hit of [false,true])for(const u of (hit?[0]:[-1,1]))for(const y of [0,1]){
    const state=hit?f(1,2):theta.a(f(u,8)), pr=state.a(phi),py=y?pr:one.s(pr);
    const w=(hit?p:one.s(p).m(f(1,2))).m(py);
    const conditionalScore=y?one.v(pr):f(-1).v(one.s(pr));
    const hitScore=hit?one.v(p):f(-1).v(one.s(p));
    const score=[hit?zero:conditionalScore,hitScore,conditionalScore];
    path.push({w,y,score});sumMass=sumMass.a(w);mean=mean.a(w.m(f(y)));
  }
  if(!sumMass.eq(one)||!mean.eq(f(2,3)))throw Error("path law differs");
  let roots=0,q=zero,full=three(),own=three(),detached=three();
  for(const l of path)for(const r of path){
    const w=l.w.m(r.w),b=Number(l.y===r.y),x=f(5-l.y-r.y+b,6),S=vadd(l.score,r.score);
    const loo=vadd(times(l.score,f(b-l.y,6)),times(r.score,f(b-r.y,6)));
    q=q.a(w.m(x));full=vadd(full,times(S,w.m(x)));own=vadd(own,times(loo,w));
    detached=vadd(detached,times([zero,S[1],S[2]],w.m(x)));roots++;
  }
  const analyticQ=f(2,3).a(one.s(mean).m(one.s(mean)).v(f(3)));
  const analytic=times([one.s(p),f(1,2).s(theta),one],f(-2,3).m(one.s(mean)));
  if(roots!==36||!q.eq(f(19,27))||!q.eq(analyticQ)||
     !full.every((x,i)=>x.eq(analytic[i])&&x.eq(own[i]))||detached[0].eq(analytic[0]))throw Error("gradient witness failed");
  return {schema:"hepta.generator-policy-prefix.independent-exact-reference.v1",status:"passed",
    variables:["encoder_survivor_state_theta","hit_probability_p","actor_intercept_phi"],point:[theta,p,phi],paths:path.length,root_worlds:roots,
    output_probability:mean,proper_reciprocal_mean:q,closed_form_gradient:analytic,full_likelihood_gradient:full,
    own_excluded_gradient:own,missing_policy_input_gradient:detached,
    scope:"finite illustrative law, no claim of a Brownian first-passage or native Hepta qualification",neural_calls:0,new_random_draws:0,optimizer_updates:0,provider_calls:0};
}

module.exports={prefixScoreReference};
if(require.main===module) process.stdout.write(JSON.stringify(prefixScoreReference(),null,2)+"\n");
