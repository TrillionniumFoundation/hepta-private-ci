// Archive inputs are data only. No dependency on model engines or Python.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {inflateSync} from 'node:zlib';
import {join} from 'node:path';
const read = file => readFileSync(join(process.argv[2],file),'utf8');
const hash = b => createHash('sha256').update(b).digest('hex');
const unpack = b => new Uint8Array(inflateSync(b,{maxOutputLength:1000000}));

// Materials
const stamps = {
  "panel": "9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705",
  "s": "b356f8b371208f17661a2f362a6ad7d96b052afc694af471f00bda0b2000e9e3",
  "q": "ee411323b8925a4221d44948a93a88f1384faec0a2a49c0085362e76613866f6",
  "m": "cdf7aad045496ea3b714f5fd689b5cb96a365f74d865f0e7e65ba6e138763410",
  "e": "b30d5b174d2169069f22d1a361f2d703cc574cfd1b2f81d992b992592ee0f9e1",
  "v": "3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"
};
const anchors = ["f27d3546c18fb35bc97d8cb54c54a28b0b4cd92685c916d753f2b1077415bfa2","f1226de6cf8f1f6c3a3ca681ccb67a92f0b37456dedd1b1e653a31fa3183bec7"];
function check(t,msg) { if (!t) throw new Error(msg); }
function meta(k) {
  const s=read('massive_'+k+'.json');
  check(hash(s)===stamps[k],'metadata '+k);
  return JSON.parse(s);
}
function matrix(k,name,w) {
  const m=meta(k).streams[name];
  const b=new Uint8Array(m.stored_bytes);
  for(let i=0; i*33000<b.length; ++i) {
    const file='massive_'+k+'_'+name+'_'+String(i).padStart(2,'0')+'.json';
    const [start,tag,s]=JSON.parse(read(file));
    const a=Buffer.from(s,'base64');
    check(start===i*33000 && hash(a)===tag,'chunk');
    b.set(a,start);
  }
  check(hash(b)===m.stored_sha256,'stream');
  const data=unpack(b);
  const f=name==='features';
  check(hash(data)===m.unpacked_sha256 && data.length===m.shape[0]*w*(f?1:4),'contents');
  const v=new DataView(data.buffer,data.byteOffset,data.length);
  return Array.from({length:m.shape[0]},(_,i)=>
    Array.from({length:w},(_,j)=>f?v.getInt8(i*w+j)/31:v.getInt32(4*(i*w+j),true)));
}
const sequence = n => Array.from({length:n},(_,i)=>i);
function panels() {
  const p=meta('panel');
  const one=(name,w)=>{
    const count=Array(60).fill(0);
    const rows=p.ids[name].flatMap(([id,k])=>{
      const sort=hash('massive-528c-93/'+id);
      return sequence(w).map(i=>[sort,String(id),w===1?count[k]++%4:i,k]);
    });
    rows.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:a[2]-b[2]);
    const items=rows.map(r=>r.slice(1));
    check(hash(JSON.stringify(items))===p.samples[name].selection,'sequence');
    return items;
  };
  return {train:one('train',1),test:one('test',10),owner:p.owners};
}
function arg(x) {
  let j=0;
  for(let i=1;i<x.length;++i) if(x[i]>x[j])j=i;
  return j;
}
function score(x,ref) {
  if(ref.length<2) return arg(x);
  return arg(x.map((a,j)=>a*ref.length-ref.reduce((u,row)=>u+row[j],0)));
}
function accepted(train,owner) {
  const labels=new Set();
  const classes=sequence(18).map(k=>sequence(60).filter(t=>owner[t]===k));
  for(const src of ['s','q','m']) {
    const d=matrix(src,'domain',18).slice(0,train.length);
    const a=matrix(src,'action',18).slice(0,d.length).map(x=>x.slice(9));
    const route=d.map(r=>score(r,d));
    const group=classes.map((v,k)=>a.filter((_,i)=>route[i]===k));
    check(JSON.stringify(group.map(x=>x.length))===JSON.stringify(meta(src).calibration),'calibration');
    for(let i=0;i<d.length;i++){
      const k=route[i], options=classes[k];
      const j=score(a[i].slice(0,options.length),group[k]);
      if(options[j]===train[i][2])labels.add(i);
    }
  }
  check(labels.size===114,'training support');
  return [...labels].sort((a,b)=>a-b);
}

