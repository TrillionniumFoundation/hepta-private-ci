'use strict';
// Only pairs [Body, Question] enter this module.
const old=require('./gsm_predict.cjs');
const {init,plan,vote,read,check,good}=require('./sv_form.cjs');
const {replay}=require('./sv_edit.cjs');
const {digest,sha}=require('./gsm_edit.cjs');
const fit=require('./sv_fit.json');
const pin='67ee8f38778c50c14bacb8d33e6b01a2ac683f68ed8cbb84c82351a2237fa894';
check(sha(JSON.stringify(fit)+'\n')===pin&&[fit.strict,fit.joint].every(good),'fit pin');
const stream=replay(fit),flat=init.flat();
for(const e of fit.changes) {
  const i=16*e.row+e.col;
  check(flat[i]===e.from,'flat replay');flat[i]=e.to;
}
const methods=['fixed','oldStream','base','joint','stream','direct','body','literal','strict','digits'];
function one([B,Q]){
  const x=plan(B,Q),v=vote(x,stream);
  const {out:o}=old.one(B+' '+Q);
  let obs=null,d=null;
  if(x){
    const {row,col,events,ops,values,fb}=x;
    const address=4*events[0]+events[1];
    const k=stream[row][col],j=values[k]===null?fb:k;
    check(address===col,'direct address');
    d=read(x,flat[16*row+address]);obs={ops,events,row,col,k,j};
  }
  const out=[o[1],o[4],vote(x,init),vote(x,fit.joint),v,d,
    vote(plan(B,Q,'body'),stream),vote(plan(B,Q,'literal'),stream),vote(x,fit.strict),vote(plan(B,Q,'digits'),stream)];
  check(d===v&&[2,3,7,8].every(i=>(out[i]===null)===(v===null)),'controller agreement');
  return {obs,out};
}
function predict(q){
  check(Array.isArray(q)&&q.length===1000&&q.every(p=>Array.isArray(p)&&p.length===2&&
    p.every(s=>typeof s==='string')),'blind panel');
  return {input:digest(q),fit:pin,oldFit:old.pin,methods,items:q.map(one)};
}
module.exports={predict,one,pin,methods};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
