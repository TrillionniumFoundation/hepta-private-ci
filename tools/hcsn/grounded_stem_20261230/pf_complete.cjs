'use strict';
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
ok(process.argv.length===3,'usage: node pf_complete.cjs CHECKOUT_ROOT');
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
  "tools/parameter_field/completion_readout.py": "5530580cffb0a4f025a5d2b7190346b0a049aab5981cf9aeafc5008e96c989d6",
  "tools/parameter_field/metric_margin_readout.py": "f5163b02e8f935fdcca85b3753f8ad450b12c3a1b559b1be52017477ad3a9510"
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
    ok(cfg.dt_min===.02&&cfg.dt_max===1&&cfg.initial_ready===.5&&cfg.initial_boundary===.5&&cfg.rms_eps===1e-6);
    ok(x("blocks.0.drive.weight").every((v,i)=>v===(i===0?.25:i===4?-.25:0)));
    for(const key of ["drive.bias","out.bias","time.weight"])ok(x("blocks.0."+key).every(v=>v===0));
    const time=x("blocks.0.time.bias")[0];
    ok(x("blocks.0.time.bias").every(v=>v===time));
    const panel=d.checkpoints.map((c,k)=>[c,k]).filter(([c,k])=>k%2||k===24).map(([c,k])=>{
      const a=c.organ.states[n];ok(a.core_id===meta.core_id&&a.cursor===(k>>1)+1);
      ok(a.physical_time===a.cursor&&a.receipt===0&&a.receipt_cursor===-1);
      return [k===24?0:d.payloads[k].observation,a.boundary[0],a.memory.flat(),c.organ.margins[n==="fast"?0:1]];
    });
    data[n]={panel,time,parent:meta.identity};
  }
  return data;
}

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

function adjacent(x,direction){
  ok(x!==0&&Math.fround(x)===x);
  const a=new Float32Array([x]),u=new Uint32Array(a.buffer);
  u[0]+=direction*Math.sign(x);return a[0];
}
function choices(num,den){
  const y=rne(num,den),d=Z(y)*den-num*BigInt(S);
  return d===0n?[y]:[y,adjacent(y,d>0n?-1:1)];
}


const SCALE=BigInt(S);
const range=n=>Array.from({length:n},(_,j)=>j);
const sum=(v)=>v.reduce((x,y)=>x+y,0n);
const inner=(u,v)=>sum(u.map((a,i)=>a*v[i]));
const half=[0,1,0,0,0,0,1];
const original=[0,0,1,-1,0,0,0],W=original.map(BigInt);
const twice=v=>[2n*v[0],v[1],2n*v[2],2n*v[3],2n*v[4],2n*v[5],v[6],v[6],0n,0n,v[1]];
function features(x,b,t){
  ok(b[2]===b[3]&&t[2]===t[3]);
  return [x,1,...b.slice(0,2).map(y=>Math.fround(1/3)*(3*(y-.375))),...t.map(v=>2*v-1),0,0,1];
}
function cases(panel){
  const rows=panel.map(([x,b,t])=>features(x,b,t));
  const X=rows.slice(0,11),Y=panel.slice(1,12).map(row=>row[0]);
  const C=X.map((x,i)=>x.slice(0,7).map(v=>Z(v)*BigInt(Y[i])));
  const b=C.map(c=>SCALE/8n-inner(c,W));
  ok(b.every(v=>v>0n));
  return {rows,X,Y,C,b};
}
function geometry(retain){
  const P=retain.map(row=>row.slice(0,7).map(Z));
  return range(7).map(i=>range(7).map(j=>(i===j?SCALE*SCALE>>BigInt(half[i]):0n)+sum(P.map(r=>r[i]*r[j]))));
}
// Bareiss integer elimination on the symmetric saddle-point matrix.
function solve(G,C,b){
  const m=C.length,d=7+m;
  const M=G.map((r,j)=>r.concat(C.map(c=>c[j]),0n));
  for(let i=0;i<m;i++)M.push(C[i].concat(Array(m).fill(0n),b[i]));
  let prev=1n;
  for(let k=0;k<d;k++){
    const p=M[k][k];
    if(!p)return null;
    for(let i=k+1;i<d;i++)for(let j=k+1;j<=d;j++){
      const num=M[i][j]*p-M[i][k]*M[k][j];
      ok(num%prev===0n);M[i][j]=num/prev;
    }
    prev=p;
  }
  const den=absZ(prev),u=Array(d).fill(0n);
  for(let i=d-1;i>=0;i--){
    const z=M[i][d]*den-inner(M[i].slice(i+1,d),u.slice(i+1));
    ok(z%M[i][i]===0n);u[i]=z/M[i][i];
  }
  const x=u.slice(0,7),lambda=u.slice(7).map(v=>-v);
  ok(C.every((c,i)=>inner(c,x)===b[i]*den));
  ok(G.every((g,j)=>inner(g,x)===sum(C.map((c,i)=>c[j]*lambda[i]))));
  return {x,lambda,den};
}
function *subsets(n,k,s=0,A=[]){
  if(!k){yield A;return}
  for(let i=s;i<=n-k;i++)yield*subsets(n,k-1,i+1,A.concat(i));
}
const fraction=(n,d)=>{
  if(!n)return 0;
  const shift=v=>BigInt(Math.max(0,absZ(v).toString(2).length-53));
  const a=shift(n),b=shift(d);
  return Number(n>>a)/Number(d>>b)*2**Number(a-b);
};
function solveActive(G,C,b,fixed=false,hold=null){
  if(fixed&&C.length>7)return null;
  for(let k=Math.min(hold?6:7,C.length);k>=1;k--){
    for(const ids of subsets(C.length,k)){
      const sol=solve(G,ids.map(i=>C[i]).concat(hold?[hold]:[]),ids.map(i=>b[i]).concat(hold?[0n]:[]));
      if(sol&&(fixed||sol.lambda.slice(0,k).every(z=>z>=0n))&&C.every((c,i)=>inner(c,sol.x)>=b[i]*sol.den)){
        ok(!fixed||ids.length===C.length);
        const {x,den}=sol,num=x.map((v,i)=>v+W[i]*den);
        const frob=Math.sqrt(fraction(3n*inner(x.map((a,i)=>a*BigInt(2-half[i])),x),den**2n));
        const energy=fraction(3n*inner(x,G.map(g=>inner(g,x))),den**2n*SCALE**2n);
        const v=twice(num),dv=2n*den,nearest=v.map(z=>rne(z,dv));
        const normSq=3n*inner(x.map((a,i)=>a*BigInt(2-half[i])),x);
        return {ids,num,v,dv,frob,energy,nearest,within12:normSq<=144n*den**2n};
      }
    }
    if(fixed)break;
  }
  return null;
}


