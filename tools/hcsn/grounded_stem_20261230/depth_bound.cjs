'use strict';
// Standalone 24-stage spatial chain on a mathematical copy of the fixed codebook.
// The dense output and gate computations below omit only structural zeros.
// This is a CPU V8 simulation, NOT an execution of a 0.1B checkpoint or NumPy.
const D=1024, N=1017, L=24, K=32, EPS=1e-6, S=1/Math.sqrt(L);
const F=Math.fround, sigmoid=x=>1/(1+Math.exp(-x));
const check=(q,msg)=>{if(!q) throw Error(msg);};
function code(i) {
  return Float64Array.from({length:K},(_,u)=>{
    const f=1|(u<<1)|((u&1)?(u>>1)<<6:0)|(((u&6)===6?1:0)<<10);
    let v=1;
    for (let t=i&f;t;t&=t-1) v=-v;
    return v / Math.sqrt(K);
  });
}
const C=Array.from({length:2048},(_,i)=>code(i));
const hist={};
for(let i=1;i<2048;i++) {
  const dot=C[i].reduce((s,v)=>s+Math.sign(v),0)/K;
  hist[dot]=(hist[dot]||0)+1;
}
check(Math.max(...Object.keys(hist).map(Number))===.5 && hist[.5]===76,'spectrum');
const gamma=m=>m*2**-24/(1-m*2**-24);
function bound(E,biasMagnitude) {
  const a=(1-E)/(1+E), b=(.5+E)/(1-E), B=biasMagnitude, z=.02;
  const g=sigmoid(48-B);
  const under=1-sigmoid(48*a-B-z)/g, over=sigmoid(48/a-B+z)/g-1;
  const hitError=Math.max(under,over);
  const any=hitError+1023*sigmoid(48*b-B+z)/g;
  let rm=hitError;
  for (const [k,n] of Object.entries(hist)) {
    const q=+k+E;
    rm+=n*sigmoid(48*q/(q<0?1+E:1-E)-B+z)/g;
  }
  const logitError=gamma(2400)*(48/a+B);
  const outFactor=(1+1e-4)*(1+2e-6)*(1+gamma(1100))-1;
  const final=x=>x+(1+x)*outFactor+1e-29;
  return {E,bias:-B,scoreLow:a,wrongHigh:b,minLogit:-48/a-B-z,
    logitError,hitError,any,rm,outFactor,withRoundoffAny:final(any),withRoundoffRM:final(rm)};
}
function response(s,t=1,scan=false){
  const d1=5/9,d2=(1+4*d1)/9,r=(3*d2-2*d1/3)/(3-2/3),j=2*(d2-r),k=1+2*(1-d2);
  const w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const x=.825-.55*s,y=Math.max(0,x),z=Math.exp(-y),gap=-Math.expm1(-y);
  const call=Math.max(0,Math.min(1,gap*gap*((a/b)*(2+z)+(u/b)*(3+2*z+z*z))+(w/b)*(y*z**4-gap)));
  const put=Math.min(1,(1+3*y)*Math.exp(-3*y)),hit=x>=0?(.625+.5*y)*z*z:1-.375*Math.exp(2*x),lam=.5+hit,eq=.5/lam;
  if(scan) {
    // Independent time composition in the order of scale_replay.flow.
    const dt=.05+.95*sigmoid(0),gap=(lam-.75)*dt;
    const db=Math.exp(-.75*dt),da=Math.exp(-lam*dt);
    const ratio=gap===0?1:-Math.expm1(-gap)/gap;
    const g=.1875*hit*dt*db*ratio;
    const rb=-Math.expm1(-.75*dt)*(3*call+9*put+4*eq*hit)/16-g*eq;
    const ra=-Math.expm1(-lam*dt)*eq;
    let A=.5,B=.5;
    for(let i=0;i<t;i++) { B=db*B+g*A+rb; A=da*A+ra; }
    return 6*(B-.375);
  }
  const dt=.525*t,db=Math.exp(-.75*dt),delta=(lam-.75)*dt;
  const g=.1875*hit*dt*db*(delta===0?1:-Math.expm1(-delta)/delta);
  const next=.5*db+(1-db)*(3*call+9*put+4*eq*hit)/16+g*(.5-eq);
  return 6*(next-.375);
}

