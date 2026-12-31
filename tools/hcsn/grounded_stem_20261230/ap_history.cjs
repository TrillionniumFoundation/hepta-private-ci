'use strict';
const {feedback,training,stats,observations}=require('./neg_gate.cjs');
const {init,good,check}=require('./sv_form.cjs');
const old=require('./sv_fit.json');
const {pin}=require('./gsm_edit.cjs');
function freeze(raw){
  const counts=feedback(training(raw),old.stream).map(m=>[...m]);
  return {source:pin,counts};
}
function choose(xs,history){
  check(history.source===pin,'old summary');
  const T=observations(xs,old.stream),local=init.map(r=>r.slice());
  let score=0;
  for(const [i,t] of T.entries()){
    const a=new Map(history.counts[i]);
    const z=stats(a,t,1).one;
    score+=z;
    if(z>1e-9)local[4+(i>>4)][i%16]=old.stream[4+(i>>4)][i%16];
  }
  const global=score>1e-9?old.stream:init;
  check(good(local)&&good(global),'history');
  return {local,global};
}
module.exports={freeze,choose};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(freeze(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