function protectQuery(sol,T,r){
  const parentMargin=inner(r,parent),ids=[0,2,3,4,5,6];
  function drift(v){
    const perturb=w=>sum(w.map(absZ))*(SCALE/E)*(B+1n)+sum(r.map((x,i)=>absZ(x*w[i])));
    return 2n*(B*absZ(inner(r,v)-parentMargin)+perturb(v)+perturb(parent));
  }
  const nearest=metrics(sol.nearest.map(Z),T,[]);
  let tested=0,certified=0;
  for(const power of [0,20,16,12,8,4]){
    const q=1n<<BigInt(power),d=q*sol.dv;
    const menus=ids.map(j=>choices(sol.v[j]*q+(power?sol.v[j]-sol.dv*(parent[j]/SCALE):0n),d));
    let best=null;
    function recur(a){
      if(a.length<ids.length){for(const z of menus[a.length])recur(a.concat(z));return}
      const row=[a[0],0,a[1],a[2],a[3],a[4],a[5],a[5],0,0,0];
      const intercept=parentMargin-inner(r,row.map(Z));
      for(const split of [true,false]){
        row[1]=rne(intercept,(split?2n:1n)*SCALE**2n);
        row[10]=rne(intercept-Z(row[1])*SCALE,SCALE**2n);
        tested++;
        const v=row.map(Z),m=metrics(v,T,[]),guard=drift(v);
        if(m.min<U/4n||guard*500000n>U)continue;
        certified++;
        if(!best||m.cost<best.cost)best={...m,guard,split,row:row.slice()};
      }
    }
    recur([]);
    if(best)return {
      norm:Math.sqrt(Number(best.cost))/S,idealWithin12:sol.within12,storedWithin12:best.cost<=144n*SCALE**2n,
      nearestRow:sol.nearest,nearestExactOK:nearest.minRaw*8n>=SCALE**2n,nearestRobust:nearest.min>=U/4n,
      nearestMargin:2*Number(nearest.minRaw)/S**2,nearestQueryBound:Number(drift(sol.nearest.map(Z)))/Number(U),
      energy:Number(best.objective)/2/S**4,tested,certified,power,
      interceptSplit:best.split?'half':'full',robustMargin:Number(best.min)/Number(U),
      oldQueryUpper:Number(best.guard)/Number(U),upperNumerator:String(best.guard),
      marginNumerator:String(best.min),denominatorPower:247,positiveRow:best.row};
  }
  throw Error('query protection unresolved');
}

