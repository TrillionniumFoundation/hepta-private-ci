'use strict';
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
ok(process.argv.length===3,'usage: node pf_shift.cjs CHECKOUT_ROOT');
const read=n=>fs.readFileSync(path.join(process.argv[2],n));
const str=b=>Buffer.from(b).toString('utf8');
const digest=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const inflate=(bytes,n)=>require('node:zlib').inflateRawSync(bytes,{maxOutputLength:n});
const gunzip=b=>require('node:zlib').gunzipSync(b);

function npy(bin) {
  const view=new DataView(bin.buffer,bin.byteOffset,bin.length);
  ok(str(bin.subarray(1,6))==='NUMPY'&&bin[6]===1);
  const i=10+view.getUint16(8,true),meta=str(bin.subarray(10,i));
  const dtype=meta.match(/'descr': '([^']+)'/)[1];
  const shape=meta.match(/'shape': \(([^)]*)/)[1].split(',').map(x=>x.trim()).filter(Boolean).map(Number);
  ok(meta.includes("'fortran_order': False"));
  const raw=bin.subarray(i);
  return {shape,dtype,raw};
}

function unpack(bin){
  // Pinned NPZ, classic central directory and possibly ZIP64 local headers.
  const d=new DataView(bin.buffer,bin.byteOffset,bin.length);
  const w=i=>d.getUint16(i,true),u=i=>d.getUint32(i,true),end=bin.length-22;
  ok(u(end)===0x06054b50);
  let p=u(end+16); const dict={};
  for(let k=0;k<w(end+10);k++) {
    ok(u(p)===0x02014b50);
    const n=str(bin.subarray(p+46,p+46+w(p+28)));
    const off=u(p+42),start=off+30+w(off+26)+w(off+28),method=w(p+10);
    ok(u(off)===0x04034b50&&[0,8].includes(method)&&n.endsWith('.npy')&&!Object.hasOwn(dict,n));
    const bytes=bin.subarray(start,start+u(p+20)),raw=method===8?inflate(bytes,u(p+24)):bytes;
    ok(raw.length===u(p+24));
    dict[n]=npy(raw);
    p+=46+w(p+28)+w(p+30)+w(p+32);
  }
  ok(p===end);
  return dict;
}

function unpackTar(raw){
  const out={};let pos=0;
  while(pos+512<=raw.length){
    const h=raw.subarray(pos,pos+512);
    if(h.every(x=>x===0))break;
    const text=(k,n)=>str(h.subarray(k,k+n)).split('\0')[0];
    const name=text(0,100),n=parseInt(text(124,12),8);
    ok(text(257,5)==='ustar'&&text(345,155)===''&&!Object.hasOwn(out,name));
    ok(h[156]===48||h[156]===0);
    ok(h.reduce((s,c,i)=>s+(i>=148&&i<156?32:c),0)===parseInt(text(148,8),8));
    out[name]=raw.subarray(pos+512,pos+512+n);pos+=512*(1+Math.ceil(n/512));
  }
  ok(raw.subarray(pos).every(b=>!b));
  return out;
}

