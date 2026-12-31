'use strict';
const {init,plan,vote,read,good,check,split}=require('./sv_form.cjs');
const {sha,digest,pin,norm,H}=require('./gsm_edit.cjs');
const clone=W=>W.map(r=>r.slice());
const range=n=>Array.from({length:n},(_,i)=>i);
function tally(){
  return range(4).map(()=>range(16).map(()=>({n:0,hits:Array(16).fill(0),unique:Array(16).fill(0)})));
}
function gain(cell,i,k){return cell.hits[k]-cell.hits[i]}
function winner(c,i,k0){
  const K=range(16);K.sort((a,b)=>c.hits[b]-c.hits[a]||Number(b===i)-Number(a===i)
    ||c.unique[b]-c.unique[a]||Number(b===k0)-Number(a===k0)||a-b);
  return K[0];
}
function put(c,x,y){
  c.n++;
  let unique=-1;
  for(let j=0;j<16;j++){
    c.hits[j]+=Number(read(x,j)===y);
    if(x.values[j]===y)unique=unique===-1?j:-2;
  }
  if(unique>=0)c.unique[unique]++;
}
function simulate(rows,min){
  const stream=clone(init),joint=clone(init),tot=tally(),prior=tally();
  const batches=[],changes=[],seen=new Set(),cost={plans:0,events:0,blind:0,covered:0,unique:0};
  for(let lo=0,b=0;lo<rows.length;lo+=512,b++){
    const current=tally(),hi=Math.min(rows.length,lo+512);
    let n=0,hit=0,fixed=0,reachable=0,patterns=0,modified=0;
    for(const r of rows.slice(lo,hi)){
      const key=norm(r.question);
      check(!seen.has(key),'repeated training question');seen.add(key);
      const x=plan(...split(r.question));
      const votes=[vote(x,stream),vote(x,init)];
      // Reveal training feedback only after both predictions.
      const ans=r.answer.match(/####\s*(-?\d[\d,]*)\s*$/);
      check(!!ans,'training answer');
      const y=Number(ans[1].replace(/,/g,''));
      check(Number.isSafeInteger(y),'training value');
      if(!x)continue;
      const {row:r0,col:s}=x,t=r0-4;
      patterns++;n+=votes[0]!==null;hit+=votes[0]===y;fixed+=votes[1]===y;
      reachable+=x.values.includes(y);
      cost.plans+=16;cost.events+=x.events.length;
      cost.unique+=x.values.filter(v=>v===y).length===1;
      for(const target of [current[t][s],tot[t][s]])put(target,x,y);
    }
    let bits=0;
    for(let r=4;r<8;r++)for(let s=0;s<16;s++){
      const t=r-4,c=tot[t][s],p=prior[t][s],u=current[t][s],i=stream[r][s];
      const k=winner(c,i,init[r][s]),all=gain(c,i,k),prev=gain(p,i,k),now=gain(u,i,k);
      if(b>0&&k!==i&&all>=min&&prev>=0&&now>=0&&prev+now>0&&c.unique[k]>=min){
        changes.push({batch:b,row:r,col:s,from:i,to:k,all,prev,now,witnesses:c.unique[k]});
        stream[r][s]=k;bits+=H(i,k);modified++;
      }
      prior[t][s]=u;
    }
    cost.blind+=patterns;cost.covered+=n;
    batches.push({lo,hi,patterns,n,hit,fixed,reachable,modified,bits,post:digest(stream)});
  }
  for(let r=4;r<8;r++)for(let s=0;s<16;s++){
    const i=init[r][s];joint[r][s]=winner(tot[r-4][s],i,i);
  }
  const out={source:pin,min,init,stream,joint,changes,batches,cost};
  check(digest(replay(out,true))===digest(init),'rollback');return out;
}
function replay(fit,undo=false){
  const min=fit.min,w=clone(init);
  check([2,4,8,16].includes(min),'threshold');
  check(good(w)&&digest(w)===digest(fit.init),'parent');
  for(const [t,b] of fit.batches.entries()){
    const edits=fit.changes.filter(e=>e.batch===t);
    for(const {row:r,col:s,from:i,to:k,now,prev,all,witnesses} of edits){
      check(t>0&&r>=4&&r<8&&s>=0&&s<16&&i===w[r][s]&&k!==i&&all>=min&&witnesses>=min
            &&prev>=0&&now>=0&&prev+now>0,'gate');
      w[r][s]=k;
    }
    check(good(w)&&edits.length===b.modified&&digest(w)===b.post,'batch');
  }
  check(digest(w)===digest(fit.stream),'child');
  check(fit.changes.length===fit.batches.reduce((t,b)=>t+b.modified,0),'orphan edit');
  if(undo)for(const {row:r,col:s,from:i,to:k} of [...fit.changes].reverse()){
    check(w[r][s]===k,'stale');w[r][s]=i;
  }
  return w;
}
function train(raw){
  check(sha(raw)===pin,'wrong training source');
  const rows=raw.trimEnd().split('\n').map(JSON.parse);
  check(rows.length===7473,'training size');
  const fits=[2,4,8,16].map(m=>simulate(rows,m));
  const hit=fit=>fit.batches.reduce((s,b)=>s+b.hit,0);
  const grid=fits.map(f=>[f.min,hit(f),f.changes.length]);
  const strict=fits[2].stream;
  fits.sort((a,b)=>hit(b)-hit(a)||b.min-a.min);
  return {...fits[0],strict,grid};
}
module.exports={train,replay};
if(require.main===module){
  const fs=require('node:fs');process.stdout.write(JSON.stringify(train(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