const E=1n<<40n,B=1n<<47n,U=B*SCALE*SCALE;
const parent=[0,0,1,-1,0,0,0,0,0,0,0].map(Z);
function metrics(v,T,R){
  const cost=6n*sum(v.map((x,i)=>(x-parent[i])**2n));
  const drift=R.map(a=>inner(a,v)-inner(a,parent)),risk=sum(drift.map(z=>6n*z*z));
  const objective=cost*SCALE**2n+risk;
  const uncertainty=sum(v.map(absZ))*(B+1n)*(SCALE/E);
  let min=null,minRaw=null;
  for(const a of T){
    const val=inner(a,v);
    const error=uncertainty+sum(a.map((x,j)=>absZ(x*v[j])));
    const floor=2n*(B*val-error);
    if(min===null||min>floor)min=floor;
    if(minRaw===null||minRaw>val)minRaw=val;
  }
  return {cost,risk,objective,min,minRaw};
}
function lattice(sol,T,R){
  const exact=metrics(sol.nearest.map(Z),T,R);
  let tested=0,certified=0;
  for(const power of [0,20,16,12,8,4]){
    const q=1n<<BigInt(power),p=power?q+1n:q;
    const menu=sol.v.slice(0,7).map(v=>choices(v*p,sol.dv*q));
    let best=null;
    function visit(a){
      if(a.length<7){for(const x of menu[a.length])visit(a.concat(x));return}
      const row=a.concat(a[6],0,0,a[1]),m=metrics(row.map(Z),T,R);
      tested++;
      if(m.min<U/4n)return;
      certified++;
      if(!best||m.objective<best.objective)best={...m,row};
    }
    visit([]);
    if(best){
      const norm=Math.sqrt(Number(best.cost))/S;
      return {norm,nearestRow:sol.nearest,storedWithin12:best.cost<=144n*SCALE**2n,
        idealWithin12:sol.within12,energy:Number(best.objective)/2/S**4,
        driftNorm:Math.sqrt(Number(best.risk))/S**2,nearestMargin:2*Number(exact.minRaw)/S**2,
        nearestExactOK:exact.minRaw*8n>=SCALE**2n,nearestRobust:exact.min>=U/4n,
        tested,certified,power,robustMargin:Number(best.min)/Number(U),
        marginNumerator:String(best.min),denominatorPower:247,positiveRow:best.row};
    }
  }
  throw Error('F32 enclosure unresolved');
}
function stepper(time){
  const dt=.02+.98/(1+Math.exp(-time));
  const kernels=[-1,0,1].map(s=>{
    const z=.825-.25*s/Math.sqrt(.500001),e=Math.exp(-z),r=-Math.expm1(-z);
    const c=r**2*(469/2474*(2+e)+2944/11133*(3+2*e+e*e))+640/3711*(z*e**4-r);
    const h=(.625+.5*z)*e*e,p=(1+3*z)*Math.exp(-3*z);
    const λ=.5+h,u=.5/λ,D=Math.exp(-.75*dt),A=Math.exp(-λ*dt),g=.1875*h*(D-A)/(λ-.75);
    return {D,A,g,s:(1-A)*u,t:(1-D)*(3*c+9*p+4*u*h)/16-g*u};
  });
  const a=Array(4).fill(.5),b=a.slice(),q=a.slice();
  return x=>{
    ok(x===1||x===-1);
    for(let i=0;i<4;i++){
      const k=kernels[i===0?1+x:i===1?1-x:1];
      b[i]=k.D*b[i]+k.g*a[i]+k.t;
      a[i]=k.A*a[i]+k.s;
      q[i]=Math.exp(-1)*q[i]-Math.expm1(-1)*b[i];
    }
    return features(x,b,q);
  };
}
function consume(time,input,row,Y,X){
  const field=new Float32Array(28*11);
  for(const j of [8,12,20])for(let i=0;i<11;i++){
    field[11*j+i]=-row[i];field[11*(j+1)+i]=row[i];
  }
  const step=stepper(time);
  let x=input,peak=0,m=Infinity,firstWrong=0;
  const output=[];
  for(let i=0;i<Y.length;i++){
    const h=step(x);
    if(!firstWrong)peak=Math.max(peak,...h.map((z,k)=>Math.abs(z-X[i][k])));
    const logits=range(28).map(k=>h.reduce((s,t,j)=>s+t*field[k*11+j],0));
    const diff=[8,12,20].map(k=>logits[k+1]-logits[k]);
    ok(diff.every(z=>z===diff[0]));
    m=Math.min(m,diff[0]*Y[i]);
    x=diff[0]>0?1:-1;
    output.push(x);
    if(!firstWrong&&x!==Y[i])firstWrong=i+1;
  }
  ok(peak<=2**-40);
  return {firstWrong,minimumSigned:m,inputDrift:peak,output};
}
function sumBaseline(H,Y){
  const v=parent.map(z=>Number(z)/S);
  for(let i=0;i<Y.length;i++){
    const a=H[i],d=a.reduce((z,x,j)=>z+x*Number(parent[j])/S,0);
    const α=(Y[i]/8-d)/a.reduce((z,x)=>z+x*x,0);
    for(let j=0;j<11;j++)v[j]+=a[j]*α;
  }
  return v.map(Math.fround);
}
function contradiction(C){
  const rows=C.slice(0,8),q=rows.map((_,i)=>idet(rows.filter((_,j)=>j!==i))*(i%2?-1n:1n));
  ok(q.every(v=>v!==0n));
  ok(range(7).every(j=>inner(q,rows.map(a=>a[j]))===0n));
  const aug=idet(rows.map(a=>a.concat(SCALE/8n)));
  ok(aug!==0n);
  return {negatedLabels:q.flatMap((x,i)=>x<0n?[i+1]:[]),
    exactCofactorBits:q.map(x=>absZ(x).toString(2).length),augmentedBits:absZ(aug).toString(2).length};
}
function profile({panel,parent:identity,time}){
  const {C,b,X,Y,rows}=cases(panel);
  ok(idet(C.slice(0,7))!==0n);
  const P=rows.map(r=>r.map(Z)),input=panel[0][0];
  const baseRow=parent.map(x=>Number(x)/S),base=consume(time,input,baseRow,Y,X);
  const casesOut=range(11).map(index=>{
    const n=index+1,c=C.slice(0,n),rhs=b.slice(0,n),labels=Y.slice(0,n);
    const T=P.slice(0,n).map((a,i)=>a.map(x=>x*BigInt(labels[i])));
    const A=geometry([]);
    const exact=solveActive(A,c,rhs,true),addRow=sumBaseline(X,labels),add=consume(time,input,addRow,labels,X);
    function fit(teacher,hold=false){
      const chosen=solveActive(teacher?geometry(rows):A,c,rhs,false,hold?P[12].slice(0,7):null);
      ok(chosen);
      const f=hold?protectQuery(chosen,T,P[12]):lattice(chosen,T,teacher?P:[]);
      const m=metrics(f.positiveRow.map(Z),T,P);
      const consumer=consume(time,input,f.positiveRow,labels,X);
      ok(!consumer.firstWrong&&consumer.minimumSigned>=.25);
      const measuredDrift=Math.sqrt(Number(m.risk))/S**2;
      const oldQueryShift=2*Number(inner(f.positiveRow.map(Z),P[12])-inner(parent,P[12]))/S**2;
      const nearestConsumer=consume(time,input,f.nearestRow,labels,X);
      return {nearestSigned:nearestConsumer.minimumSigned,nearestFirstWrong:nearestConsumer.firstWrong,active:chosen.ids.map(i=>i+1),realNorm:chosen.frob,realEnergy:chosen.energy,
              ...f,driftNorm:measuredDrift,oldQueryShift,consumer};
    }
    const joint=fit(false),teacher=fit(true),query=fit(false,true);
    ok(joint.realNorm<=teacher.realNorm+1e-9);
    return {n,interpolationRealNorm:exact?.frob??null,addRow,addFirstWrong:add.firstWrong,joint,teacher,query};
  });
  return {identity,time,input,targets:Y,archivedHidden:rows,contradiction:contradiction(C),base,cases:casesOut};
}


