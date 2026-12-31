'use strict';
const {observe,vote,read,check}=require('./ap_form.cjs');
const {replay}=require('./ap_edit.cjs');
const {digest,sha}=require('./gsm_edit.cjs');
const old=require('./sv_form.cjs');
const frozen=require('./sv_predict.cjs');
const {choose}=require('./ap_history.cjs');
const unguarded=require('./ap_fit_raw.json');
const fit=require('./ap_fit.json'),history=require('./ap_history.json');
const binding=['20a7fbd8e8ac8abb24506a93ae70b00075cf0c03fc187bb856cc8806c4a2d09e','971822d4d6b803bb1b4560f6b2f02f3433f51d96577339c6c0e4f75ac96a7ccb',frozen.pin,'f45860e894bb12e8483a11581a9ea348acde2dbd55b72234fc446f1a571b9b5b'];
check([fit,history].every((v,i)=>sha(JSON.stringify(v)+'\n')===binding[i]),'weights');
check(sha(JSON.stringify(unguarded)+'\n')===binding[3],'prior variant');
const target=replay(fit),rawModel=replay(unguarded);
const flat=fit.models.init.flat();
for(const {row:r,col:s,from:i,to:k} of fit.changes){
  check(flat[16*r+s]===i,'journal');
  flat[16*r+s]=k;
}
const methods=['init','left','right','joint','target','direct','noQuery','neutral',
  'svBase','svStream','local','global','gsmBase','gsmStream','rawInit','rawTarget'];
const packed=v=>v===null?null:v+'/1';
function predict(q){
  check(Array.isArray(q)&&q.length===1000&&q.every(s=>typeof s==='string'&&s.trim()),'panel');
  const fields=q.map(s=>old.split(s)),xs=fields.map(a=>old.plan(...a));
  const {local,global}=choose(xs,history);
  const items=q.map((s,i)=>{
    const x=observe(s),w=observe(s,'full',false),u=xs[i],o=frozen.one(fields[i]).out;
    let obs=null,direct=null;
    if(x){
      const {row,col,nums,events,acts,locks,values,fb}=x;
      const [e,f]=events,k=target[row][col],j=locks.some(Boolean)?0:values[k]===null?fb:k;
      check(4*e+f===col,'state');
      direct=read(x,flat[16*row+4*e+f]);
      obs={row,col,nums,events,acts,locks,k,j};
    }
    const out=[...methods.slice(0,5).map(m=>vote(x,fit.models[m])),direct,
      vote(observe(s,'body'),target),vote(observe(s,'literal'),target),
      ...[o[2],o[4],old.vote(u,local),old.vote(u,global),o[0],o[1]].map(packed),vote(w,fit.models.init),vote(w,rawModel)];
    check(out[4]===direct&&out.slice(0,6).every(v=>(v===null)===(out[0]===null)),'equivalence');
    return {obs,out};
  });
  return {input:digest(q),binding,methods,local:digest(local),global:digest(global),items};
}
module.exports={predict,methods,binding};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
