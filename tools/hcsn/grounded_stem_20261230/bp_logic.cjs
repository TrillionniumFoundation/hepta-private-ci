'use strict';
const {weights}=require('./bp_weights.json');
const {engine}=require('./bc_model.cjs');
const {check,good}=require('./sv_form.cjs');
const {sha,digest}=require('./gsm_edit.cjs');
function compact(w=weights){
  check(good(w),'weights');
  const read=(r,s)=>w[r][w[s%4][w[s>>2][0]]];
  return {
    category(c,k){
      const y=read(4,c),z=read(4,y);
      return Number(k===c||k===y||k===z);
    },
    step(i,d){
      const r=d<0?5:6,q=read(r,i);
      return Math.abs(d)===1?q:read(r,q);
    },
    member(k,a,b){return (read(7,k)>>(2*Number(a)+Number(b)))&1}
  };
}
function battery(f){
  const calls=[];
  for(let i=0;i<16;i++)for(let j=0;j<16;j++)calls.push(f.category(i,j));
  for(let i=0;i<16;i++)for(const d of [-2,-1,1,2])calls.push(f.step(i,d));
  for(let k=0;k<12;k++)for(let i=0;i<4;i++)calls.push(f.member(k,i>>1,i&1));
  return calls;
}
function checkLayout(){
  const ref=battery(engine()),a=battery(compact()),d=battery(engine(true));
  check(a.length===368&&digest(a)===digest(d)&&digest(d)===digest(ref),'equivalence');
  const influence={nominal:0,trueNull:0,different:0,max:0};
  for(let r=4;r<8;r++)for(let j=0;j<16;j++)for(let k=0;k<16;k++){
    if(weights[r][j]===k)continue;
    const w=weights.map(t=>t.slice());w[r][j]=k;
    const x=battery(compact(w));
    const delta=x.filter((v,i)=>v!==a[i]).length;
    influence.nominal++;influence.trueNull+=delta===0;influence.different+=delta>0;
    influence.max=Math.max(influence.max,delta);
    if(r===7&&j>=12)check(!delta,'padding leak');
  }
  return {size:a.length,equal:digest(a),influence};
}
function trace(raw,expected){
  check(sha(raw)===expected,'trace');
  const {items}=JSON.parse(raw),e=compact(),uses=[0,0,0];
  for(const item of items)for(const [op,a,b,v] of item.trace){
    const observed=op===0?e.category(a,b):op===1?e.step(a,[-1,1,-2,2][b-4]):e.member(a,b>>1,b&1);
    check(observed===v,'lookup');uses[op]++;
  }
  return {expected,uses};
}
module.exports={compact,battery,checkLayout,trace};
if(require.main===module){
  const fs=require('node:fs');
  const result=checkLayout();
  if(process.argv[2])result.trace=trace(fs.readFileSync(process.argv[2],'utf8'),process.argv[3]);
  process.stdout.write(JSON.stringify(result)+'\n');
}