const raw=loadProfile();
const profiles=Object.fromEntries(Object.entries(raw).map(([k,p])=>[k,profile(p)]));
const data=Object.values(profiles).flatMap(p=>p.cases);
const summary={};
for(const name of ['joint','teacher','query']){
  const items=data.map(p=>p[name]);
  const count=fn=>items.filter(fn).length;
  const total=fn=>items.reduce((a,p)=>a+fn(p),0);
  summary[name]={cases:items.length,nearestStrict:count(p=>p.nearestExactOK),
      nearestRobust:count(p=>p.nearestRobust),nearestGreedy:count(p=>!p.nearestFirstWrong),
      nearestObservedMargin:count(p=>p.nearestSigned>=.25),firstBox:count(p=>p.power===0),
      tested:total(p=>p.tested),certified:total(p=>p.certified),robust:count(p=>p.robustMargin>=.25),
      lower:Math.min(...items.map(p=>p.robustMargin)),steps:total(p=>p.consumer.output.length),
      maxInputDrift:Math.max(...items.map(p=>p.consumer.inputDrift)),within12:count(p=>p.storedWithin12)};
}
summary.greedyAdded=data.filter(r=>!r.addFirstWrong).length;
summary.lowerTeacherDrift=data.filter(r=>r.teacher.driftNorm<r.joint.driftNorm).length;
summary.lowerTeacherQueryDrift=data.filter(r=>Math.abs(r.teacher.oldQueryShift)<Math.abs(r.joint.oldQueryShift)).length;
ok(summary.joint.robust===22&&summary.teacher.robust===22);
console.log(JSON.stringify({main:'10899ee0fc80165b89f150c646f132eaf5ab989b',pinned,summary,profiles},null,2));
