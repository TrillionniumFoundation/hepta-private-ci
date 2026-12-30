"use strict";
// Frozen cold-sweep argument plus an independent observation-level simulation.
// No weights loaded, no Python, NumPy, VM or device calls.
const PIN = "e613fa45bb2b43320c386b11aa405968a489d5aadf24b72623cc3a3cd2482383";
const REV = "b545adeb08c5c270aad0df3a01e7e2c2a6a3fc43";
const F=Math.fround, alpha=1/Math.sqrt(24), Q=64;
const tab=(n,fn)=>Array.from({length:n},(_,i)=>fn(i));
const abs=Math.abs, need=(ok,why)=>{if(!ok)throw Error(why)};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const max=(a)=>Math.max(...a), sum=(a)=>a.reduce((s,v)=>s+v,0);

// Nominal drive response, following scale_replay.rates and flow, time=0.
function runFlow(drive,a0=.5,b0=.5){
  const d1=5/9,d2=(1+4*d1)/9,s=2/3,r=(3*d2-s*d1)/(3-s);
  const j=2*(d2-r),k=1+2*(1-d2),w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const x=.825-drive,y=Math.max(0,x),z=Math.exp(-y),delta=-Math.expm1(-y);
  const clip=t=>Math.max(0,Math.min(1,t));
  const call=clip(delta**2*((a/b)*(2+z)+(u/b)*(3+2*z+z*z))+(w/b)*(y*z**4-delta));
  const put=clip((1+3*y)*Math.exp(-3*y));
  const hit=clip(x>=0?(.625+.5*y)*z*z:1-.375*Math.exp(2*Math.min(x,0)));
  const dt=.525,lam=.5+hit,eq=.5/lam,steady=(3*call+9*put+4*eq*hit)/16;
  const db=Math.exp(-.75*dt),da=Math.exp(-lam*dt),gap=(lam-.75)*dt;
  const ratio=gap===0?1:-Math.expm1(-gap)/gap,g=.1875*hit*dt*db*ratio;
  const rb=-Math.expm1(-.75*dt)*steady-g*eq,ra=-Math.expm1(-lam*dt)*eq;
  return {B:db*b0+g*a0+rb,A:da*a0+ra};
}
const U=6*(runFlow(.55).B-.375)/(1+Math.exp(-12))/Math.sqrt(24);

// Integer reference only. No invocation of the HIA interpreter here.
function classify(x,M){
  const ordered=M.map((row,k)=>[sum(row.map((p,j)=>(x[j]-Q*p)**2)),k])
                 .sort((a,b)=>a[0]-b[0]);
  const [[a,n],[b]]=ordered;
  return [a<=85*Q*Q&&b-a>=3*Q*Q?n:11,a,b-a];
}

function rint(v){
  const n=Math.floor(v), d=v-n;
  return d<.5||d===.5&&n%2===0?n:n+1;
}
function table(record){
  const p=record.edited.read;
  need(same(record.shape,[1017,971])&&p.length===11,"dimensions");
  const coords=[];
  for(let i=0;i<11;i++){
    need(p[i].length===16&&p[i].every(v=>Number.isInteger(v)&&v>=0&&v<=10),"prototype");
    p[i].forEach((v,j)=>{if(v)coords.push([i+46,j+151,v])});
  }
  need(same(coords,record.coordinates)&&coords.length===140,"footprint");
  need(same(record.flipped.read,[p[2],p[1],p[0],...p.slice(3)]),"flip");
  need(record.blank.read.flat().every(v=>v===0),"blank");
  for(const tag of ["blank","edited","flipped"])
    need(record[tag].error>=0&&record[tag].error<.000292867,"empirical envelope");
  const l1=p.map(sum),nnz=p.map(r=>r.filter(Boolean).length);
  need(max(l1)===78&&max(nnz)===14&&sum(nnz)===140,"row bounds");
  return {p,nnz,l1};
}

