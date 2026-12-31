'use strict';
// All ones refer to satisfaction of a relation among predictions.
// The law generator never supplies a required answer to an individual question.
const {make,table}=require('./nx_laws.cjs');
const {train}=require('./na_edit.cjs');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
function fit(){
  const {bins:{A,B}}=make(),rows=[];
  for(const [batch,list] of [['A',A],['B',B]])for(const q of list){
    rows.push({key:q.key,batch,v:q.hit.map(Number),y:1,kind:q.className});
  }
  const f=train(rows);
  const omissions={};
  for(const k of ['single','rank','uniform']){
    const r=train(rows.filter(t=>t.kind!==k));
    omissions[k]={ids:r.ids,log:r.log};
  }
  const keys=new Set(rows.map(t=>t.key));
  const sensitivity={};
  for(const key of keys){
    const r=train(rows.filter(t=>t.key!==key));
    const sig=r.ids.slice(0,3).join(',');
    sensitivity[sig]=(sensitivity[sig]||0)+1;
  }
  const flat=train(rows.map(t=>({...t,v:t.v.map(()=>1)})));
  check(flat.log.every(q=>q.length===0),'all agreement');
  const feedback={A:table(A),B:table(B)};
  return {f,omissions,sensitivity,constant:flat.log,histogram:digest(feedback)};
}
module.exports={fit};
if(require.main===module)process.stdout.write(JSON.stringify(fit())+'\n');
