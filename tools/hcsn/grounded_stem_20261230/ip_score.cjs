'use strict';
const {check}=require('./sv_form.cjs');
const {acquire,seal}=require('./ip_stage.cjs');
const {domain,replay}=require('./ip_verify.cjs');
const {methods,plan}=require('./ip_model.cjs');
const {origins}=require('./ip_sources.json');
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function disturbance(t,d,source){
  const turn=Math.floor(source.actions.length/2),prefix=source.actions.slice(0,turn);
  const start=replay(t,d,{actions:prefix,status:'partial'},true);
  if(start.invalid)return {offered:false};
  const current={...t,init:start.snapshot},candidates=[];
  const args=r=>current.init.filter(x=>x[0]===r).map(t=>t.slice(1));
  if(d.name==='blocks'){
    for(const [x] of args('holding'))candidates.push(['put-down',x]);
    for(const [x] of args('clear')){
      candidates.push(['pick-up',x]);
      for(const [a,b] of args('on'))if(x===a)candidates.push(['unstack',x,b]);
    }
  }else for(const [r] of args('at-robby')){
    for(const [o,g] of args('carry'))candidates.push(['drop',o,r,g]);
    for(const [o,a] of args('at'))if(r===a)for(const [g] of args('free'))candidates.push(['pick',o,r,g]);
    for(const [z] of args('room'))if(z!==r)candidates.push(['move',r,z]);
  }
  for(const action of candidates){
    if(same(action,source.actions[turn]))continue;
    const next=replay(current,d,{actions:[action],status:'partial'},true);
    if(next.invalid||next.zero)continue;
    const changed={...t,init:next.snapshot};
    const stale=replay(changed,d,{actions:source.actions.slice(turn),status:'done'});
    const updated=replay(changed,d,plan(changed));
    return {offered:true,old:stale.success,new:updated.success,verb:action[0],steps:updated.steps};
  }
  return {offered:false};
}
function capacity(t){
  if(t.domain!=='gripper-strips')return null;
  const rows=r=>t.init.filter(x=>x[0]===r);
  const balls=rows('ball').map(a=>a[1]),start=rows('at-robby')[0]?.[1];
  const n=balls.length,k=rows('gripper').length,goal=t.goal[0]?.[2];
  if(!n||k!==2||!goal||goal===start||t.goal.length!==n||rows('free').length!==k)return null;
  if(!balls.every(o=>rows('at').some(a=>a[1]===o&&a[2]===start)&&t.goal.some(a=>a[0]==='at'&&a[1]===o&&a[2]===goal)))return null;
  return 2*n+2*Math.ceil(n/k)-1;
}
function score(tasks,items,d){
  const table={},uses=[0,0,0,0,0,0],hist={},records=[],recovery={offered:0,old:0,new:0,verbs:{}};
  const eligible=tasks.map(capacity);
  let optimal=0;
  for(const [i,t] of tasks.entries()){
    const p=items[i][0];
    p.calls.forEach((n,j)=>uses[j]+=n);
    const z=replay(t,d,p),patch=disturbance(t,d,p);
    for(const k of Object.keys(z.tokens))hist[k]=(hist[k]||0)+z.tokens[k];
    if(patch.offered){
      recovery.offered++;recovery.old+=patch.old;recovery.new+=patch.new;
      recovery.verbs[patch.verb]=(recovery.verbs[patch.verb]||0)+1;
    }
    optimal+=z.success&&z.steps===eligible[i];
    records.push({index:i,objects:t.objects.length,status:p.status,success:z.success,steps:z.steps,
      invalid:z.invalid,lower:eligible[i],patch});
  }
  for(const [j,m] of methods.entries()){
    const g={solved:0,steps:0,solvedSteps:0,invalid:0,initial:0,empty:0,repeated:0,zero:0,diff:0,status:{}};
    for(const [i,t] of tasks.entries()){
      const p=items[i][j],r=replay(t,d,p);
      g.solved+=r.success;g.steps+=r.steps;g.solvedSteps+=r.success?r.steps:0;
      g.invalid+=!!r.invalid;g.initial+=r.before;g.empty+=!p.actions.length;
      g.repeated+=r.repeated;g.zero+=r.zero;g.diff+=!same(p.actions,items[i][0].actions);
      g.status[p.status]=(g.status[p.status]||0)+1;
    }
    table[m]=g;
  }
  const a=table.transfer,b=table.simple,n=tasks.length;
  const used=Object.keys(hist),effective=used.every(k=>table['disable_'+k].solved<n);
  const passed=n>0&&a.solved===n&&b.solved===n&&a.steps<b.steps&&!a.invalid&&!a.repeated&&
         !a.zero&&!table.direct.diff&&table.idle.solved<n&&table.noOrder.solved<n&&effective;
  return {n,table,uses,hist,records,eligible:eligible.filter(n=>n!==null).length,optimal,recovery,effective,passed};
}
function run(root,p,b){
  const {q,domains,meta}=acquire(root),receipt=seal(q,meta,p);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  const items=JSON.parse(p).items,results={};
  let offset=0;
  for(const {name,problems} of origins){
    const end=offset+problems.length;
    results[name]=score(q.slice(offset,end),items.slice(offset,end),domain(domains[name]));
    offset=end;
  }
  const used=new Set(Object.values(results).flatMap(r=>Object.keys(r.hist)));
  const passed=used.size===7&&Object.values(results).every(x=>x.passed);
  return {receipt,results,passed};
}
module.exports={run,score,disturbance,capacity};
if(require.main===module){
  const fs=require('node:fs');
  const [root,p,b]=process.argv.slice(2);
  process.stdout.write(JSON.stringify(run(root,fs.readFileSync(p,'utf8'),fs.readFileSync(b,'utf8')))+'\n');
}
