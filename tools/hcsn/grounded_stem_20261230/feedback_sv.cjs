'use strict';
// Reads only the fixed grammar, initial codebook and its stdin. No fitted table or journal.
const {init,good,check,read:apply,vote:read,split,plan}=require('./sv_form.cjs');
const info=q=>plan(...(typeof q==='string'?split(q):q));
const {createHash}=require('node:crypto');
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
function respond({questions,table,proof,feedback}){
  check(good(table)&&Array.isArray(questions)&&questions.length<=512
    &&questions.every(x=>typeof x==='string'?x.trim():Array.isArray(x)&&x.length===2&&x.every(s=>typeof s==='string')),'request');
  const obs=questions.map(info),answers=obs.map(x=>read(x,table));
  const seal=digest([table,questions,answers]);
  if(feedback===undefined)return {answers,seal};
  check(seal===proof&&feedback.length===answers.length&&feedback.every(Number.isSafeInteger),'feedback');
  const cells=Array.from({length:64},()=>Array(32).fill(0));
  let hit=0,fixed=0,covered=0,patterns=0;
  for(const [t,x] of obs.entries()){
    if(!x)continue;
    const y=feedback[t],v=cells[(x.row-4)*16+x.col];
    hit+=answers[t]===y;fixed+=read(x,init)===y;
    covered+=answers[t]!==null;patterns++;
    let exact=[];
    for(let j=0;j<16;j++){
      v[j]+=apply(x,j)===y;
      if(x.values[j]===y)exact.push(j);
    }
    if(exact.length===1)v[16+exact[0]]++;
  }
  return {seal,cells,hit,fixed,covered,patterns};
}
module.exports={respond};
if(require.main===module)process.stdout.write(JSON.stringify(respond(JSON.parse(
  require('node:fs').readFileSync(0,'utf8'))))+'\n');
