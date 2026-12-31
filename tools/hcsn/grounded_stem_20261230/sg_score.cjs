'use strict';
const {check}=require('./sv_form.cjs');
const {norm}=require('./gsm_edit.cjs');
const {methods,clean}=require('./sg_model.cjs');
const {parse,strip,position,separate,seal}=require('./sg_strip.cjs');
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const valid=(t,n)=>t.every(k=>Number.isInteger(k)&&k>=0&&k<n);
function reference(t){
  const cmd=t?.target_commands;
  const actions=typeof cmd!=='string'?null:cmd.trim()?cmd.split(',').map(norm):[];
  return {goal:position(t?.situation?.target_object?.position),actions};
}
// Independent stepping. Coordinate updates follow a rotated unit vector.
function replay(obs,actions){
  const [sx,sy,h]=obs.at;
  if(!valid([sx,sy],obs.grid)||!valid([h],4)||!Array.isArray(actions))return null;
  let x=sx,y=sy,[a,b]=[[1,0],[0,1],[-1,0],[0,-1]][h];
  for(const action of actions){
    if(action==='walk'){x+=a;y+=b}
    else if(action==='turn left')[a,b]=[b,-a];
    else if(action==='turn right')[a,b]=[-b,a];
    else return null;
    if(!valid([x,y],obs.grid))return null;
  }
  return [x,y,a===1?0:a===-1?2:b===1?1:3];
}
function judge(obs,t,p){
  const known=valid(t.goal,obs.grid),state=replay(obs,p.actions);
  const accepts=['done','already'].includes(p.reason);
  const route=!!state&&same(state,p.end);
  const bind=known&&same(p.target,t.goal);
  const reached=known&&route&&same(state.slice(0,2),t.goal);
  const exact=Array.isArray(t.actions)&&same(p.actions,t.actions);
  return {bind,reached,exact,route,accepts,success:accepts&&bind&&reached&&exact,
    empty:p.actions.length===0,unsafe:['loop','limit','bounds','invalid'].includes(p.reason)};
}
function add(o,k){o[k]=(o[k]||0)+1}
function panel(rows){
  const n=rows.length,groups=new Map(),table={},reasons={},verbs={};
  let referenceZero=0,referenceInvalid=0,compound=0,size=0,colored=0;
  for(const {q,p,t} of rows){
    const key=clean(q.cmd);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push({q,p,t});
    const end=replay(q,t.actions);
    referenceZero+=t.actions?.length===0;
    referenceInvalid+=!end||!same(end.slice(0,2),t.goal);
    compound+=p.compound;size+=p.size;colored+=p.colored;
    add(verbs,p.verb);add(reasons,p.out[0].reason);
  }
  for(const [j,m] of methods.entries()){
    const r={success:0,bind:0,reached:0,exact:0,accepts:0,empty:0,badTrace:0,unsafe:0,
       steps:0,max:0,win:0,loss:0,all:0,changed:0};
    for(const group of groups.values()){
      let ok=true;
      for(const {q,p,t} of group){
        const a=p.out[j],f=p.out[0],y=judge(q,t,a),ref=judge(q,t,f);
        for(const k of ['success','bind','reached','exact','accepts','empty','unsafe'])r[k]+=y[k];
        r.badTrace+=!y.route;r.steps+=a.actions.length;r.max=Math.max(r.max,a.actions.length);
        r.win+=ref.success&&!y.success;r.loss+=!ref.success&&y.success;
        r.changed+=!same(a,f);ok&&=y.success;
      }
      r.all+=ok;
    }
    table[m]=r;
  }
  const a=table.transfer;
  const passed=n>0&&!table.direct.changed&&!a.unsafe&&!a.badTrace&&
    ['lex','noColor','idle'].every(m=>a.success>table[m].success)&&a.exact>table.vertical.exact;
  return {n,commands:groups.size,verbs,compound,size,colored,reasons,referenceZero,referenceInvalid,table,passed};
}
function run(raw,p,b,...hist){
  const {q,meta}=strip(raw),receipt=seal(q,meta,p,...hist);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  const {tags,held,extra}=separate(q,meta),items=JSON.parse(p).items;
  // First access to target actions and target object, only after the binding check.
  const rows=parse(raw).flatMap(([,a])=>a.map(reference)).map((t,i)=>({q:q[i],p:items[i],t}));
  const all=panel(rows),main=panel(held.map(i=>rows[i])),stress=panel(extra.map(i=>rows[i]));
  const splits=Object.fromEntries(meta.splits.map(([k])=>[k,panel(rows.filter((_,i)=>tags[i]===k))]));
  const clean=!receipt.previous.some(z=>z.exact||z.masked)&&!receipt.others.some(z=>z.overlap);
  return {receipt,all,main,stress,splits,clean,passed:clean&&main.passed};
}
module.exports={run,panel,reference,replay,judge};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
