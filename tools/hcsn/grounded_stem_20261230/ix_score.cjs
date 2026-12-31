'use strict';
const {sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {domain,replay}=require('./ip_verify.cjs');
const {methods}=require('./ix_model.cjs');
const {exact}=require('./ip_bounds.cjs');
const {capacity}=require('./ip_score.cjs');
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function summarize(tasks,items,d){
  const table=Object.fromEntries(methods.map(k=>[k,{solved:0,steps:0,illegal:0,repeat:0,empty:0,zero:0,changed:0,
    shorter:0,longer:0,optimal:0,failed:0,status:{}}]));
  const records=[];
  let lower=0,certified=0,initial=0,ordinary=0;
  for(const [i,t] of tasks.entries()){
    const cert=t.objects.length<=18?exact(t):null;
    if(cert)check(replay(t,d,cert.plan).success&&cert.plan.actions.length===cert.lower,'certificate');
    const bound=cert?.lower??capacity(t);
    if(Number.isInteger(bound)){lower+=bound;certified++}
    const plans=items[i],base=replay(t,d,plans[0]),codes=[];
    initial+=base.before;
    ordinary+=same(plans[methods.indexOf('ordinary')],plans[methods.indexOf('edited')]);
    for(const [j,k] of methods.entries()){
      const a=plans[j],v=replay(t,d,a),g=table[k];
      g.solved+=v.success;g.failed+=!v.success;g.steps+=v.success?v.steps:0;
      g.illegal+=!!v.invalid;g.repeat+=v.repeated;g.zero+=v.zero;g.empty+=!a.actions.length;
      g.changed+=!same(a.actions,plans[0].actions);
      g.shorter+=v.success&&base.success&&v.steps<base.steps;
      g.longer+=v.success&&base.success&&v.steps>base.steps;
      g.optimal+=v.success&&bound===v.steps;
      g.status[a.status]=(g.status[a.status]||0)+1;
      if(Number.isInteger(bound))check(!v.success||v.steps>=bound,'bound');
      codes.push(v.success?v.steps:-1);
    }
    records.push({i,n:t.objects.length,bound,codes});
  }
  const n=tasks.length,kept=ordinary===n&&['project','weight','rollback'].every(k=>table[k].changed===0&&
      table[k].solved===table.frozen.solved&&same(table[k].status,table.frozen.status));
  const a=table.edited,b=table.frozen;
  const passed=n>0&&a.solved===n&&b.solved===n&&a.steps<b.steps&&!a.illegal&&!a.repeat&&!a.zero&&kept;
  return {n,certified,lower,initial,ordinary,kept,passed,methods,table,records};
}
module.exports={summarize};
function score(root,previous,p,b){
  const {acquire,seal}=require('./ix_stage.cjs');
  const {q,groups,meta,raw}=acquire(root,previous),receipt=seal(q,meta,p);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  const d=domain(raw);check(d.name==='blocksworld-4ops','domain');
  const items=JSON.parse(p).items,src={...d,name:'blocks'},results={};
  let records;
  for(const [name,ids] of Object.entries(groups)){
    if(!ids.length&&name!=='independent')continue;
    const z=summarize(ids.map(i=>q[i]),ids.map(i=>items[i]),src);
    if(name==='all')records=z.records.map(x=>[x.n,x.bound,...x.codes]);
    delete z.records;
    results[name]=z;
  }
  const a=results.independent;
  const passed=a.n>=50&&a.passed&&a.table.edited.optimal>a.table.frozen.optimal;
  return {receipt,groups,results,passed,records};
}
module.exports.score=score;
if(require.main===module){
  const fs=require('node:fs'),[root,previous,p,b]=process.argv.slice(2);
  process.stdout.write(JSON.stringify(score(root,previous,fs.readFileSync(p,'utf8'),fs.readFileSync(b,'utf8')))+'\n');
}