const A=response(1);
// Perturb just the amplitude of the already written slice 1. In this example,
// each stage after it uses only one enabled address. There is no cross-talk.
function singleton(k,delta) {
  const T=s=>response(1+k*(s-1))/A*sigmoid(48*s-39)/sigmoid(9);
  const derivative=(T(1+1e-6)-T(1-1e-6))/2e-6;
  let x=1+delta,rss=1+x*x,firstBelowHalf=null,trace=[];
  for(let n=2;n<=L;n++) {
    let s=x*Math.sqrt((n+D*EPS)/(rss+D*EPS));
    x=T(s); rss+=x*x;
    if (x<.5 && firstBelowHalf===null) firstBelowHalf=n;
    if(n%4===0) trace.push([n,x]);
  }
  return {k,delta,derivative,firstBelowHalf,trace};
}
// Scalar-response and sigmoid rounded to F32 at function boundaries. No claim
// about bit-identical exp/expm1 in specific NumPy/BLAS builds.
function simulate({B=39,k=0,fixRMS=true,source=271,temporal=1,collision=false,stream=false}) {
  check(temporal===1 || k===0,'multi-event control needs constant drive');
  check(!stream || k===0,'streaming profile is constant drive');
  const h=new Float32Array(D);
  h.set(C[source]);
  const v=new Float32Array(N);
  const coeff=F(1/Math.sqrt(K)/(S*(stream ? .7446 : A)*sigmoid(48-B)));
  let truth=source,maxErr=0,minGap=Infinity,firstBad=null,minLogit=Infinity,final;
  for(let ell=0;ell<L;ell++) {
    let sum=0;
    for (let a=0;a<D;a++) sum=F(sum+F(h[a]*h[a]));
    const norm=F(Math.sqrt(F(F(sum/D)+F(EPS))));
    const comp=Math.sqrt((fixRMS?ell+1:1)/D+EPS);
    const gate=F(48*comp/Math.sqrt(K));
    const drive=F(k*.55*comp/Math.sqrt(K));
    const z=new Float32Array(K);
    for(let u=0;u<K;u++) z[u]=F(h[ell*K+u]/norm);
    const pi=i=>collision?((ell+1)*43)%N:(i+ell+1)%N;
    for(let j=0;j<N;j++) {
      let g=0,d=0;
      for(let u=0;u<K;u++) {
        const w=Math.sign(C[j][u])*z[u];
        g=F(g+F(gate*w)); d=F(d+F(drive*w));
      }
      g=F(g-B); d=F(d+F(stream ? .50756 : .55*(1-k)));
      minLogit=Math.min(minLogit,g);
      const sg=F(1/F(1+F(Math.exp(-g))));
      v[j]=F(sg*F(response(d/.55,temporal)));
    }
    const start=(ell+1)*K;
    for(let u=0;u<K;u++) {
      let total=0;
      for(let j=0;j<N;j++) total=F(total+F(v[j]*coeff*Math.sign(C[pi(j)][u])));
      h[start+u]=F(F(S)*total);
    }
    truth=pi(truth);
    let err=0,hit=0,wrong=-Infinity;
    for(let u=0;u<K;u++) err+=(h[start+u]-C[truth][u])**2;
    err=Math.sqrt(err);
    for(let j=0;j<N;j++) {
      let dp=0;
      for(let u=0;u<K;u++) dp+=h[start+u]*C[j][u];
      if(j===truth) hit=dp;
      else wrong=Math.max(wrong,dp);
    }
    if(firstBad===null && (hit<.75||hit-wrong<.25))firstBad=ell+1;
    minGap=Math.min(minGap,hit-wrong); maxErr=Math.max(maxErr,err);
    final={truth,err,hit,gap:hit-wrong};
  }
  return {B,k,fixRMS,source,temporal,collision,stream,maxErr,minGap,minLogit,firstBad,final};
}
function streaming(a) {
  // Decimal enclosures in the accompanying proof, evaluated here for checking.
  const endpoints=[-1,1].map(s=>{
    const y=.31744+s*1e-7, z=s<0 ? .7280102:.7280105, g=s<0 ? .2719895:.2719898, ng=s<0 ? .2719898:.2719895;
    const ab=.189571544+s*1e-9, ub=.264439055+s*1e-9, wb=.172460253-s*1e-9;
    const call=g*g*(ab*(2+z)+ub*(3+2*z+z*z))+wb*(y*z**4-ng);
    const put=(1+3*y)*z**3, hit=(.625+.5*y)*z*z;
    const steady=(3*call+9*put+4*.5*hit/(.5+hit))/16;
    check(hit>.415&&hit<.416&&steady>.499998&&steady<.5,'steady enclosure');
    return {call,put,hit,steady};
  });
  const transient=6*.1875*.416*.047*.491, floor=.75-6*.000002-transient;
  const scale=.7446, amplitudeError=.0055/scale;
  const rowMax=Math.exp(-.75*.525)*(1+.1875*.416*.525);
  const flowError=6*2e-6/((1-.71)*scale);
  const error=(1+a.withRoundoffAny)*(1+amplitudeError)-1;
  check(floor>.7391&&rowMax<.71&&flowError<1e-4&&error<a.E,'streaming invariant');
  const variants=[1,2,24,10000].map(temporal=>simulate({temporal,stream:true}));
  check(variants.every(x=>x.maxErr<a.E&&x.firstBad===null),'streaming tests');
  return {drive:.50756,scale,endpoints,transient,floor,amplitudeError,rowMax,flowError,error,variants};
}
function verify() {
  const bounds=[bound(.001,36),bound(.001,39),bound(.001,40),bound(.01,39)];
  for(const b of bounds) {
    check(b.minLogit>-88.72&&b.logitError<.02,'F32 range');
    check(b.withRoundoffRM<b.E && (b.bias===-36||b.withRoundoffAny<b.E),'induction');
  }
  let recurrenceMax=0;
  for(const d of [.55, .50756, -.55, 0, .825, 1.3])
    for(const t of [1,2,24,128,...(d===.50756?[10000]:[])])
      recurrenceMax=Math.max(recurrenceMax,Math.abs(response(d/.55,t)-response(d/.55,t,true)));
  check(recurrenceMax<1e-12,'closed form vs time composition');
  const solo=[0,1,4].map(k=>singleton(k,-(2**-23)));
  check(solo[2].firstBelowHalf!==null && solo[0].firstBelowHalf===null,'amplification');
  const variants=[{}, {collision:true},{B:36},{B:36,k:1},{fixRMS:false},{temporal:2},{temporal:24}].map(simulate);
  check(variants[0].maxErr<.001 && variants[1].maxErr<.001 && variants[2].maxErr<.001,'good chain');
  check(variants[4].firstBad===2 && variants[5].maxErr>.03,'negative controls');
  return {D,N,L,K,EPS,S,A,recurrenceMax,outputMagnitude:1/Math.sqrt(K)/(S*A*sigmoid(9)),hist,bounds,solo,variants,streaming:streaming(bounds[3]),
    staleRatios:[1,2,24].map(t=>[t,response(1,t)/A]),expOverflow:F(Math.exp(168))===Infinity};
}
if(typeof module!=='undefined' && require.main===module) console.log(JSON.stringify(verify(),null,2));
