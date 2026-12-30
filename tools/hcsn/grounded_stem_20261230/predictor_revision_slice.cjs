'use strict';
// Detached first-block F32 arithmetic. No full 24-layer inference.
const {seq,eq,need:check,T,verify,categories,counters}=require('./predictor_revision.cjs');
const START=29,D=1024,N=1017,L=24;
const index=(j,i)=>j*D+183+i;
function materialize(state){
  verify(state);
  const cold=seq(L,()=>new Float32Array(5*D));
  for(const [i,n] of state.extra.entries())
    T.digits(n).forEach((v,j)=>{cold[0][index(j,i)]=v});
  const classic=T.parent();
  for(const [k,n] of state.old.entries()){
    const j0=2+5*(k%2),i=k>>1;
    T.digits(n).forEach((v,j)=>{classic[0][(j0+j)*D+167+i]=v});
  }
  return {cold,classic};
}
function guards(cold,size){
  check(Array.isArray(cold)&&cold.length===L,'layers');
  for(let l=0;l<L;l++){
    const w=cold[l];
    check(w instanceof Float32Array&&w.length===5*D,'shape');
    for(let i=0;i<5*D;i++){
      const x=w[i],k=i%D-183;
      if(l||k<0||k>=size)check(Object.is(x,0),'occupied');
      else check(Number.isInteger(x)&&!Object.is(x,-0)&&x>=0&&x<=12,'digit');
    }
  }
}
// Same projection, response and solve as predictor_tile.cjs. Extended driver window.
function basis(id){
  return seq(32,v=>{
    let b=id&1;
    for(let j=0;j<5;j++)b^=(id>>(j+1))&(v>>j)&1;
    for(let j=1;j<5;j++)b^=(id>>(j+5))&(v>>j)&v&1;
    return (1-2*b)/Math.sqrt(32);
  });
}
const f=Math.fround;
function dot(a,b){
  let x=0;
  for(let i=0;i<a.length;i++)x=f(x+f(a[i]*b[i]));
  return x;
}
function solve(g,b){
  const a=g.map((row,i)=>row.concat([b[i]])),n=g.length;
  for(let j=0;j<n;j++){
    let i=j;
    for(let k=j+1;k<n;k++)if(Math.abs(a[k][j])>Math.abs(a[i][j]))i=k;
    [a[i],a[j]]=[a[j],a[i]];
    const d=a[j][j];check(Math.abs(d)>1e-6,'singular');
    for(let k=j;k<=n;k++)a[j][k]/=d;
    for(let p=0;p<n;p++)if(p!==j){
      let factor=a[p][j];
      for(let k=j;k<=n;k++)a[p][k]-=a[j][k]*factor;
    }
  }
  return a.map(r=>r[n]);
}
function response(drive,gate){
  const d1=5/9,d2=(1+4*d1)/9,s=2/3,r=(3*d2-s*d1)/(3-s);
  const j=2*(d2-r),k=1+2*(1-d2),w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const x=.825-drive,y=Math.max(0,x),z=Math.exp(-y),gap=-Math.expm1(-y);
  const clip=v=>Math.min(1,Math.max(0,v));
  const call=clip(gap**2*(a/b*(2+z)+u/b*(3+2*z+z*z))+w/b*(y*z**4-gap));
  const put=clip((1+3*y)*Math.exp(-3*y));
  const hit=clip(x>=0?(.625+.5*y)*z*z:1-.375*Math.exp(2*x));
  const dt=.525,lam=.5+hit,eq=.5/lam,steady=(3*call+9*put+4*eq*hit)/16;
  const db=Math.exp(-.75*dt),aGap=(lam-.75)*dt,ratio=aGap===0?1:-Math.expm1(-aGap)/aGap;
  const v=.5*db+.1875*hit*dt*db*ratio*(.5-eq)-Math.expm1(-.75*dt)*steady;
  return 6*(v-.375)/(1+Math.exp(-gate));
}
function probes(){
  // Only the additional 96 columns have nonzero contribution.
  const proj=seq(D,i=>Float32Array.from(seq(32,j=>i>=N?0:
      4*Math.sqrt(2/N)*Math.cos(Math.PI/N*(i+.5)*j)/(j?1:Math.sqrt(2)))));
  const gram=seq(32,i=>seq(32,j=>proj.reduce((s,r)=>s+r[i]*r[j],0)));
  const drivers=seq(96,t=>{
    const u=solve(gram,basis(176+t)).map(x=>x*Math.sqrt(1/64+1e-6));
    const v=proj.map(row=>u.reduce((s,x,j)=>s+x*row[j],0));
    return [Float32Array.from(v,x=>x*.55),Float32Array.from(v,x=>x*48)];
  });
  const unit=response(.55,12)/Math.sqrt(L);
  check(Math.abs(unit-.16150823866479985)<1e-12,'unit');
  const scans=seq(N,id=>{
    const x=Float32Array.from(basis(id)),hidden=Float32Array.from(proj,p=>dot(x,p));
    const rms=f(Math.sqrt(f(hidden.reduce((s,v)=>f(s+f(v*v)),0)/D+1e-6)));
    const z=Float32Array.from(hidden,v=>f(v/rms));
    const mix=Float32Array.from(drivers,([w,g])=>response(dot(z,w),f(dot(z,g)-36)));
    const offset=seq(5,r=>proj[START+r].reduce((s,v,j)=>s+x[j]*v,0));
    return {mix,offset,hidden:hidden.slice(START,START+5)};
  });
  return {unit,scans};
}
function read({cold,classic},state,bank,old){
  const size=state.extra.length;
  guards(cold,size);
  const ref=T.observe(classic,old);
  check(eq(ref.emitted,T.tile(classic)),'prior recovery');
  const num=a=>a.reduceRight((s,x)=>s*13+x,0);
  const previous=seq(32,k=>{
    const start=12*(k>>1)+2+5*(k%2);
    return num(ref.emitted.slice(start,start+5));
  });
  let worst=0,raw=[];
  for(let t=0;t<N;t++){
    const {mix,hidden,offset}=bank.scans[t];
    for(let j=0;j<5;j++){
      const w=cold[0].subarray(index(j,0),index(j,0)+96);
      const h=f(hidden[j]+f(dot(w,mix)/Math.sqrt(L)));
      const y=(h-offset[j])/bank.unit,v=Math.round(y)||0,error=Math.abs(y-v);
      check(error<.25&&v===(t>=176&&t<272?w[t-176]:0),'cold read');
      worst=Math.max(worst,error);
      if(t>=176&&t<176+size)raw.push(v);
    }
  }
  const obs={old:previous,extra:seq(size,i=>num(raw.slice(i*5,i*5+5))),
             mode:state.mode,unknown:state.unknown.slice()};
  check(eq(obs.old,state.old)&&eq(obs.extra,state.extra)&&eq(verify(obs),verify(state)),'readback');
  return {obs,digits:[ref.emitted,raw,state.unknown],report:{mode:state.mode,entries:size,nonzero:raw.filter(Boolean).length,
    oldPositions:1017*12,newPositions:1017*5,maxMicroError:Math.ceil(worst*1e6),
    oldMaxMicroError:Math.ceil(ref.worst*1e6)}};
}
module.exports={materialize,probes,read,guards};