const pinned={
  "tools/hcsn/clock_organ_20261230/model.py": "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6",
  "tools/hcsn/evidence_cell_20261230/results/evidence_fast.npz": "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187",
  "tools/hcsn/evidence_cell_20261230/results/evidence_slow.npz": "7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316",
  "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
  "tools/hcsn/clock_organ_owner_20261230/results/RAW_EVIDENCE.tar.gz": "4ab01ee8ff6df51205bfd40d1cf501c8e7efd091b9e4e9e1fe36fb7cdc179594",
  "tools/parameter_field/margin_readout.py": "92f299f2ebc53e6447cf6d62be6e88943d94749a3ae8b90a2a443bff6deb9cd1",
  "tools/parameter_field/summary_transport.py": "6af2dbf452d6e2f81ec947b970160b3207368404532717830608d75ac30e18cf"
};
function loadProfile(){
  const raw={};
  for(const [n,h] of Object.entries(pinned)){
    raw[n]=read(n);ok(digest(raw[n])===h,n);
  }
  const tar=unpackTar(gunzip(raw['tools/hcsn/clock_organ_owner_20261230/results/RAW_EVIDENCE.tar.gz']));
  const d=JSON.parse(str(tar['DIRECT_REFERENCE.json'])),data={};
  ok(d.checkpoints.length===25);
  for(const n of ['fast','slow']){
    const file='tools/hcsn/evidence_cell_20261230/results/evidence_'+n+'.npz';
    const npz=unpack(raw[file]);
    const meta=JSON.parse(str(npz["metadata.npy"].raw)),cfg=JSON.parse(meta.config);
    ok(meta.backend==="numpy"&&!meta.exact_receipt&&cfg.residual_scale===1&&cfg.layers===1&&cfg.width===4&&cfg.input_dim===32);
    ok(d.identity.models[n].core_id===meta.core_id&&d.identity.artifacts[n]===pinned[file]);
    function x(name){
      const {raw,dtype}=npz[name+".npy"];ok(dtype==="<f4"||dtype==="<f8");
      const size=dtype==="<f4"?4:8,v=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
      return Array.from({length:raw.length/size},(_,i)=>size===4?v.getFloat32(4*i,true):v.getFloat64(8*i,true));
    }
    ok(x("rates").join()==="1"&&x("memory_weights").join()==="1");
    ok(x("input_projection.weight").every((v,i)=>v===Number(i===0)));
    ok(x("input_projection.bias").join()==="0,1,0,0");
    for(const name of ["gate.weight","gate.bias","out.bias"])ok(x("blocks.0."+name).every(v=>!v));
    ok(x("blocks.0.out.weight").every((v,i)=>v===([8,13].includes(i)?Math.fround(1/3):0)));
    const a=x('readout');ok(a.length===28*11);
    a.forEach((v,i)=>{
      const j=Math.floor(i/11),k=i%11;
      const s=[9,13,21].includes(j)?1:[8,12,20].includes(j)?-1:0;
      ok(v===s*(Number(k===2)-Number(k===3)));
    });
    data[n]=d.checkpoints.map((c,k)=>[c,k]).filter(([c,k])=>k%2||k===24).map(([c,k])=>{
      const a=c.organ.states[n];ok(a.core_id===meta.core_id&&a.cursor===(k>>1)+1);
      ok(a.physical_time===a.cursor&&a.receipt===0&&a.receipt_cursor===-1);
      return [k===24?0:d.payloads[k].observation,a.boundary[0],a.memory.flat(),c.organ.margins[n==="fast"?0:1]];
    });
  }
  return data;
}



