'use strict';
const ok=require('node:assert/strict').ok;
const names=['add','subtract','conditional','parity','switch'];
const range=n=>Array.from({length:n},(_,j)=>j),pm=b=>b?1:-1;
const g=1/4,K=12,Q=65536;
const phases=()=>{
  // Autonomous HCSN carrier shared by 8 gates.
  const h=1-.375*Math.exp(-2.35),l=.5+h,ea=.5/l,eb=(9+4*ea*h)/16,dt=.51;
  const a=Math.exp(-l*dt),b=Math.exp(-.75*dt),m=.1875*h*(b-a)/(l-.75);
  let ready=.5,bd=.5;
  return ()=>{
    bd=b*bd+m*ready+(1-b)*eb-m*ea;
    ready=a*ready+(1-a)*ea;
    return 6*(bd-.375);
  };
};
const gates=[];
for(const m of [-1,1])for(const t of [0,2])for(const s of [-1,1])
  gates.push({weights:[s*K,s*m*K,s*K,2*m*K,-(2+t)*K],channel:t/2,s});
const rows=[[[g,0],[-g,2*g]],[[-g,2*g],[g,0]]];
const dot=(x,y)=>x.reduce((s,t,i)=>s+t*y[i],0);
function resolve(features,role){
  return rows[role].map(r=>2*dot(r,features));
}
function step(u,k=1){
  const [a,b,m]=u;
  return (v,amp)=>{
    const h=[a,b,v,m,1],norm=Math.sqrt((7+v*v)/16+1e-6),o=[0,0];
    for(const w of gates)o[w.channel]+=w.s*amp/(1+Math.exp(-k*dot(h,w.weights)/norm));
    return o;
  };
}
function discrete(a,b,m,c){
  const s=a+m*b+c;
  return [Math.sign(s),Math.abs(s)===3?Math.sign(s):0];
}
const prefix=[];
for(const a of [-1,1])for(const b of [-1,1])for(const m of [-1,1])for(const c of [-1,1])
  prefix.push({key:[a,b,m,c],value:discrete(a,b,m,c)});
function lookup(u,c){
  return prefix[(u[0]>0)*8+(u[1]>0)*4+(u[2]>0)*2+(c>0)].value;
}
function attention(u,c){
  // One causal cross-attention head on a constant read-only prefix.
  const q=[...u,c].map(x=>K*x),a=prefix.map(kv=>dot(q,kv.key)),mx=Math.max(...a);
  const p=a.map(x=>Math.exp(x-mx)),z=p.reduce((s,x)=>s+x,0);
  const v=[0,0];
  for(let j=0;j<p.length;j++)for(let i=0;i<2;i++)v[i]+=p[j]*prefix[j].value[i]/z;
  // Two identity residual coordinates + affine/ReLU/clamping FFN.
  return v.map(x=>x-Math.max(0,x-.875)+Math.max(0,-x-.875));
}
function hard(u,v,role){
  const q=Math.round(Q*v);
  ok(Math.abs(q)>=Q*5/16&&Math.abs(q)<=Q);
  let z=[0,0];
  const x=[u[0]*Q,u[1]*Q,q,u[2]*Q,Q];
  for(const t of gates)if(dot(t.weights,x)>0)z[t.channel]+=t.s;
  return resolve(z,role).map(Math.sign);
}
function smoke(){
  let trials=0,min=1,max=0;
  for(const kv of prefix)for(const s of [5/16,1])for(const amp of [.75,1.65])for(const r of [0,1]){
    const u=kv.key.slice(0,3),v=s*kv.key[3],goal=hard(u,v,r);
    for(const X of [lookup(u,v),attention(u,v),step(u)(v,amp)]){
      const got=resolve(X,r);
      ok(got.every((z,i)=>z*goal[i]>=.25&&Math.abs(z)<=1));
      ok(Math.abs(got[0])>=5/16);
      if(X.length===2){min=Math.min(min,...got.map(Math.abs));max=Math.max(max,...got.map(Math.abs))}
      trials++;
    }
  }
  return {gates,rows,trials,min,max};
}