// Dual Cholesky. The Python reference uses the primal normal equations.
function dot(a,b) {
  let d=0;
  for(let j=0;j<a.length;j++)d+=a[j]*b[j];
  return d;
}
function fitted(rows,train,x,prior) {
  const n=rows.length;
  const l=rows.map(i=>rows.map(j=>dot(x[i],x[j])+(i===j?64:0)));
  for(let i=0;i<n;i++)for(let j=0;j<=i;j++) {
    let d=l[i][j];
    for(let k=0;k<j;k++)d-=l[i][k]*l[j][k];
    if(j===i)check(d>0,'pivot');
    l[i][j]=j===i?Math.sqrt(d):d/l[j][j];
  }
  return prior.map((p,k)=>{
    const u=rows.map(i=>Number(train[i][2]===k)-dot(p,x[i]));
    for(let i=0;i<n;i++){
      for(let j=0;j<i;j++)u[i]-=l[i][j]*u[j];
      u[i]/=l[i][i];
    }
    for(let i=n-1;i>=0;i--){
      for(let j=i+1;j<n;j++)u[i]-=l[j][i]*u[j];
      u[i]/=l[i][i];
    }
    const a=p.slice();
    for(let i=0;i<n;i++)for(let j=0;j<64;j++)a[j]+=x[rows[i]][j]*u[i];
    return a;
  });
}
export function replay() {
  const {train,test,owner}=panels();
  const ok=accepted(train,owner);
  const x=matrix('e','features',63).map(r=>[...r,1]);
  const names=matrix('v','features',63);
  const prior=names.slice(-60).map(r=>{
    const s=.5/Math.sqrt(dot(r,r));
    return [...r.map(v=>v*s),0];
  });
  const batches=[x.slice(1184),names.slice(0,2200).map(r=>[...r,1])];
  const actions=[],training=[null],all=[null];
  for(let mask=1;mask<=15;mask++){
    const ids=ok.filter(i=>mask&(1<<train[i][1]));
    const w=fitted(ids,train,x,prior);
    const guesses=batches.map(z=>z.map(a=>arg(w.map((v,j)=>dot(a,v)-1e-10*j))));
    all.push(guesses);
    actions.push(guesses.map(a=>hash(Uint8Array.from(a))));
    const totals=[0,0,0,0,0,0];
    guesses[0].forEach((g,i)=>{
      const [,lang,truth]=test[i];
      if(lang>=4 && g===truth)totals[lang-4]++;
    });
    training.push(totals);
  }
  check(actions[14].every((v,i)=>v===anchors[i]),'endpoint decisions');
  return {training,actions,all};
}

// Enumerate the complete product of submasks, including infeasible choices.
export function exhaustive(v) {
  const totals=v.map(row=>row?row.reduce((a,b)=>a+b):0);
  const cost=v.map(r=>v.map(s=>r&&s?Math.max(0,...r.map((x,i)=>x-s[i])):0));
  const parents=v.map((_,i)=>[1,2,4,8].filter(b=>i!==b && (i&b)).map(b=>i^b));
  const f=[0];
  let limit=Infinity,best=null,visited=0,count=0;
  const hist=[];
  function run(i,a,b,t){
    if(i===16){
      visited++;
      hist[t]=(hist[t]||0)+1;
      if(t>limit)return;
      if(t<limit){
        best=null;
        limit=t;
        count=0;
      }
      count++;
      // Traversal is lexicographic, retaining the first exact tie.
      if(!best || a>best.total || (a===best.total && b<best.shortfall))
        best={f:f.slice(),total:a,shortfall:b};
      return;
    }
    for(let j=(i===15?15:1);j<=i;j++)if((j&i)===j){
      f[i]=j;
      let u=t;
      for(const p of parents[i])u=Math.max(u,cost[f[p]][j]);
      run(i+1,a+totals[j],Math.max(b,totals[i]-totals[j]),u);
    }
  }
  run(1,0,0,0);
  check(visited===1750329,'cardinality');
  const least={...best,count,limit};
  return {strict:limit===0?least:null,least,visited,hist:Array.from(hist,x=>x||0)};
}
export function chosen(r) {
  const {actions,training}=r;
  const control=[0,1,2,3,4,1,6,3,8,1,10,3,12,13,14,15];
  const {visited,hist,...result}=exhaustive(training);
  return {actions,training,control,result};
}
