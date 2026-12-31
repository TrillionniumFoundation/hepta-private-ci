'use strict';
// Exact leave-one-out influence for the already frozen two-source rule.
const {loadSources,estimate}=require('./ap_edit.cjs');
const {init,observe,read,vote,exact,check}=require('./ap_form.cjs');
const fit=require('./ap_fit.json');
const {digest,H}=require('./gsm_edit.cjs');
const range=n=>Array.from({length:n},(_,i)=>i);
const entries=['target','joint'];
const row=i=>4+(i>>4),col=i=>i%16;
const at=(w,i)=>w[row(i)][col(i)];
function gather(examples){
  const sums=range(64).map(()=>Array(16).fill(0));
  const rows=examples.map(([q,y])=>{
    const x=observe(q);
    if(!x)return null;
    const i=16*(x.row-4)+x.col,b=Number(exact(vote(x,init),y));
    const diff=range(16).map(k=>Number(exact(read(x,k),y))-b);
    for(const k of range(16))sums[i][k]+=diff[k];
    return {i,diff};
  });
  return {sums,rows};
}
function pick(a,b,n,m,i,method){
  const initial=at(init,i);
  let current=initial,best=0;
  for(let k=0;k<16;k++){
    const score=method==='target'?Math.min((a[k]-2)*m,(b[k]-2)*n):a[k]+b[k];
    if(score>best||(score===best&&score>0&&H(k,initial)<H(current,initial))){
      best=score;current=k;
    }
  }
  return current;
}
function main(g,s){
  const data=loadSources(g,s);
  const [a,b]=data.map(gather);
  const N=a.rows.length,M=b.rows.length,report={},examples=[];
  for(const name of entries){
    const w=fit.models[name],stats=[];
    for(const i of range(64))check(pick(a.sums[i],b.sums[i],N,M,i,name)===at(w,i),'fit');
    for(const d of [0,1]){
      const n=N-Number(d===0),m=M-Number(d===1);
      const base=range(64).map(i=>pick(a.sums[i],b.sums[i],n,m,i,name));
      const scaled=range(64).filter(i=>base[i]!==at(w,i));
      const touched=new Set(),distinct=new Map(),bins={};
      let active=0,maxChanges=0,control=-1,offsite=0;
      for(const [ix,z] of (d===0?a:b).rows.entries()){
        const edits=new Map(scaled.map(i=>[i,base[i]]));
        if(z){
          const {i,diff}=z;
          const x=a.sums[i],y=b.sums[i];
          const t=(d===0?x:y).map((v,k)=>v-diff[k]);
          const k=pick(d===0?t:x,d===1?t:y,n,m,i,name);
          if(k===at(w,i))edits.delete(i);
          else edits.set(i,k);
        }
        bins[edits.size]=(bins[edits.size]||0)+1;
        if(!edits.size){if(control<0)control=ix;continue}
        for(const i of edits.keys()){touched.add(i);offsite+=i!==z?.i}
        const delta=[...edits].sort((u,v)=>u[0]-v[0]);
        const key=JSON.stringify(delta);
        if(!distinct.has(key)){
          const copy=w.map(r=>r.slice());
          const patch=delta.map(([i,k])=>{
            copy[row(i)][col(i)]=k;return [row(i),col(i),at(w,i),k];
          });
          const item={name,d,ix,patch,after:digest(copy),count:0};
          examples.push(item);distinct.set(key,item);
        }
        distinct.get(key).count++;active++;maxChanges=Math.max(maxChanges,edits.size);
      }
      // Full independent recomputation for each distinct result, including the no-change case.
      const verify=(index,expected)=>{
        const split=data.map((u,k)=>d===k?u.filter((_,i)=>i!==index):u);
        const got=estimate(split).models[name];
        check(digest(got)===expected,'full refit');
      };
      for(const e of distinct.values())verify(e.ix,e.after);
      if(control>=0)verify(control,digest(w));
      stats.push({n:data[d].length,bins,active,distinct:distinct.size,touched:touched.size,
        maxChanges,offsite,scaleOnly:scaled.length,fullRefits:distinct.size+Number(control>=0)});
    }
    report[name]=stats;
  }
  // Keep only weight-level deltas, never examples, row identifiers, features or labels.
  const edits=examples.map(({name,d,patch,after,count})=>({name,d,patch,after,count}));
  return {source:fit.sources,report,edits};
}
module.exports={main};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
