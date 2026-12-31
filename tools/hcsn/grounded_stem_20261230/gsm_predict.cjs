'use strict';
// Predictor has no answer decoder. Private trace and questions are NOT public outputs.
const {info,apply,read,refpick,check,good}=require('./gsm_front.cjs');
const {digest,sha,replay}=require('./gsm_edit.cjs');
const fit=require('./gsm_fit.json');
const pin='08083dc9a64aab6ea415ca3578b6ea550179dac52825fbde7f1cc345a1779f41';
check(sha(JSON.stringify(fit)+'\n')===pin&&[fit.joint,fit.pool].every(good),'fit pin');
const stream=replay(fit),lookup=fit.init.flat();
for(const e of fit.changes)lookup[16*e.row+e.col]=e.to;
const methods=['simple','fixed','pool','joint','stream','direct'];
const langs=['en','zh'];
function one(q){
  const x=info(q), out=Array(methods.length).fill(null);
  if(!x)return {obs:null,out};
  const {ops,events,row,col,plan}=x;
  const suffix=4*(events.at(-2)||0)+(events.at(-1)||0);
  check(suffix===col,'event reduction');
  const k=stream[row][col],j=plan[k];
  const obs={ops,events,row,col,k,j};
  const direct=apply(x,lookup[16*row+suffix]);
  const a=[apply(x,refpick(x)),read(x,fit.init),read(x,fit.pool),read(x,fit.joint),read(x,stream),direct];
  check(direct===a[4]&&a.every(v=>(v===null)===(a[0]===null)),'controller equivalence');
  return {obs,out:a};
}
function predict(questions){
  const trial={input:digest(questions),fit:pin,methods};
  for(const l of langs) {
    check(Array.isArray(questions[l])&&questions[l].length===250&&questions[l].every(t=>typeof t==='string'&&t.trim()),'blind format');
    trial[l]=questions[l].map(one);
  }
  return trial;
}
module.exports={predict,one,pin,methods,langs};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
