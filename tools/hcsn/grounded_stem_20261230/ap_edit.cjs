'use strict';
const {init,observe,vote,read,exact,check,good}=require('./ap_form.cjs');
const {sha,pin,digest,H}=require('./gsm_edit.cjs');
const seal=require('./sv_seal.json');
const range=n=>Array.from({length:n},(_,j)=>j),copy=w=>w.map(r=>r.slice());
function loadSources(gsm,sv){
  check(sha(gsm)===pin&&sha(sv)===seal.meta.sha256,'feedback pin');
  const a=gsm.trimEnd().split('\n').map(l=>{
    const {question,answer}=JSON.parse(l);
    return [question,Number(answer.split('####').at(-1).replace(/,/g,''))];
  });
  const b=JSON.parse(sv).map(o=>[o.Body+' '+o.Question,Number(o.Answer)]);
  check(a.length===7473&&b.length===1000,'feedback count');
  return [a,b];
}
const index=x=>(x.row-4)*16+x.col;
function support(rows,protect=true){
  const counts=range(64).map(()=>range(16).map(()=>({w:0,l:0,m:0})));
  let parsed=0,base=0,reachable=0;
  for(const [s,y] of rows){
    check(Number.isSafeInteger(y),'old target');
    const x=observe(s,'full',protect);if(!x)continue;
    parsed++;
    const b=vote(x,init),v=exact(b,y);
    base+=v;reachable+=x.values.some(p=>exact(p,y));
    const a=counts[index(x)];
    for(const [j,z] of a.entries()){
      const t=read(x,j),ok=exact(t,y);
      z.m+=t!==b;z.w+=ok&&!v;z.l+=!ok&&v;
    }
  }
  return {counts,n:rows.length,parsed,base,reachable};
}
function estimate(sources,protect=true){
  const [A,B]=sources.map(s=>support(s,protect));
  const joint=copy(init),target=copy(init),left=copy(init),right=copy(init),changes=[];
  for(let i=0;i<64;i++){
    const r=4+(i>>4),s=i%16,k0=init[r][s];
    const scores=range(16).map(k=>{
      const a=A.counts[i][k],b=B.counts[i][k];
      const x=a.w-a.l,y=b.w-b.l;
      const criterion=Math.min((x-2)*B.n,(y-2)*A.n);
      return {k,x,y,joint:x+y,criterion};
    });
    function pick(key){
      const ranks=scores.slice().sort((a,b)=>b[key]-a[key]||Number(b.k===k0)-Number(a.k===k0)
        ||H(a.k,k0)-H(b.k,k0)||a.k-b.k);
      return ranks[0][key]>0?ranks[0].k:k0;
    }
    joint[r][s]=pick('joint');left[r][s]=pick('x');right[r][s]=pick('y');
    const k=pick('criterion');target[r][s]=k;
    if(k!==k0)changes.push({row:r,col:s,from:k0,to:k,gain:[scores[k].x,scores[k].y]});
  }
  const models={init,left,right,joint,target};
  const stats=[A,B].map(({counts,n,parsed,base,reachable})=>{
    const summary={};
    for(const [m,w] of Object.entries(models)){
      let changed=0,win=0,loss=0;
      for(const [i,z] of counts.entries()){
        const {w:a,l:b,m:c}=z[w[4+(i>>4)][i%16]];
        win+=a;loss+=b;changed+=c;
      }
      summary[m]={correct:base+win-loss,win,loss,changed};
    }
    return {n,parsed,reachable,summary};
  });
  const result={sources:[pin,seal.meta.sha256],models,changes,stats};
  check(digest(replay(result,true))===digest(init),'rollback');return result;
}
function replay(result,back=false){
  const {models,changes}=result;
  check(Object.values(models).every(good)&&digest(models.init)===digest(init),'weights');
  const w=copy(init),seen=new Set();
  for(const {row:r,col:s,from:i,to:k,gain:g} of changes){
    const z=r*16+s;
    check(!seen.has(z)&&r>=4&&r<8&&s>=0&&s<16&&w[r][s]===i&&i!==k&&
      g.length===2&&g.every(n=>Number.isInteger(n)&&n>=3),'write');
    seen.add(z);w[r][s]=k;
  }
  check(digest(w)===digest(models.target),'readback');
  if(back)for(const {row:r,col:s,from:i,to:k} of changes.slice().reverse()){
    check(w[r][s]===k,'stale');w[r][s]=i;
  }
  return w;
}
module.exports={loadSources,support,estimate,replay};
if(require.main===module){
  const fs=require('node:fs');
  const sources=loadSources(...process.argv.slice(2,4).map(f=>fs.readFileSync(f,'utf8')));
  process.stdout.write(JSON.stringify(estimate(sources,process.argv[4]!=='raw'))+'\n');
}
