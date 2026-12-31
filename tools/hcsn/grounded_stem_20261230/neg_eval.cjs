'use strict';
const {training,gate,codes,guards}=require('./neg_gate.cjs');
const {check,plan}=require('./sv_form.cjs');
const {strip}=require('./sv_strip.cjs');
const {digest}=require('./gsm_edit.cjs');
const seal=require('./sv_seal.json');
function tally(pred,truth){
  const output={};
  for(const [j,name] of codes.entries()){
    const z={correct:0,wrong:0,skip:0,win:0,loss:0,changed:0};
    for(const [i,line] of pred.entries()){
      const value=line[j],base=line[0],y=truth[i];
      z.correct+=value===y;z.skip+=value===null;z.wrong+=value!==null&&value!==y;
      z.win+=value===y&&base!==y;z.loss+=value!==y&&base===y;z.changed+=base!==value;
    }
    output[name]=z;
  }
  return output;
}
function diagnostics(data,target){
  const src=training(data),{q,meta}=strip(target);
  check(meta.sha256===seal.meta.sha256&&meta.input===seal.meta.input,'panel');
  const xs=q.map(a=>plan(...a));
  const sources=[[src],[src.slice(0,2560),src.slice(2560,5120),src.slice(5120)]];
  const runs=sources.map(s=>gate(s,xs));
  const truth=JSON.parse(target).map(r=>Number(r.Answer));
  return runs.map(({pred,report,hash})=>{
    const table=tally(pred,truth);
    check(table.base.correct===298&&table.stream.correct===270,'parent');
    for(const m of guards){
      check(table[m].changed===report.active[m],'exposure');
      check(digest(table['global_'+m])===digest(table[report.global[m]?'stream':'base']),'global');
    }
    return {report,hash,table};
  });
}
module.exports={diagnostics,tally};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(diagnostics(...process.argv.slice(2).map(p=>fs.readFileSync(p,'utf8'))))+'\n');
}
