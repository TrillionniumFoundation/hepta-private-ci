#!/usr/bin/env node
'use strict';
// Frozen fixed-coefficient boundary process. No ML runtime or external input.
const A=1,H=.5,DT=.25,SIG=.7,STEPS=32;
const check=(b,s)=>{if(!b)throw Error(s)};
const mass=x=>x.reduce((s,v)=>s+v[1],0);
const initial={a:[[.125,.1],[.5,.2],[1.25,.2],[3,.1]],r:[[0,.1],[.125,.1],[.25,.1],[.375,.1]]};
let bill;
const exp=x=>{bill.exp++;return Math.exp(x)};
const log=x=>{bill.log++;return Math.log(x)};
const pdf=x=>{bill.pdf++;return invsqrt*exp(-.5*x*x)};
const invsqrt=1/Math.sqrt(2*Math.PI);
function normal(x) {
  bill.cdf++;
  // Compute the smaller tail. Positive central series and continued fraction
  // for the Mills ratio are checked against a separate erfc implementation.
  const z=Math.abs(x);
  let tail;
  if(z>=38)tail=0;
  else if(z>=2.5) {
    let d=0;
    for(let k=z>=6?16:64;k>0;k--) d=k/(z+d);
    tail=invsqrt*exp(-.5*z*z)/(z+d);
  }else {
    let t=z,s=t;
    for(let k=1;k<=36;k++){
      t*=z*z/(2*k+1);
      s+=t;
      if(t<=1e-18)break;
    }
    tail=.5-invsqrt*exp(-.5*z*z)*s;
  }
  return x<0?tail:1-tail;
}
function intervals(z0,z1) {
  return z0>0?normal(-z0)-normal(-z1):normal(z1)-normal(z0);
}
function hit(x,u,mu) {
  if(u<=0)return 0;
  const d=SIG*Math.sqrt(u),m=mu*u;
  return normal((-x-m)/d)+exp(-2*mu*x/(SIG*SIG))*normal((-x+m)/d);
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

function points(atoms,m,C,high,n,age,W=null,scale=0) {
  if(!m)return [];
  const jumps=[...new Set(atoms.map(t=>t[0]))].sort((a,b)=>a-b);
  const at=y=>C(y)+mass(atoms.filter(p=>p[0]<=y));
  const values=jumps.map(x=>[x,C(x)+mass(atoms.filter(p=>p[0]<x)),at(x)]);
  function position(target){
    for(const [x,l,r] of values)if(l<target&&target<=r)return x;
    let l=0,r=high;
    while(at(r)<target){
      check(!age&&r<1e4,'insufficient support');
      bill.bigger++;r*=2;
    }
    for(let i=0;i<49;i++){
      const mid=(l+r)*.5;
      if(at(mid)<target)l=mid;else r=mid;
    }
    return r;
  }
  const out=[];
  function add(x){
    check(Number.isFinite(x)&&(age?(x>=0&&x<H):x>0),'domain '+x);
    const last=out.at(-1);
    if(last&&x===last[0])last[1]+=m/n;else out.push([x,m/n]);
  }
  if(W===null) {
    for(let i=0;i<n;i++)add(position(m*(i+.5)/n));
    return out;
  }
  // All active atoms come from the same exact release at reset distance.
  const atom=mass(atoms),reset=scale?exp(-scale*A):A;
  let prev=0,left=0;
  for(let i=1;i<=n;i++){
    const target=m*i/n,y=i<n?position(target):Infinity;
    const included=atom===0||y<A?0:y>A?atom:Math.min(atom,Math.max(0,target-values[0][1]));
    const next=W(y)+included*reset;
    const z=(next-prev)*n/m;
    const x=scale?-log(z)/scale:z;
    check(x>=left-1e-8&&x<=y+1e-8,'conditional mean outside stratum');
    add(x);left=y;prev=next;
  }
  return out;
}
function evolve(state,mu,n,mode) {
  const stream=[],aAtoms=[],rAtoms=[];
  for(const [x,v] of state.a)stream.push([x,DT,v]);
  for(const [s,v] of state.r) {
    const t=s+DT-H;
    if(t<0)rAtoms.push([s+DT,v]);
    else if(t===0)aAtoms.push([A,v]);
    else stream.push([A,t,v]);
  }
  let gain=0,ma=mass(aAtoms);
  const cells=stream.map(([x,t,v])=>{
    const f=hit(x,t,mu),d=SIG*Math.sqrt(t),b=mu*t;
    gain+=v*f;ma+=v*(1-f);
    return {x,t,v,f,d,b,c:exp(-2*mu*x/(SIG*SIG))};
  });
  const mr=mass(rAtoms)+gain;
  function live(y){
    bill.active++;
    let sum=0;
    for(const {x,b,c,d,v} of cells){
      const a=intervals((-x-b)/d,(y-x-b)/d),e=intervals((x-b)/d,(y+x-b)/d);
      sum+=v*(a-c*e);
    }
    return sum;
  }
  function ages(s) {
    bill.age++;
    if(s>=DT)return gain;
    let total=0;
    for(const {x,t,v,f} of cells)total+=v*(f-hit(x,t-s,mu));
    return total;
  }
  function moment(y) {
    bill.weighted++;
    let total=0;
    for(const {x,b,c,d,v} of cells) {
      if(mode==='P'){
        const a=intervals((-x+b)/d,(y-x+b)/d),r=intervals((x+b)/d,(y+x+b)/d);
        total+=v*(c*a-r);
      }else{
        function primitive(m){
          const l=-m/d,r=(y-m)/d;
          return m*intervals(l,r)+d*(pdf(l)-pdf(r));
        }
        total+=v*(primitive(x+b)-c*primitive(b-x));
      }
    }
    return total;
  }
  const a=points(aAtoms,ma,live,128,n,false,mode==='M'?null:moment,mode==='P'?2*mu/(SIG*SIG):0);
  const r=points(rAtoms,mr,ages,H,n,true);
  return {next:{a,r},gain};
}
function U(state,mu) {
  const k=2*mu/(SIG*SIG),q=Math.exp(-k*A);
  let m=q*mass(state.r);
  for(const [x,v] of state.a)m+=v*Math.exp(-k*x);
  return m/(1-q);
}
function estimate(mu,n,upper) {
  let lambda=mu*mu/(4*SIG*SIG),b;
  while(true){
    const scale=(mu+Math.sqrt(mu*mu-2*lambda*SIG*SIG))/(SIG*SIG);
    b=x=>Math.exp(-scale*x);
    if(b(A)*Math.exp(lambda*H)<1)break;
    lambda/=2;
  }
  let t=0;
  for(const [x,v] of initial.a)t+=v*b(x);
  for(const [s,v] of initial.r)t+=v*b(A)*Math.exp(lambda*(H-s));
  const factor=t/(1-b(A)*Math.exp(lambda*H)),k=1+Math.ceil(Math.log(n)/(lambda*DT));
  const finite=(k-1)/(n*(1-Math.exp(-2*mu*A/(SIG*SIG))));
  const tail=factor*Math.exp(-lambda*k*DT);
  return {lambda,factor,k,finite,tail,analytic:Math.min(upper,finite+tail)};
}

const fields=['cdf','pdf','exp','log','active','age','weighted','bigger'];
function empty(){return Object.fromEntries(fields.map(f=>[f,0]));}
function trial(mu,n,L,mode) {
  let state=initial,S=0,max=0,where=0,err=0,prev=0,exact=0,bracket=0;
  const upper=mu>0?U(state,mu):null;
  let delta=0,totalDefect=0,massGap=0,peakPoints=0,peakBudget=0,ok=true;
  const rows=[],total=empty(),peak=empty();
  for(let i=1;i<=L;i++){
    bill=empty();
    const {next,gain}=evolve(state,mu,n,mode);
    const charge=bill;
    bill=empty();
    for(const f of fields){total[f]+=charge[f];peak[f]=Math.max(peak[f],charge[f])}
    peakBudget=Math.max(peakBudget,charge.active+charge.weighted);
    const truth=count(initial,i*DT,mu),forecast=S+gain;
    bracket=Math.max(bracket,forecast-exact,truth-S);
    exact=truth;S=forecast;state=next;
    const drift=mu>0?S+U(state,mu)-upper:null;
    if(mu>0){
      delta=Math.max(delta,Math.abs(drift));
      totalDefect+=Math.abs(drift-prev);
      prev=drift;
    }
    const m=mass(state.a)+mass(state.r);
    massGap=Math.max(massGap,Math.abs(m-1));
    peakPoints=Math.max(peakPoints,state.a.length+state.r.length);
    err=Math.abs(S-exact);if(err>max){max=err;where=i}
    rows.push([i,exact,S,err,m,drift,...fields.map(f=>charge[f])]);
  }
  const residual=mode==='P'?Math.max(upper-exact,upper-S):null;
  const bounds=mode==='P'?{...estimate(mu,n,upper),residual,
    grid:Math.max(residual,max),continuous:Math.max(residual,bracket)}:null;
  ok=massGap<=1e-8&&peakPoints<=2*n&&peakBudget<=50*n+2&&
    peak.age<=50*n+2*Math.max(n,4)&&total.bigger===0&&(mode!=='P'||totalDefect<=1e-8);
  return {mu,n,L,mode,ok,max,where,err,exact,S,massGap,peakPoints,peakBudget,
    total,peak,upper,bounds,terminalDrift:mu>0?prev:null,
    peakDrift:mu>0?delta:null,totalDefect:mu>0?totalDefect:null,rows};
}
const trials=[];
for(const mu of [-.4,0,.3,.15,.45]){
  const extra=mu===.15||mu===.45;
  for(const n of extra?[8,32]:[4,8,16,32])for(const mode of mu>0?['M','X','P']:['M','X']){
    const L=extra?64:STEPS;
    try{trials.push(trial(mu,n,L,mode))}
    catch(e){trials.push({mu,n,L,mode,ok:false,error:e.message})}
  }
}
const report={schema:'hepta.hcsn.potential.v1',protocol:'4f3d3f453ad026d095e1599633fbca53012a335d',
  parameters:{a:A,h:H,sigma:SIG,dt:DT},initial,
  columns:['step','exact','approx','error','mass','drift',...fields],trials};
process.stdout.write(JSON.stringify(report)+'\n');
