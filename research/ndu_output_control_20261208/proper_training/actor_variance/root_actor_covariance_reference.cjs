"use strict";

function actorPairReference() {
  function gcd(a,b){return b===0n?(a<0n?-a:a):gcd(b,a%b);}
  class F{
    constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);this.n=n/g;this.d=d/g;}
    plus(v){return new F(this.n*v.d+v.n*this.d,this.d*v.d);}
    minus(v){return new F(this.n*v.d-v.n*this.d,this.d*v.d);}
    times(v){return new F(this.n*v.n,this.d*v.d);}
    over(v){return new F(this.n*v.d,this.d*v.n);}
    eq(v){return this.n===v.n&&this.d===v.d;}
    ge0(){return this.n>=0n;}
    toJSON(){return `${this.n}/${this.d}`;}
  }
  const f=(a,b=1)=>new F(a,b),z=f(0),one=f(1),zero=()=>[z,z],mz=()=>[zero(),zero()];
  const vplus=(a,b)=>a.map((x,i)=>x.plus(b[i])),vt=(a,k)=>a.map(x=>x.times(k));
  const plus=(a,b)=>a.map((row,i)=>vplus(row,b[i])),mt=(a,k)=>a.map(row=>vt(row,k));
  const outer=(a,b)=>a.map(x=>vt(b,x)),minus=(a,b)=>plus(a,mt(b,f(-1)));
  const det=m=>m[0][0].times(m[1][1]).minus(m[0][1].times(m[1][0]));
  const psd=m=>m[0][1].eq(m[1][0])&&m[0][0].ge0()&&m[1][1].ge0()&&det(m).ge0();
  const assert=(ok,why)=>{if(!ok)throw Error(why)};
  const draw=(p,b)=>b?p:one.minus(p),worlds=[];
  let total=z,q=z,gradient=zero(),successMean=zero(),ownOne=mz(),rawOne=mz(),ownRejectMean=zero();
  for(let x=0;x<2;x++)for(let t=0;t<2;t++)for(let y=0;y<2;y++)for(let u=0;u<2;u++){
    const p=[f(3,7),f(2,5)][x],pt=[f(4,5),f(1,4)][x],w=[f(1,3),f(2,3)][x].times(draw(pt,t)).times(draw(p,y)).times(draw(p,u));
    const a1=Number(y===t),a2=Number(u===t),b=Number(y===u),X=f(5-a1-a2+b,6);
    const sy=zero(),su=zero();sy[x]=f(y).minus(p);su[x]=f(u).minus(p);
    const score=vplus(sy,su),D=vplus(vt(sy,f(b-a1,6)),vt(su,f(b-a2,6)));
    const raw=vt(score,f(-1)),own=vt(D,f(-1));
    total=total.plus(w);q=q.plus(w.times(X));gradient=vplus(gradient,vt(D,w));
    successMean=vplus(successMean,vt(raw,w.times(X)));
    rawOne=plus(rawOne,mt(outer(raw,raw),w.times(X)));
    ownOne=plus(ownOne,mt(outer(own,own),w));
    ownRejectMean=vplus(ownRejectMean,vt(own,w.times(one.minus(X))));
    worlds.push({w,X,raw,own});
  }
  assert(total.eq(one)&&q.eq(f(16459,22050))&&gradient[0].eq(f(-104,5145))&&gradient[1].eq(f(2,125)),"root law");
  assert(successMean.every((x,i)=>x.eq(gradient[i].times(f(-1)))),"shared gradient");
  let oldMean=zero(),oldOwn=mz(),oldRaw=mz(),lambda=z;const rows=[],r=one.minus(q);
  function summarize(label,mu,raw,own){
    const cr=minus(raw,outer(mu,mu)),co=minus(own,outer(mu,mu));
    const gap=minus(mt(cr,f(1,4)),co),secondGap=minus(mt(raw,f(1,4)),own);
    assert(psd(cr)&&psd(co)&&psd(gap)&&psd(secondGap),"full matrix quarter bound");
    return {cap:label,mean:mu,cov_success:cr,cov_own:co,quarter_success_minus_own_covariance:gap,
      gap_all_principal_minors:[gap[0][0],gap[1][1],det(gap)],quarter_raw_moment_difference_psd:true};
  }
  for(let n=1;n<=8;n++){
    let mu=zero(),mo=mz(),mr=mz();
    // Explicit branches for every actual root world and each return bit; the continuation is independent.
    for(const {w,X,raw,own} of worlds){
      const w0=w.times(one.minus(X)),w1=w.times(X);
      mu=vplus(mu,vplus(vt(own,w1),vt(vplus(own,oldMean),w0)));
      const yy=outer(own,own),cross=plus(outer(own,oldMean),outer(oldMean,own));
      mo=plus(mo,plus(mt(yy,w1),mt(plus(plus(yy,cross),oldOwn),w0)));
      mr=plus(mr,plus(mt(outer(raw,raw),w1),mt(oldRaw,w0)));
    }
    lambda=one.plus(r.times(lambda));
    assert(mu.every((x,i)=>x.eq(successMean[i].times(lambda))),"equal capped means");
    const row=summarize(n,mu,mr,mo);if(n===1||n===8)rows.push(row);
    oldMean=mu;oldOwn=mo;oldRaw=mr;
  }
  const mu=vt(successMean,one.over(q)),raw=mt(rawOne,one.over(q)),
    own=mt(plus(ownOne,plus(outer(ownRejectMean,mu),outer(mu,ownRejectMean))),one.over(q));
  rows.push(summarize("unbounded_complete_roots",mu,raw,own));
  return {schema:"hepta.proper-actor.own-excluded-directional-variance.fraction.v1",status:"passed",
    population:"one two-public-class conditional law; sixteen root worlds; two actor logits; both coordinates checked jointly",
    number_of_root_worlds:worlds.length,q,gradient,checked_all_caps_1_through_8:true,unbounded_moment_solution_checked:true,
    class_prior:["1/3","2/3"],conditional_target_p:["4/5","1/4"],conditional_path_p:["3/7","2/5"],
    kernel:"joint delta equality on binary output; illustrative correlated score components from shared stopping",rows,
    stochastic_samples:0,neural_calls:0,provider_calls:0,optimizer_updates:0,empirical_training_advantage_claimed:false};
}

if (typeof module !== "undefined") {
  module.exports = {actorPairReference};
  if (require.main === module) process.stdout.write(JSON.stringify(actorPairReference(),null,2) + "\n");
}