function episode(seed,n,id){
  let z=(parseInt(seed.slice(0,8),16)^n^Math.imul(id+1,0x9e3779b9))>>>0;
  if(!z)z=1;
  const bit=()=>{z^=z<<13;z^=z>>>17;z^=z<<5;return pm(z>>>31)};
  const inputs=[];
  for(let j=0;j<n;j++){
    let a=bit(),b=bit(),m=bit();
    if(id<2)m=id?-1:1;
    if(id===0&&j<Math.floor(n/2)){a=1;b=j?-1:1} // generate then propagate
    if(id===1&&j<Math.floor(n/2)){a=-1;b=j?-1:1} // borrow then propagate
    const r=Number(id===3||id===4&&j>=Math.floor(n/3)&&j<Math.floor(2*n/3));
    inputs.push([a,b,m,r]);
  }
  return {n,id,init:id===1?1:-1,inputs};
}
function oracle({init,inputs,n}){
  const expected=[];let q=Number(init>0);
  for(let i=0;i<n;){
    let j=i+1;const r=inputs[i][3];
    while(j<n&&inputs[j][3]===r)j++;
    const d=j-i,mask=(1n<<BigInt(d))-1n;
    const word=f=>BigInt('0b'+inputs.slice(i,j).reverse().map(x=>Number(f(x))).join(''));
    const a=word(x=>x[0]===1),b=word(x=>x[1]===x[2]);
    let high,low;
    if(!r){
      const v=a+b+BigInt(q);
      low=v&mask;high=((v^a^b)>>1n)&mask;
    }else{
      high=a^b;
      for(let s=1;s<d;s*=2)high=(high^(high<<BigInt(s)))&mask;
      if(q)high^=mask;
      const before=(high<<1n)|BigInt(q);
      low=((a&b)|(a&before)|(b&before))&mask;
    }
    const unpack=t=>t.toString(2).padStart(d,'0').split('').reverse().map(c=>pm(c==='1'));
    const h=unpack(high),l=unpack(low);
    for(let k=0;k<d;k++)expected.push([h[k],l[k]]);
    q=Number(h.at(-1)>0);i=j;
  }
  return expected;
}
function run(ep){
  const tick=phases();
  const names=['hcsn','table','attention','hard','noFeedback','weakGate','noSwitch'];
  const state=Object.fromEntries(names.map(k=>[k,{carry:ep.init,min:1,max:0,unsafe:0,wrong:0,first:0}]));
  const predicted={};for(const k of names)predicted[k]=[];
  for(const [a,b,m,r] of ep.inputs){
    const u=[a,b,m],amp=tick(),gate=step(u);
    for(const k of names){
      const group=state[k],c=k==='noFeedback'?ep.init:group.carry;
      const Y=k==='hard'?hard(u,c,r):resolve(
        k==='table'?lookup(u,c):k==='attention'?attention(u,c):
        k==='weakGate'?step(u,1/12)(c,amp):gate(c,amp),k==='noSwitch'?0:r);
      const low=Math.min(Math.abs(Y[0]),Math.abs(Y[1])),high=Math.max(Math.abs(Y[0]),Math.abs(Y[1]));
      group.min=Math.min(group.min,low);group.max=Math.max(group.max,high);
      if(low<.25||high>1||Math.abs(Y[0])<5/16)group.unsafe++;
      group.carry=Y[0];
      predicted[k].push(Y.map(Math.sign));
    }
  }
  const answer=oracle(ep);
  for(const k of names){
    const group=state[k];
    for(let j=0;j<ep.n;j++){
      const v=predicted[k][j];
      if(v[0]!==answer[j][0]||v[1]!==answer[j][1]){
        if(!group.wrong)group.first=j+1;
        group.wrong++;
      }
    }
    delete group.carry;
  }
  return {length:ep.n,mode:ep.id,state};
}
function report(seed){
  const development=seed==='--dev';
  ok(development||/^[a-f0-9]{40}$/.test(seed));
  const constants=smoke();
  const cases=(development?[7,15]:[257,4097,65537]).flatMap(n=>names.map((_,id)=>run(episode(development?'12345678':seed,n,id))));
  const stats={};
  for(const k of Object.keys(cases[0].state)){
    const values=cases.map(t=>t.state[k]);
    stats[k]={wrong:values.reduce((n,x)=>n+x.wrong,0),unsafe:values.reduce((n,x)=>n+x.unsafe,0),
      min:Math.min(...values.map(t=>t.min)),max:Math.max(...values.map(t=>t.max))};
  }
  const primaryOK=['hcsn','table','attention','hard'].every(k=>stats[k].wrong===0&&stats[k].unsafe===0);
  return {seed,development,constants,names,events:cases.reduce((s,t)=>s+t.length,0),primaryOK,stats,cases};
}
const result=report(process.argv[2]);
console.log(JSON.stringify(result,null,2));
if(!result.primaryOK)process.exitCode=1;
