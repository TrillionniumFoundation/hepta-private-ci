'use strict';
// Materialized little-endian F32 rows of the independent output-slice proposal.
// Caller must validate full parent, reserve all layers and verify untouched roles separately.
const START=34,WIDTH=12,BASE=160,COUNT=16,D=1024,N=1017,L=24;
const SUCCESS=Object.freeze([10,11,3,8,5,9,1,4,6,8,1,4,2,5,1,2]);
const PARENT='35866b86a140fc72f04fe43d1b3085128e9bbf2b95807f539041b885b87fb910';
function check(x,m){if(!x)throw Error(m)}
function seq(n,f){return Array.from({length:n},(_,i)=>f(i))}
const index=(row,key)=>row*D+7+BASE+key;
const digits=x=>{
  check(Number.isInteger(x)&&x>=0&&x<=65536,'delta');
  return seq(5,i=>Math.floor(x/(13**i))%13);
};
function parent(){
  const layer=seq(L,()=>new Float32Array(WIDTH*D));
  SUCCESS.forEach((s,i)=>{layer[0][index(0,i)]=s;layer[0][index(1,i)]=12-s});
  return layer;
}
function manifest(){
  const layer=parent(),coords=[];
  for(let i=0;i<layer[0].length;i++)if(layer[0][i]!==0){
    const row=START+Math.floor(i/D),col=i%D;
    const buf=new DataView(new ArrayBuffer(4));buf.setFloat32(0,layer[0][i],true);
    coords.push([row,col,layer[0][i],seq(4,j=>buf.getUint8(j).toString(16).padStart(2,'0')).join('')]);
  }
  return {parent:PARENT,shape:[N,971+WIDTH],reserve:{layers:[0,L],rows:[START,START+WIDTH],
    columns:[0,D],fill:0,requireZeroBias:true},tensor:'blocks.0.out.weight',
    f32le_fields:['row','column','integer','little_endian_bytes'],coords};
}
function fork(layers){return [layers[0].slice(),...layers.slice(1)]}
function write(layers,c,next){
  check(Number.isInteger(c)&&c>=0&&c<8&&next.length===20&&next.every(x=>Number.isInteger(x)&&x>=0&&x<=12),'payload');
  for(let h=0;h<2;h++)for(let j=0;j<10;j++){
    const pos=index(j+2,h*8+c),v=next[h*10+j];
    if(!Object.is(layers[0][pos],v))layers[0][pos]=v;
  }
}
function shape(layers){
  check(layers.length===L&&layers.every(v=>v instanceof Float32Array&&v.length===WIDTH*D),'shape');
  for(let l=0;l<L;l++)for(let i=0;i<layers[l].length;i++){
    const x=layers[l][i];
    const key=i%D-7-BASE,j=Math.floor(i/D);
    if(l||key<0||key>=COUNT)check(x===0,'unreserved');
    else if(j<2)check(x===(j?12-SUCCESS[key]:SUCCESS[key]),'prior');
    else check(Number.isInteger(x)&&x>=0&&x<=12,'digit');
  }
}
function tile(layers){
  shape(layers);return seq(COUNT,k=>seq(WIDTH,j=>layers[0][index(j,k)])).flat();
}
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
// Cold, first-block restriction. The other 23 output rows are structurally zero.
// This is a local arithmetic model, not NumPy, the full dense forward pass or a VM call.
function probes(){
  // Include the 16 optical addresses preceding the 16 predictor addresses for cross-checks.
  const proj=seq(D,i=>Float32Array.from(seq(32,j=>i>=N?0:
      4*Math.sqrt(2/N)*Math.cos(Math.PI/N*(i+.5)*j)/(j?1:Math.sqrt(2)))));
  const gram=seq(32,i=>seq(32,j=>proj.reduce((s,r)=>s+r[i]*r[j],0)));
  const drivers=seq(32,t=>{
    const u=solve(gram,basis(BASE-16+t)).map(x=>x*Math.sqrt(1/64+1e-6));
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
    const offset=seq(23,r=>proj[START+r].reduce((s,v,j)=>s+x[j]*v,0));
    return {mix,offset,hidden:hidden.slice(START,START+23)};
  });
  return {unit,scans};
}
function observe(field,bank,old=null){
  shape(field);
  if(old!==null)check(old.length===11&&old.every(p=>p.length===16),'old panel');
  let worst=0,priorWorst=0,emitted=[],previous=[];
  for(let id=0;id<N;id++){
    const {mix,offset,hidden}=bank.scans[id];
    for(let j=0;j<WIDTH+(old?11:0);j++){
      const isNew=j<WIDTH;
      const w=isNew?field[0].subarray(index(j,0),index(j,0)+COUNT):old[j-WIDTH];
      const m=isNew?mix.subarray(16):mix.subarray(0,16);
      const h=f(hidden[j]+f(dot(w,m)/Math.sqrt(L)));
      const raw=(h-offset[j])/bank.unit;
      const key=id-(isNew?BASE:BASE-16);
      const value=Math.round(raw)||0;
      const error=Math.abs(raw-value);
      check(error<.25&&value===(key>=0&&key<16?w[key]:0),'cold read');
      if(isNew){
        worst=Math.max(worst,error);
        if(key>=0&&key<16)emitted.push(value);
      }else{priorWorst=Math.max(priorWorst,error);previous.push(h)}
    }
  }
  return {emitted,previous,worst,priorWorst};
}
module.exports={PARENT,SUCCESS,parent,manifest,shape,tile,fork,write,probes,observe,digits};
if(require.main===module)process.stdout.write(JSON.stringify(manifest(),null,2)+'\n');
