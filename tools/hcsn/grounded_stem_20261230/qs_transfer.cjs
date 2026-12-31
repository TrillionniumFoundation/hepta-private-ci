'use strict';
// Coverage on previously opened natural-language panels.
const {proof,validate}=require('./qs_parse.cjs');
const {focus}=require('./qg_focus.cjs');
const {loadSources}=require('./ap_edit.cjs');
const {strip,lines}=require('./ap_strip.cjs');
const {hit,label}=require('./ap_score.cjs');
const {exact,check}=require('./ap_form.cjs');
const seal=require('./ap_seal.json');
const {families}=require('./qs_membership.json');
const clue=new RegExp('\\b('+Object.values(families).flat().join('|')+')\\b','i');
function run(g,s,p){
  const sources=loadSources(g,s),{q,meta}=strip(p),y=lines(p).map(label);
  check(meta.sha256===seal.meta.sha256,'panel');
  sources.push(q.map((t,i)=>[t,y[i]]));
  return sources.map((rows,i)=>{
    const out={n:rows.length,cue:0,priorAccepted:0,priorCorrect:0,matched:0,unique:0,correct:0};
    const test=i===2?hit:exact;
    for(const [text,y] of rows){
      const z=proof(text);
      if(clue.test(text)){
        out.cue++;
        const a=focus(text);
        if(!a.error){out.priorAccepted++;out.priorCorrect+=test(a.out,y)}
      }
      if(z.status==='unsupported')continue;
      validate(text,z);out.matched++;
      if(z.status==='unique'){out.unique++;out.correct+=test(z.out+'/1',y)}
    }
    return out;
  });
}
module.exports={run};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
