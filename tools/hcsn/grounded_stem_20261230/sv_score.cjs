'use strict';
const {strip,seal}=require('./sv_strip.cjs');
const {methods}=require('./sv_predict.cjs');
const {plan,read,check}=require('./sv_form.cjs');
const index=m=>methods.indexOf(m);
function score(q,truth,items){
  check(truth.length===q.length&&items.length===q.length&&truth.every(Number.isFinite),'count or label');
  const groups=new Map(),cells=new Map(),pred=items.map(i=>i.out);
  const res={},compare={},byArity={};
  let reachable=0,integral=0,valid=0;
  for(let i=0;i<q.length;i++){
    const [b,t]=q[i],p=plan(b,t),y=truth[i];
    if(!groups.has(b))groups.set(b,[]);
    groups.get(b).push(i);
    integral+=Number.isInteger(y)&&y>=0&&y<=2147483647;
    const n=p?p.ops.length:0;
    const h=byArity[n]??={n:0,base:0,stream:0,reachable:0};
    h.n++;h.base+=pred[i][index('base')]===y;h.stream+=pred[i][index('stream')]===y;
    if(!p)continue;
    valid++;
    const addr=16*p.row+p.col;
    if(!cells.has(addr))cells.set(addr,Array(16).fill(0));
    const row=cells.get(addr);
    for(let k=0;k<16;k++)row[k]+=read(p,k)===y;
    reachable+=p.values.includes(y);h.reachable+=p.values.includes(y);
  }
  const table=[...cells.values()].reduce((s,row)=>s+Math.max(...row),0);
  let bodyUpper=0,multi=0,mixed=0,multiN=0,mixedN=0;
  for(const g of groups.values()){
    const counts=new Map();
    for(const i of g){
      const y=truth[i];counts.set(y,(counts.get(y)||0)+1);
      check(pred[i][index('body')]===pred[g[0]][index('body')],'body invariance');
    }
    bodyUpper+=Math.max(...counts.values());
    if(g.length>1){multi++;multiN+=g.length}
    if(counts.size>1){mixed++;mixedN+=g.length}
  }
  const v=index('stream');
  for(const [j,name] of methods.entries()){
    let correct=0,skip=0,all=0,multiAll=0,mixedAll=0,mixedCorrect=0;
    let changed=0,win=0,loss=0,improved=0,worse=0;
    for(const g of groups.values()){
      let delta=0,k=0;
      for(const i of g){
        const a=pred[i][j],z=pred[i][v],ok=a===truth[i],hit=z===truth[i];
        correct+=ok;k+=ok;skip+=a===null;
        changed+=a!==z;win+=hit&&!ok;loss+=ok&&!hit;delta+=hit-ok;
      }
      improved+=delta>0;worse+=delta<0;
      all+=k===g.length;
      multiAll+=g.length>1&&k===g.length;
      if(new Set(g.map(i=>truth[i])).size>1){mixedAll+=k===g.length;mixedCorrect+=k}
    }
    res[name]={correct,wrong:q.length-correct-skip,skip,all,multiAll,mixedAll,mixedCorrect};
    compare[name]={changed,win,loss,improved,worse};
  }
  for(const name of methods){
    const {correct,wrong}=res[name],c=compare[name];
    check(c.win-c.loss===res.stream.correct-correct,'pairs');
    c.wins=res.stream.correct>correct&&res.stream.wrong<=wrong;
  }
  check(!compare.direct.changed&&res.body.correct<=bodyUpper&&res.body.mixedAll===0,'bounds');
  check(table<=reachable&&['base','stream','strict','joint'].every(m=>res[m].correct<=table),'capacity');
  return {rows:q.length,integral,valid,addresses:cells.size,table,reachable,byArity,
    bodies:{total:groups.size,multi,multiN,mixed,mixedN,bodyUpper},res,compare};
}
function run(train,raw,p,commitment){
  const {q,meta}=strip(raw),receipt=seal(train,q,meta,p);
  check(JSON.stringify(receipt)+'\n'===commitment,'unsealed');
  // First label access. Never return row-level values.
  const truth=JSON.parse(raw).map(({Answer:a})=>{
    check(typeof a==='number'||(typeof a==='string'&&/^[-+]?\d+(?:\.\d+)?$/.test(a.trim())),'schema');
    return Number(a);
  });
  const stats=score(q,truth,JSON.parse(p).items);
  const primary=['base','fixed','body'];
  const passed=receipt.exact===0&&primary.every(m=>stats.compare[m].wins);
  return {receipt,primary,passed,...stats};
}
module.exports={run,score};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(read)))+'\n');
}
