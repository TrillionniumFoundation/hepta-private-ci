// Exact-action cross-check using a Cholesky solve after merging repeated protected coordinates.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';

function mat(n,m){return Array.from({length:n},()=>new Float64Array(m));}
function dot(a,b){
  let s=0;
  for(let j=0;j<a.length;j++)s+=a[j]*b[j];
  return s;
}
function unit(a){
  const n=Math.sqrt(dot(a,a));
  return Float64Array.from(a,x=>x/n);
}
function kernel(a,b){return a.map(x=>Float64Array.from(b,y=>dot(x,y)**2));}
function chol(k){
  const n=k.length,L=mat(n,n);
  for(let i=0;i<n;i++)for(let j=0;j<=i;j++){
    let v=k[i][j];
    for(let a=0;a<j;a++)v-=L[i][a]*L[j][a];
    if(i===j){check(v>1e-12,"dependent basis");L[i][j]=Math.sqrt(v);}
    else L[i][j]=v/L[j][j];
  }
  return L;
}
function solve(l,v){
  const out=Float64Array.from(v);
  for(let i=0;i<l.length;i++){
    for(let j=0;j<i;j++)out[i]-=l[i][j]*out[j];
    out[i]/=l[i][i];
  }
  for(let i=l.length-1;i>=0;i--){
    for(let j=i+1;j<l.length;j++)out[i]-=l[j][i]*out[j];
    out[i]/=l[i][i];
  }
  return out;
}
function prepare({z,names,ys,mask}){
  const unique=new Map(z.slice(712,1184).map(row=>[row.join(","),row]));
  const old=[...unique.values()].map(unit);
  check(old.length===468);
  const ids=Array.from({length:712},(_,i)=>i).filter(i=>mask[i]);
  const u=ids.map(i=>unit(z[i]));
  const l=chol(kernel(old,old)),cross=kernel(u,old),proj=cross.map(h=>solve(l,h));
  const gram=kernel(u,u);
  for(let i=0;i<u.length;i++)for(let j=0;j<u.length;j++){
    gram[i][j]-=(dot(proj[i],cross[j])+dot(proj[j],cross[i]))/2;
    if(i===j)gram[i][j]+=1;
  }
  const prior=names.map(a=>{
    const p=Float64Array.from(a);
    p[63]=0;
    return unit(p).map(v=>v/2);
  });
  const target=ids.map(i=>Float64Array.from(prior,(w,j)=>Number(ys[i]===j)-dot(w,z[i])/31));
  return {ids,old,u,proj,prior,target,gram,mask};
}
function compile(prep,state) {
  const {ids,old,u,proj,prior,target,gram,mask}=prep;
  const a=ids.map((id,i)=>mask[id]&state?i:-1).filter(i=>i>=0);
  const l=chol(a.map(i=>a.map(j=>gram[i][j])));
  const centers=[...a.map(i=>u[i]),...old];
  const weights=mat(centers.length,60);
  for(let j=0;j<60;j++){
    const c=solve(l,a.map(i=>target[i][j]));
    for(let i=0;i<a.length;i++){
      weights[i][j]=c[i];
      const row=proj[a[i]];
      for(let k=0;k<old.length;k++)weights[a.length+k][j]-=c[i]*row[k];
    }
  }
  const tensor=mat(2080,60);
  if(a.length) for(let n=0;n<centers.length;n++){
    const v=centers[n],w=weights[n];
    for(let i=0,r=0;i<64;i++)for(let k=i;k<64;k++){
      const mult=v[i]*v[k],row=tensor[r++];
      for(let j=0;j<60;j++)row[j]+=mult*w[j];
    }
  }
  return {prior,tensor,size:a.length};
}
function triangular(z){
  const out=new Float64Array(2080);
  for(let i=0,k=0;i<64;i++)for(let j=i;j<64;j++)out[k++]=z[i]*z[j]*(i===j?1:2);
  return out;
}
function multiply(x,w){
  const v=new Float64Array(60);
  for(let i=0;i<w.length;i++){
    const t=x[i],a=w[i];
    if(t===0)continue;
    for(let j=0;j<60;j++)v[j]+=t*a[j];
  }
  return v;
}
function top(scores) {
  let y=0;
  for(let j=1;j<60;j++)if(scores[j]>scores[y])y=j;
  return y;
}

