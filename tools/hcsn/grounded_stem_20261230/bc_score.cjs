'use strict';
const {check}=require('./sv_form.cjs');
const {number}=require('./bc_parse.cjs');
const {methods}=require('./bc_model.cjs');
const {strip,seal,parse,mask,names}=require('./bc_strip.cjs');
function label(v,d){
  const z=String(v).trim();
  if(!d){
    const n=number(z.toLowerCase());
    check(n!==null&&!/^(a|an)$/i.test(z),'count target');return String(n);
  }
  const m=z.toUpperCase().match(/^(?:\(([A-Z])\)|([A-Z]))$/);
  check(!!m,'option target');return '('+(m[1]||m[2])+')';
}
function score(q,items,y,d){
  const table={},groups=new Map(),uses=[0,0,0];
  const expected=d?'scene':'count';
  let parsed=0,matched=0;
  for(const [i,t] of items.entries()){
    parsed+=t.kind!==null;matched+=t.kind===expected;
    for(const e of t.trace)uses[e[0]]++;
    const key=mask(q[i]);if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(i);
  }
  for(const [j,m] of methods.entries()){
    const z={correct:0,wrong:0,skip:0,change:0,win:0,loss:0,allGroups:0,multiAll:0};
    for(const g of groups.values()){
      let ok=true;
      for(const i of g){
        const v=items[i].out[j],a=items[i].out[1],good=v===y[i],target=a===y[i];
        z.correct+=good;z.skip+=v===null;z.wrong+=!good&&v!==null;
        z.change+=v!==a;z.win+=target&&!good;z.loss+=good&&!target;ok&&=good;
      }
      z.allGroups+=ok;z.multiAll+=ok&&g.length>1;
    }
    table[m]=z;
  }
  for(const v of Object.values(table))check(v.win-v.loss===table.typed.correct-v.correct,'paired');
  check(!table.direct.change,'direct');
  const refs=['naive',d?'noOrder':'noClass'];
  const passed=refs.every(m=>table.typed.correct>table[m].correct&&table.typed.wrong<=table[m].wrong);
  return {source:names[d],n:y.length,parsed,matched,uses,groups:groups.size,
    multi:[...groups.values()].filter(g=>g.length>1).length,refs,passed,table};
}
function run(a,b,p,c,...history){
  const {q,meta}=strip(a,b),receipt=seal(q,meta,p,...history);
  check(JSON.stringify(receipt)+'\n'===c,'unsealed');
  const t=JSON.parse(p).items;
  // First target field access, only after the complete commitment check.
  const panels=[a,b].map((raw,d)=>{
    const lo=250*d,hi=lo+250;
    return score(q.slice(lo,hi),t.slice(lo,hi),parse(raw).map(z=>label(z.target,d)),d);
  });
  const clean=[...receipt.previous.flat(),receipt.cross].every(x=>!x.exact&&!x.masked);
  return {receipt,panels,clean,passed:clean&&panels.every(x=>x.passed)};
}
module.exports={run,score,label};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
