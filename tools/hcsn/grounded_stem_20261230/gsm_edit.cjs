'use strict';
const {init,info,apply,read,refpick,good,check}=require('./gsm_front.cjs');
const {createHash}=require('node:crypto');
const sha=s=>createHash('sha256').update(s).digest('hex');
const digest=v=>sha(JSON.stringify(v));
const pin='17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465';
const clone=W=>W.map(r=>r.slice());
const range=n=>Array.from({length:n},(_,i)=>i);
function tally(){
  return range(4).map(()=>range(16).map(()=>({n:0,hits:Array(16).fill(0),unique:Array(16).fill(0)})));
}
const H=(a,b)=>Array.from({length:4},(_,i)=>((a^b)>>i)&1).reduce((a,b)=>a+b,0);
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
    c.hits[j]+=Number(apply(x,j)===y);
    if(x.values[j]===y)unique=unique===-1?j:-2;
  }
  if(unique>=0)c.unique[unique]++;
}
function train(raw){
  check(sha(raw)===pin,'wrong training source');
  const rows=raw.trimEnd().split('\n').map(JSON.parse);
  check(rows.length===7473,'training size');
  const stream=clone(init),joint=clone(init),pool=clone(init),tot=tally(),prior=tally(),pooled=tally();
  const batches=[],changes=[],seen=new Set(),cost={plans:0,events:0,blind:0,covered:0,unique:0};
  for(let lo=0,b=0;lo<rows.length;lo+=512,b++){
    const current=tally(),hi=Math.min(rows.length,lo+512);
    let n=0,hit=0,fixed=0,simple=0,reachable=0,patterns=0,modified=0;
    for(const r of rows.slice(lo,hi)){
      const key=norm(r.question);
      check(!seen.has(key),'repeated training question');seen.add(key);
      const x=info(r.question);
      const votes=[read(x,stream),read(x,init),apply(x,refpick(x))];
      // Reveal training feedback only after all three predictions.
      const ans=r.answer.match(/####\s*(-?\d[\d,]*)\s*$/);
      check(!!ans,'training answer');
      const y=Number(ans[1].replace(/,/g,''));
      check(Number.isSafeInteger(y),'training value');
      if(!x)continue;
      const {row:r0,col:s}=x,t=r0-4;
      patterns++;n+=votes[0]!==null;hit+=votes[0]===y;fixed+=votes[1]===y;simple+=votes[2]===y;
      reachable+=x.values.includes(y);
      cost.plans+=16;cost.events+=x.events.length;
      cost.unique+=x.values.filter(v=>v===y).length===1;
      for(const target of [current[t][s],tot[t][s],pooled[t][0]])put(target,x,y);
    }
    let bits=0;
    for(let r=4;r<8;r++)for(let s=0;s<16;s++){
      const t=r-4,c=tot[t][s],p=prior[t][s],u=current[t][s],i=stream[r][s];
      const k=winner(c,i,init[r][s]),all=gain(c,i,k),prev=gain(p,i,k),now=gain(u,i,k);
      if(b>0&&k!==i&&all>=2&&prev>=0&&now>=0&&prev+now>0&&c.unique[k]>=2){
        changes.push({batch:b,row:r,col:s,from:i,to:k,all,prev,now,witnesses:c.unique[k]});
        stream[r][s]=k;bits+=H(i,k);modified++;
      }
      prior[t][s]=u;
    }
    cost.blind+=patterns;cost.covered+=n;
    batches.push({lo,hi,patterns,n,hit,fixed,simple,reachable,modified,bits,post:digest(stream)});
  }
  for(let r=4;r<8;r++)for(let s=0;s<16;s++){
    const i=init[r][s];joint[r][s]=winner(tot[r-4][s],i,i);
    pool[r][s]=winner(pooled[r-4][0],0,0);
  }
  const out={source:pin,init,stream,joint,pool,changes,batches,cost};
  check(digest(replay(out,true))===digest(init),'rollback');return out;
}
function replay(fit,undo=false){
  const w=clone(init);
  check(good(w)&&digest(w)===digest(fit.init),'parent');
  for(const [t,b] of fit.batches.entries()){
    const edits=fit.changes.filter(e=>e.batch===t);
    for(const {row:r,col:s,from:i,to:k,now,prev,all,witnesses} of edits){
      check(t>0&&r>=4&&r<8&&s>=0&&s<16&&i===w[r][s]&&k!==i&&all>=2&&witnesses>=2
            &&prev>=0&&now>=0&&prev+now>0,'gate');
      w[r][s]=k;
    }
    check(good(w)&&edits.length===b.modified&&digest(w)===b.post,'batch');
  }
  check(digest(w)===digest(fit.stream),'child');
  if(undo)for(const {row:r,col:s,from:i,to:k} of [...fit.changes].reverse()){
    check(w[r][s]===k,'stale');w[r][s]=i;
  }
  return w;
}
function norm(s){return s.normalize('NFKC').toLowerCase().replace(/\s+/gu,' ').trim()}
module.exports={sha,digest,pin,norm,train,replay,H};
if(require.main===module){
  const fs=require('node:fs');process.stdout.write(JSON.stringify(train(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