// Integer outward rounding in units of 10^-12. gamma_j <= 1.0001*j*2^-24.
function costs(n){
  need(Number.isInteger(n)&&n>=1&&n<=1024,"dot length");
  const ceil=(v,d)=>(v+d-1n)/d;
  const t=(326400n+BigInt(n+3)*599625n)*10001n+102100000n;
  const raw=ceil(t*1000000000000n,100000000n*(1n<<24n))+1n;
  return {n,hidden_pico:Number(raw),decoded_pico:Number(ceil(25n*raw,4n))};
}
function budget(full,compact){
  const bounds=[costs(full),costs(compact)];
  const hidden=sum(bounds.map(x=>x.hidden_pico));
  const decoder=sum(bounds.map(x=>x.decoded_pico));
  const total=decoder+292867000;
  // 0.205*78/0.16 = 1599/16. Choose a grid of 1e-6 and strict inequality.
  function allowed(t){
    const base=BigInt(t-total)*16n,scale=1599n*1000000n;
    const k=(base-1n)/scale;
    need(k*scale<base&&(k+1n)*scale>=base,"strict budget");
    return Number(k);
  }
  return {bounds,hidden_difference_pico_if_same_projection_and_support:hidden,
          decoded_difference_pico_if_same_support:decoder,with_empirical_pico:total,
          support_ppm_for_quarter:allowed(250000000000),
          support_ppm_for_half:allowed(500000000000)};
}
// Exact dyadic proof for a particular shared F32 support observation. This is
// an audit tool; it does not assume or infer that the observation is cold.
// 'half' protects only rounding. 'quarter' also protects the hia_child.read
// margin. Only 'lookup' certifies direct address substitution under both guards.
function certify(P,id,phi,scale,unit,n=1024){
  need(Number.isInteger(id)&&id>=0&&id<1017&&[14,16,1024].includes(n),"address and contract");
  need(Number.isFinite(scale)&&Number.isFinite(unit)&&scale>=.125&&scale<=.205&&unit>=.16&&unit<.25,
       "scale and unit");
  need(phi.length===16&&Array.from(phi).every(x=>F(x)===x&&x>=-2.25&&x<=3.75),"F32 observation");
  need(Array.isArray(P)&&P.length===11&&Array.from(P).every(w=>w.length===16
     &&Array.from(w).every(x=>Number.isInteger(x)&&x>=0&&x<=10)
     &&sum(w)<=78&&w.filter(Boolean).length<=14),"pinned profile");
  const X=Array.from(phi,x=>BigInt(x*2**149));
  const A=BigInt(scale*2**55),D=BigInt(unit*2**55)<<149n;
  const cost=BigInt(costs(n).decoded_pico);
  let quarter=true,half=true,match=true;
  const nearest=P.map(w=>{
    const S=w.reduce((s,v,i)=>s+BigInt(v)*X[i],0n)*A;
    const M=S<0n?-S:S,q=M/D,r=M%D;
    const k=q+((2n*r>D||2n*r===D&&q%2n===1n)?1n:0n);
    const z=Number(S<0n?-k:k);
    const distance=(M>=k*D?M-k*D:k*D-M)*1000000000000n;
    quarter=quarter&&distance<(250000000000n-cost)*D;
    half=half&&distance<(500000000000n-cost)*D;
    match=match&&z===(w[id-144]??0);
    return z;
  });
  return {nearest,quarter,half,lookup:quarter&&match};
}
function standardCode(){
  const mask=tab(32,x=>{
    const b=tab(5,j=>x>>j&1);
    return [1,...b,...b.slice(1).map(v=>v*b[0]),b[1]*b[2]]
      .reduce((a,v,j)=>a|(v<<j),0);
  });
  const sign=(i,j)=>{
    let k=i&mask[j],v=1;
    while(k){v=-v;k&=k-1}
    return v;
  };
  const mu=tab(1024,i=>sum(tab(32,j=>sign(i,j)))/32);
  need(mu[0]===1&&max(mu.slice(1))===.5,"cross correlation");
  const proj=tab(11,k=>tab(32,j=>F(4*Math.sqrt((j?2:1)/1017)*
      Math.cos(Math.PI/1017*(k+46.5)*j))));
  need(max(proj.flat().map(abs))<.18&&F(1/Math.sqrt(32))<.177,"projection");
  // Both paths round their 32-term projections independently in opposite orders.
  function projection(id,k){
    const terms=tab(32,j=>F(sign(id,j)/Math.sqrt(32))*proj[k][j]);
    const add=(a,b)=>F(a+F(b));
    return {initial:sum(terms),h:terms.reduce(add,0),rev:terms.reduceRight(add,0)};
  }
  return {mu,projection};
}
function pulse(mu,repeats){
  let a=.5,b=.5;
  for(let i=0;i<repeats;i++){
    const s=runFlow(.55*mu,a,b);
    a=s.A;b=s.B;
  }
  return F(6*(b-.375)/(1+Math.exp(36-48*mu)));
}
function observe(code,id,repeats){
  return tab(16,j=>pulse(code.mu[id^(144+j)],repeats));
}
function residual(dot,h,initial){
  const y=F(h+F(F(alpha)*dot)), raw=(y-initial)/U;
  return {y,raw,rounded:rint(raw)};
}
function compare(row,phi,p,flipProjection=true){
  let a=0,b=0;
  for(let j=0;j<1024;j++){
    const i=j-151;
    const x=i>=0&&i<16?phi[i]:.25,w=i>=0&&i<16?row[i]:0;
    a=F(a+F(w*x));
  }
  for(let j=15;j>=0;j--)b=F(b+F(phi[j]*row[j]));
  const left=residual(a,p.h,p.initial),right=residual(b,flipProjection?p.rev:p.h,p.initial);
  const exact=sum(row.map((v,j)=>v*phi[j]))*alpha/U;
  return {left,right,exact};
}
function cold(P,code){
  let decoded=0,rawChanged=0,projectionChanged=0,offSupport=0;
  let delta=0,fullError=0,compactError=0,referenceError=0;
  for(let id=0;id<1017;id++){
    const phi=observe(code,id,1);
    const check=certify(P,id,phi,alpha,U);
    need(check.quarter&&check.half&&check.lookup,"cold interval certificate");
    for(let k=0;k<P.length;k++){
      const w=P[k],p=code.projection(id,k);
      const wanted=w[id-144]??0;
      const {left:l,right:r,exact:q}=compare(w,phi,p);
      need(l.rounded===wanted&&r.rounded===wanted,"nominal cold decision");
      if(l.y!==r.y)rawChanged++;
      if(p.h!==p.rev)projectionChanged++;
      if(id<144||id>=160)offSupport++;
      delta=Math.max(delta,abs(r.y-l.y));
      fullError=Math.max(fullError,abs(l.raw-wanted));
      compactError=Math.max(compactError,abs(r.raw-wanted));
      referenceError=Math.max(referenceError,abs(q-l.raw),abs(q-r.raw));
      decoded++;
    }
  }
  need(decoded===11187&&offSupport===11011&&projectionChanged>0&&rawChanged>0,"coverage");
  need(Math.max(fullError,compactError)<.25&&referenceError<=costs(14).decoded_pico/1e12,"simulation error");
  return {decoded,all_lookup_certified:true,offSupport,projectionChanged,rawChanged,
          delta,fullError,compactError,referenceError};
}
function warm(P,code){
  const id=159,repeats=16,j=15;
  const phi=observe(code,id,repeats),scale=alpha*phi[j]/U;
  const row=P.map((w,k)=>compare(w,phi,code.projection(id,k)));
  const target=P.map(w=>w[j]), tableRead=row.map(t=>t.left.rounded);
  const worst=max(row.flatMap(t=>[abs(t.left.raw-t.left.rounded),abs(t.right.raw-t.right.rounded)]));
  need(worst<.25&&tableRead.every((v,k)=>v===target[k]+1&&v===row[k].right.rounded),"warm integers");
  const alt=P.map((w,k)=>[...w.slice(0,j),tableRead[k]]);
  const x=[5,6,11,6,0,6,6,0,6,6,0,6,5,5,5,0].map(v=>v*Q);
  const before=classify(x,P),after=classify(x,alt);
  need(same(before,[0,348160,114688])&&same(after,[11,401408,114688]),"warm classification");
  const sparse=certify(P,id,phi,alpha,U,14), padded=certify(P,id,phi,alpha,U);
  need(sparse.quarter&&!sparse.lookup&&same(sparse.nearest,tableRead),"warm interval");
  need(!padded.quarter&&padded.half&&!padded.lookup,"coarser bound");
  return {id,repeats,scale,sparse,padded,offAxisMax:max(phi.slice(0,j).map(abs)),target,tableRead,
          worst,x,before,after};
}
// Observations only, not claimed reachable by a specific address history.
function boundary(P,code){
  const w=P[0],p=code.projection(144,0);
  const fp=new Float32Array(1),bits=new Uint32Array(fp.buffer);
  for(let i=0;i<256;i++){
    const phi=tab(16,j=>j?F(((17*j+13*i)%37-18)/65521):0);
    fp[0]=(5.5*U/alpha-sum(w.map((a,j)=>a*phi[j])))/w[0];
    const center=bits[0];
    for(let step=-10;step<=10;step++){
      bits[0]=center+step;phi[0]=fp[0];
      const {left,right}=compare(w,phi,p,false);
      if(left.rounded===right.rounded)continue;
      need([left,right].every(t=>abs(t.raw-t.rounded)>.49),"quarter guard");
      need(phi.every(x=>x>=-2.25&&x<=3.75),"legal box");
      const sparse=certify(P,144,phi,alpha,U,14);
      need(!sparse.quarter&&!sparse.half&&!sparse.lookup,"boundary interval");
      return {phi,sparse,initial:p.initial,h:p.h,left,right,guard_rejects_both:true};
    }
  }
  throw Error("no boundary witness");
}
function negative(P){
  const bad=[[-1,0,alpha,U,1024],[1017,0,alpha,U,1024],[144,NaN,alpha,U,1024],
             [144,Infinity,alpha,U,1024],[144,.1,alpha,U,1024],[144,-2.5,alpha,U,1024],
             [144,4,alpha,U,1024],[144,0,alpha,.15,1024],[144,0,.21,U,1024],
             [144,0,alpha,U,13]];
  for(const [id,v,a,u,n] of bad){
    let caught=false;
    try{certify(P,id,tab(16,()=>v),a,u,n)}catch{caught=true}
    need(caught,"bad contract accepted");
  }
  const allZero=tab(16,()=>0);
  const tiny=tab(16,j=>(j%2===0?1:-1)*2**-149);
  need(certify(P,143,tiny,alpha,U).lookup,"subnormal");
  // Same observations, different target. Not every valid observation identifies an address.
  need(certify(P,143,allZero,alpha,U).lookup&&!certify(P,144,allZero,alpha,U).lookup,
       "support boundary");
  return bad.length;
}
function execute(record){
  const {p,nnz,l1}=table(record),code=standardCode();
  need(alpha<=.205&&U>=.16,"scales");
  const ties=[-1.5,-.5,.5,1.5,2.5,3.5,5.5-2**-30,5.5+2**-30].map(rint);
  need(same(ties,[-2,0,0,2,2,4,5,6]),"RN-even");
  return {schema:"compact_bound.v1",source_revision:REV,source_sha256:PIN,
    model_weights_loaded:false,hia_invoked:false,nominal_simulation_only:true,
    coordinates:record.coordinates.length,l1,nnz,alpha,U,observed_error:record.edited.error,
    worst_cross_correlation:max(code.mu.slice(1)),padded:budget(1024,16),sparse:budget(14,14),
    ties,bad_inputs_rejected:negative(p),cold:cold(p,code),warm:warm(p,code),boundary:boundary(p,code)};
}
if(typeof module!=="undefined"){
  module.exports={execute,certify};
  if(require.main===module){
    const fs=require("fs"), crypto=require("crypto"),path=require("path");
    const data=fs.readFileSync(process.argv[2]||path.join(__dirname,"receipt_physical.json"));
    need(crypto.createHash("sha256").update(data).digest("hex")===PIN,"frozen record");
    process.stdout.write(JSON.stringify(execute(JSON.parse(data)),null,2)+"\n");
  }
}
