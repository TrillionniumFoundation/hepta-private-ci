#!/usr/bin/env node
'use strict';
// Frozen fixed-coefficient boundary process. No ML runtime or external input.
const A=1,H=.5,DT=.25,SIG=.7,STEPS=32;
const check=(b,s)=>{if(!b)throw Error(s)};
const mass=x=>x.reduce((s,v)=>s+v[1],0);
const initial={a:[[.125,.1],[.5,.2],[1.25,.2],[3,.1]],r:[[0,.1],[.125,.1],[.25,.1],[.375,.1]]};
const invsqrt=1/Math.sqrt(2*Math.PI);
function normal(x) {
  // Compute the smaller tail. Positive central series and continued fraction
  // for the Mills ratio are checked against a separate erfc implementation.
  const z=Math.abs(x);
  let tail;
  if(z>=38)tail=0;
  else if(z>=2.5) {
    let d=0;
    for(let k=z>=6?16:64;k>0;k--) d=k/(z+d);
    tail=invsqrt*Math.exp(-.5*z*z)/(z+d);
  }else {
    let t=z,s=t;
    for(let k=1;k<=36;k++){
      t*=z*z/(2*k+1);
      s+=t;
      if(t<=1e-18)break;
    }
    tail=.5-invsqrt*Math.exp(-.5*z*z)*s;
  }
  return x<0?tail:1-tail;
}
function intervals(z0,z1) {
  return z0>0?normal(-z0)-normal(-z1):normal(z1)-normal(z0);
}
function hit(x,u,mu) {
  if(u<=0)return 0;
  const d=SIG*Math.sqrt(u),m=mu*u;
  return normal((-x-m)/d)+Math.exp(-2*mu*x/(SIG*SIG))*normal((-x+m)/d);
}
function future(x,u,mu) {
  let f=0;
  for(let j=0;j*H<u;j++)f+=hit(x+j*A,u-j*H,mu);
  return f;
}
function count(state,t,mu) {
  let s=0;
  for(const [x,v] of state.a)s+=v*future(x,t,mu);
  for(const [a,v] of state.r)s+=v*future(A,t-H+a,mu);
  return s;
}
function quantiles(atoms,m,continuous,high,n,isAge) {
  if(!m)return {points:[],distance:0,positions:0};
  const jumps=[...new Set(atoms.map(t=>t[0]))].sort((a,b)=>a-b);
  function at(y,left=false) {
    let value=continuous(y);
    for(const [x,v] of atoms)if(x<y||(!left&&x===y))value+=v;
    return value;
  }
  const discrete=jumps.map(x=>[x,at(x,true),at(x)]);
  let positions=0;
  function inverse(target) {
    for(const [x,b,a] of discrete)if(b<target&&target<=a)return x;
    let l=0,r=high;
    while(at(r)<target) {
      check(!isAge&&r<1e4,'missing mass');
      r*=2;
    }
    for(let i=0;i<49;i++){
      const mid=(l+r)*.5;
      if(at(mid)<target)l=mid;else r=mid;
      positions++;
    }
    return r;
  }
  const xs=Array.from({length:n},(_,i)=>inverse(m*(i+.5)/n));
  const points=[];
  let distance=0;
  for(let i=0;i<n;) {
    const x=xs[i];
    check(isAge?x>=0&&x<H:x>0,'atom domain');
    if(i)check(x>=xs[i-1],'quantile order');
    let j=i+1;
    while(j<n&&xs[j]===x)j++;
    points.push([x,m*(j-i)/n]);
    distance=Math.max(distance,Math.abs(at(x,true)/m-i/n),Math.abs(at(x)/m-j/n));
    i=j;
  }
  return {points,distance,positions};
}
function advance(state,mu,n) {
  const flow=[],activeAtoms=[],ageAtoms=[];
  for(const [x,v] of state.a)flow.push([x,DT,v]);
  for(const [s,v] of state.r) {
    const u=s+DT-H;
    if(u<0)ageAtoms.push([s+DT,v]);
    else if(u===0)activeAtoms.push([A,v]);
    else flow.push([A,u,v]);
  }
  let gain=0,active=mass(activeAtoms);
  const cells=flow.map(([x,u,v])=>{
    const f=hit(x,u,mu),d=SIG*Math.sqrt(u),m=mu*u;
    gain+=v*f;active+=v*(1-f);
    return {x,u,v,f,d,m,c:Math.exp(-2*mu*x/(SIG*SIG))};
  });
  const refractory=mass(ageAtoms)+gain;
  function alive(y) {
    let total=0;
    for(const t of cells) {
      const {x,d,m,c,v}=t;
      const a=intervals((-x-m)/d,(y-x-m)/d),b=intervals((x-m)/d,(y+x-m)/d);
      total+=v*(a-c*b);
    }
    return total;
  }
  function ages(s) {
    if(s>=DT)return gain;
    let total=0;
    for(const {x,u,v,f} of cells)total+=v*(f-hit(x,u-s,mu));
    return total;
  }
  const a=quantiles(activeAtoms,active,alive,8,n,false);
  const r=quantiles(ageAtoms,refractory,ages,H,n,true);
  const next={a:a.points,r:r.points};
  return {next,active,refractory,gain,point_count:a.points.length+r.points.length,
    evaluations:a.positions+r.positions,atom_a:mass(activeAtoms),atom_r:mass(ageAtoms),
    mass_error:Math.abs(mass(next.a)+mass(next.r)-1),distance:Math.max(a.distance,r.distance)};
}
function evaluate(mu,n) {
  const states=[initial],log=[];
  for(let i=0;i<STEPS;i++){
    const {next,...record}=advance(states[i],mu,n);
    log.push(record);states.push(next);
  }
  const table=states.map((state,i)=>Array.from({length:STEPS+1-i},(_,k)=>count(state,k*DT,mu)));
  const prefixes=[];
  let cumulative=0;
  for(let k=1;k<=STEPS;k++){
    cumulative+=log[k-1].gain;
    const exact=table[0][k],error=Math.abs(cumulative-exact);
    let defect=0,absolute=0,worst=0,coarse=0;
    for(let i=1;i<k;i++) {
      const local=table[i][k-i]-table[i-1][k-i+1]+log[i-1].gain;
      defect+=local;absolute+=Math.abs(local);
      const cap=Math.ceil((k-i)*DT/H);
      const range=mu>0?Math.min(cap,1/(1-Math.exp(-2*mu*A/(SIG*SIG)))):cap;
      const v=(log[i-1].active*range+log[i-1].refractory)/(2*n);
      worst+=v;coarse+=cap/(2*n);
    }
    prefixes.push({step:k,exact,cumulative,error,absolute,worst,coarse,
      identity_error:Math.abs(cumulative-exact-defect)});
  }
  const maximum=(xs,key)=>Math.max(...xs.map(x=>x[key]));
  const ok=prefixes.every(t=>t.error<=t.absolute+1e-8&&t.absolute<=t.worst+1e-8&&
      t.worst<=t.coarse+1e-8&&t.identity_error<1e-8)&&
      maximum(log,'distance')<=.5/n+1e-8&&maximum(log,'mass_error')<1e-8;
  return {mu,n,ok,max_error:maximum(prefixes,'error'),mass_error:maximum(log,'mass_error'),
    max_cdf:maximum(log,'distance'),max_points:maximum(log,'point_count'),
    steps:log,prefixes};
}
const trials=[];
for(const mu of [-.4,0,.3])for(const n of [4,8,16,32])trials.push(evaluate(mu,n));
const delta=advance({a:[],r:[[0,.5],[H-DT,.5]]},0,4);
check(delta.atom_a===.5&&delta.atom_r===.5&&delta.gain===0&&
      delta.next.a[0][0]===A&&delta.next.r[0][0]===DT,'endpoints');
const tight=[4,8,16,32].map(n=>{
  const p=1/(2*n),x=1e-6,y=4,t=.0625;
  const orig=p*hit(x,t,0)+(1-p)*hit(y,t,0);
  const projected=hit(x,t,0)/n+(1-1/n)*hit(y,t,0);
  return {n,bound:p,error:Math.abs(projected-orig),fraction:Math.abs(projected-orig)/p};
});
const t=.0625,point=hit(1,t,0),spread=(hit(.1,t,0)+hit(1.9,t,0))*.5;
const report={schema:'hepta.hcsn.quantile.v1',protocol:'75421b866475847c5ffebec99cf686e795f593f6',
  parameters:{a:A,h:H,sigma:SIG,dt:DT,steps:STEPS},initial,trials,tight,
  endpoint:delta.next,same_mean:{point,spread,difference:Math.abs(point-spread)}};
process.stdout.write(JSON.stringify(report)+'\n');