function adjacent(x,direction){
  ok(x!==0&&Math.fround(x)===x);
  const a=new Float32Array([x]),u=new Uint32Array(a.buffer);
  u[0]+=direction*Math.sign(x);return a[0];
}
function choices(num,den){
  const y=rne(num,den),d=Z(y)*den-num*BigInt(S);
  return d===0n?[y]:[y,adjacent(y,d>0n?-1:1)];
}
const absdot=(a,b)=>a.reduce((s,x,j)=>s+absZ(Z(x)*Z(b[j])),0n);
function lattice(H,h,w,menus){
  const B=1n<<47n,U=BigInt(S)**2n*B;
  const values=x=>Number(x)/Number(U);
  let tested=0,strict=0,robust=0,best=null;
  function visit(v){
    if(v.length<menus.length){for(const x of menus[v.length])visit([...v,x]);return}
    tested++;
    const nominal=-2n*B*exactdot(h,v);
    if(nominal<U/4n)return;
    strict++;
    const floor=nominal-2n*absdot(h,v);
    if(floor<U/4n)return;
    robust++;
    let peak=0n;
    for(const a of H){
      const drift=2n*(B*absZ(exactdot(a,v)-exactdot(a,w))+absdot(a,v)+absdot(a,w));
      if(drift>peak)peak=drift;
    }
    const cost=v.reduce((z,x,i)=>z+(Z(x)-Z(w[i]))**2n,0n);
    if(!best||best.peak>peak||best.peak===peak&&best.cost>cost)best={v,peak,cost,floor};
  }
  visit([]);
  ok(tested<=512&&best!==null);
  ok(best.peak*100000000000n<5908n*U);
  ok((best.floor-U/4n)*100000000000n>9n*U);
  return {tested,strict,robust,exact_denominator_exponent:247,
    exact_lower_numerator:String(best.floor),exact_upper_numerator:String(best.peak),
    target_floor:values(best.floor),protected_ceiling:values(best.peak),
    norm:Math.sqrt(6*Number(best.cost))/S,selected:best.v};
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const diff=(a,b)=>a.map((x,i)=>x-b[i]);
const norm=x=>Math.hypot(...x);
const unit=x=>x.map(y=>y/norm(x));
function residual(h,Q){
  let p=h.slice();
  for(let k=0;k<2;k++)for(const a of Q){const c=dot(p,a);p=diff(p,a.map(x=>x*c))}
  return p;
}
// Exact rank lower witnesses for dyadic matrices. Use integer elimination on selected minors.
const S=2**100, Z=x=>{ok(Number.isInteger(S*x));return BigInt(S*x)};
function idet(A){
  const M=A.map(a=>a.slice()),n=M.length;
  if(!n)return 1n;
  let prev=1n,sign=1n;
  for(let i=0;i<n-1;i++){
    let k=i;while(k<n&&!M[k][i])k++;
    if(k===n)return 0n;
    if(i!==k){[M[k],M[i]]=[M[i],M[k]];sign=-sign}
    for(let j=i+1;j<n;j++)for(let l=i+1;l<n;l++){
      const v=M[j][l]*M[i][i]-M[j][i]*M[i][l];
      ok(!(v%prev));M[j][l]=v/prev;
    }
    prev=M[i][i];
  }
  return sign*M[n-1][n-1];
}
const absZ=x=>x<0n?-x:x;
const cofactor=(G,i,j)=>(i+j)%2?-idet(G.filter((r,k)=>k!==i).map(r=>r.filter((x,l)=>l!==j))):idet(G.filter((r,k)=>k!==i).map(r=>r.filter((x,l)=>l!==j)));
function witness(A,index){
  const U=A.slice(0,index.length).map(r=>index.map(i=>Z(r[i]))),z=idet(U);
  const max=U.reduce((a,_,i)=>{const s=U.reduce((b,_,j)=>b+absZ(cofactor(U,j,i)),0n);return a<s?s:a},0n);
  ok(z!==0n);
  let exponent=0;while((absZ(z)<<BigInt(exponent))<=BigInt(U.length)*BigInt(S)*max)exponent++;
  const abs=z<0n?-z:z;
  return {rows:index.length,sign:z<0n?-1:1,bits:abs.toString(2).length,stable_entry_error_exponent:-exponent};
}
function rne(x,y){
  ok(y>0n);
  if(!x)return 0;
  const a=absZ(x);
  let e=a.toString(2).length-y.toString(2).length;
  if((e>=0?a<y<<BigInt(e):a<<BigInt(-e)<y))e--;
  const k=Math.max(-149,e-23);
  const p=a<<BigInt(Math.max(-k,0)),q=y<<BigInt(Math.max(k,0));
  let n=p/q;const v=2n*(p%q);
  if(v>q||v===q&&n%2n)n++;
  const out=(x<0n?-1:1)*Number(n)*2**k;
  ok(Number.isFinite(out)&&Math.fround(out)===out);
  return out;
}
function solution(H,h,w,margin){
  const A=H.concat([h]).map(row=>row.map(Z)),k=H.length;
  const G=A.map(r=>A.map(s=>r.reduce((z,x,j)=>z+x*s[j],0n)));
  const det=idet(G);ok(det>0n);
  const adj=A.map((_,i)=>cofactor(G,k,i));
  const g=Z(margin)+2n*(Z(h[2])-Z(h[3]));
  const nums=w.map((x,j)=>2n*BigInt(x)*det-g*A.reduce((a,r,i)=>a+r[j]*adj[i],0n));
  const den=2n*det;
  for(const [i,r] of A.entries()){
    const score=r.reduce((z,x,j)=>z+x*(nums[j]-BigInt(w[j])*den),0n);
    ok(i===k?score===-g*det:score===0n);
  }
  return nums.map(x=>choices(x,den));
}
function exactdot(a,b){return a.reduce((s,x,i)=>s+Z(x)*Z(b[i]),0n)}
function profile(panel){
  const H=[],J=[],w=[0,0,1,-1,0,0,0,0,0,0,0],m=.25;
  let t=[.5,.5,.5,.5],t0=t.slice(),drift=0,replica=0;
  const fill=(s,b,t)=>[s,1,...b.slice(0,2).map(x=>Math.fround(1/3)*(3*(x-.375))),...t.map(x=>2*x-1),0,0,1];
  const advance=(a,b,r)=>a.map((v,i)=>Math.exp(-r)*v-Math.expm1(-r)*b[i]);
  for(const [s,b,theta,margin] of panel){
    ok(b[2]===b[3]&&theta[2]===theta[3]);
    t0=advance(t0,b,1);t=advance(t,b,1.3);
    const old=fill(s,b,theta),newer=fill(s,b,t);
    H.push(old);J.push(newer);
    ok(old[6]===old[7]&&newer[6]===newer[7]);
    replica=Math.max(replica,Math.abs(2*dot(old,w)-margin),...diff(t0,theta).map(Math.abs));
    drift=Math.max(drift,...diff(t,theta).map(Math.abs));
  }
  ok(replica<1e-13);
  const idx=[0,1,2,3,4,5,6];
  const rank=[witness(H,idx),witness(J,idx),witness(H.map((r,i)=>r.concat(J[i])),idx.concat([15,16,17]))];
  function patch(k,extra){
    const Q=[];
    for(const a of H.slice(0,k))Q.push(unit(residual(a,Q)));
    const h=H.at(-1),g=m+2*dot(h,w),p=residual(h,Q),rho=norm(p);
    const candidate=w.map((x,i)=>x-.5*(g+extra)*p[i]/(rho*rho)),menus=solution(H.slice(0,k),h,w,m+extra),stored=menus.map(v=>v[0]);
    const signed=-2n*exactdot(h,stored),gap=signed-Z(m)*Z(1);
    const guard=H.slice(0,k).map(a=>2n*(exactdot(a,stored)-exactdot(a,w)));
    const cost=Math.sqrt(1.5)*g/rho;
    return {k,extra,...(extra===0?{bounded:lattice(H.slice(0,k),h,w,menus)}:{}),rho,qr_f32_changes:candidate.filter((x,j)=>Math.fround(x)!==stored[j]).length,ideal_norm:cost,stored_norm:Math.sqrt(6)*norm(diff(stored,w)),
      stored_margin:Number(signed)/S/S,target_ok:gap>=0n,exact_protection:guard.every(d=>!d),
      worst_protected_margin_drift:Math.max(0,...guard.map(d=>Math.abs(Number(d))/S/S)),
      measured_spectrum_margin_change:Math.max(...J.map((x,i)=>2*Math.abs(dot(diff(x,H[i]),stored))))};
  }
  const patches=Array.from({length:7},(_,k)=>patch(k,0));
  const boosted=Array.from({length:7},(_,k)=>patch(k,1e-6));
  return {rank,replica,drift,old_terminal_margin:2*dot(H.at(-1),w),patches,boosted};
}



function switching(){
  const r=1.3,K=(r-1)/(r+1),fixedMaximum=r**(-1/(r-1))*(1-1/r),unit=Math.exp(-1)-Math.exp(-r);
  function history(a,b,u){
    return a.reduce((q,rate,i)=>Math.exp(-rate)*q-Math.expm1(-rate)*u[i],.5);
  }
  // For a fixed schedule and initial q=1/2, exact real sup = half the L1 norm of the
  // segment mass differences. A bang-bang input realizes the support function.
  function bound(a,b){
    let x=1,y=1,sum=0,z=0;
    const u=[];
    for(let j=a.length-1;j>=0;j--){
      const d=-x*Math.expm1(-a[j])+y*Math.expm1(-b[j]);
      sum+=Math.abs(d);u[j]=Number(d>0);z+=(a[j]+b[j])/2;
      x*=Math.exp(-a[j]);y*=Math.exp(-b[j]);
    }
    const actual=history(a,b,u)-history(b,a,u);
    const ceiling=-K*Math.expm1(-z);
    const z0=Math.min(x,y),z1=Math.max(x,y);
    const refined=K*(1-z0*(z0/z1)**(1/(r-1)))-Math.abs(x-y)/2;
    ok(Math.abs(actual-sum/2)<2e-14&&actual<=refined+2e-14&&refined<=ceiling+2e-14);
    return actual;
  }
  const options=[[1,r],[r,1],[.25,.25*r],[.25*r,.25]];
  let best=-1,exceeds=0,replayError=0;
  for(let i=0;i<4**8;i++){
    const a=[],b=[];
    for(let k=0;k<8;k++){const [x,y]=options[(i>>(2*k))&3];a.push(x);b.push(y)}
    const s=bound(a,b);
    best=Math.max(best,s);if(s>fixedMaximum+1e-13)exceeds++;
    if(i%1009===0){
      let m=0;
      for(let q=0;q<256;q++){
        const u=a.map((_,k)=>(q>>k)&1);
        m=Math.max(m,Math.abs(history(a,b,u)-history(b,a,u)));
      }
      replayError=Math.max(replayError,Math.abs(m-s));
    }
  }
  ok(replayError<2e-14);
  const a=[1,r,1,r],b=[r,1,r,1],u=[1,0,1,0];
  const counter=history(b,a,u)-history(a,b,u);
  ok(counter>fixedMaximum&&Math.abs(counter-unit*(1+Math.exp(-1-r)))<1e-14);
  const Z=1+r,target=-K*Math.expm1(-Z);
  const approach=[1,2,4,16,256,4096].map(n=>{
    const d=Z/(n*(1+r));
    const achieved=Math.exp(-d)*Math.expm1(-(r-1)*d)/Math.expm1(-(1+r)*d)*(-Math.expm1(-Z));
    ok(achieved<target+1e-14);return [n,achieved];
  });
  return {r,fixedMaximum,unitMeshFixedMaximum:unit,K,counterFour:counter,Z,target,approach,
    schedules:4**8,all_binary_input_checks:Math.ceil(4**8/1009)*256,best,exceeds_fixed_bound:exceeds};
}



const data=loadProfile(),profiles=Object.fromEntries(Object.entries(data).map(([n,t])=>[n,profile(t)]));
const patches=Object.values(profiles).flatMap(t=>t.patches),boosted=Object.values(profiles).flatMap(t=>t.boosted);
const result={
  source:'d0b741e452cde900e98e4ab5adccda4aa9b50cc2',
  switching:switching(),
  summary:{
    tests:patches.length,rne_target:patches.filter(p=>p.target_ok).length,
    rne_exact_protection_nonempty:patches.filter(p=>p.k>0&&p.exact_protection).length,
    slack_target:boosted.filter(p=>p.target_ok).length,
    neighbors:patches.reduce((s,p)=>s+p.bounded.tested,0),
    certified:patches.reduce((s,p)=>s+p.bounded.robust,0),
    selected:patches.length,upper_drift_strict:5.908e-8,lower_excess_strict:9e-11
  },profiles
};
ok(result.summary.neighbors===6656&&result.summary.certified===3428&&result.summary.rne_target===5);
console.log(JSON.stringify(result,null,2));