function check(x,desc='integrity') { if(!x) throw Error(desc); }
function fixed(x){
  const a=x*268435456,b=Math.floor(a);
  return a-b===0.5 ? b+(b&1) : Math.round(a);
}
function exact(prep,z,k){
  const {prior,tensor,size}=compile(prep,k);
  const parent=prior.map(row=>row.map(fixed));
  const quadratic=tensor.map(row=>row.map(fixed));
  let pMax=0,wMax=0;
  for(const w of parent)for(const x of w)pMax=Math.max(pMax,Math.abs(x));
  for(const w of quadratic)for(const x of w)wMax=Math.max(wMax,Math.abs(x));
  const table=[],choices=[];
  for(let i=712;i<z.length;i++) {
    const row=z[i],g=dot(row,row),length=row.reduce((s,x)=>s+Math.abs(x),0);
    check(length*g*pMax+31*length*length*wMax<2**53,"unsafe products");
    const y=k?multiply(triangular(row),quadratic):new Float64Array(60);
    for(let j=0;j<60;j++)y[j]=31*y[j]+g*dot(row,parent[j]);
    table.push(y);choices.push(top(y));
  }
  return {size,table,choices};
}
function replay(data,expected,hash){
  const {mask,z,ys}=data,prep=prepare(data),heads=[];
  for(let k=0;k<8;k++)heads.push(exact(prep,z,k));
  const raw=heads.map(h=>Uint8Array.from(h.choices));
  const base=heads[0];
  for(const [a,b] of [[1,2],[1,4],[2,4]]){
    const k=a+b,combined=heads[k];
    const supported=new Set(mask.map((m,i)=>m&k?ys[i]:-1).filter(j=>j>=0));
    raw.push(raw[0]);
    for(let mode=0;mode<5;mode++)for(let support=0;support<2;support++){
      for(const ratio of [0,1,2,4,8,16,32]){
        const actions=Uint8Array.from(base.choices);
        for(let t=0;t<actions.length;t++){
          const u=actions[t],v=combined.choices[t];
          if(u===v || (support && (!supported.has(u)||!supported.has(v))))continue;
          const c=heads[a].choices[t]===v,d=heads[b].choices[t]===v;
          if(![true,c||d,c&&d,c,d][mode])continue;
          const x=base.table[t],y=combined.table[t];
          if(4n*(BigInt(y[v])-BigInt(y[u]))>=BigInt(ratio)*(BigInt(x[u])-BigInt(x[v]))) actions[t]=v;
        }
        raw.push(actions);
      }
    }
  }
  const bad=raw.map((x,i)=>hash(x)===expected.row_sha256[i]?null:i).filter(x=>x!==null);
  const binary = new Uint8Array(raw.length*9112);
  raw.forEach((x,i)=>binary.set(x,9112*i));
  return {bad,sha:hash(binary),size:heads.map(h=>h.size),raw};
}

const input=JSON.parse(readFileSync(0,'utf8'));
const fixedRecord=JSON.parse(readFileSync(new URL('./conditional_lock.json',import.meta.url),'utf8'));
check(input.z.length===9824 && input.ys.length===712 && input.mask.length===712);
check(input.z.every(v=>v.length===64 && v[63]===31 && v.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=124)));
check(input.names.length===60 && input.names.every(v=>v.length===64));
const digest = x=>createHash("sha256").update(x).digest("hex");
const {bad,sha,size}=replay(input,fixedRecord,digest);
check(bad.length===0 && sha===fixedRecord.sha256);
console.log(JSON.stringify({sha256:sha,sizes:size,matched:fixedRecord.row_sha256.length}));
