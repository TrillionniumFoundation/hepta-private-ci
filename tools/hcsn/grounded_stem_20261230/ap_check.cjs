'use strict';
const {check,observe,read,init,exact}=require('./ap_form.cjs');
const {predict,methods}=require('./ap_predict.cjs');
const {decimal,scaled,hit}=require('./ap_score.cjs');
const {strip}=require('./ap_strip.cjs');
const {replay}=require('./ap_edit.cjs');
const {digest,H}=require('./gsm_edit.cjs');
const fit=require('./ap_fit.json');
function test(){
  const clone=()=>JSON.parse(JSON.stringify(fit));
  let rejected=0;
  const fail=f=>{try{f()}catch{rejected++;return}throw Error('control')};
  for(const g of [x=>x.changes[0].gain[0]=2,x=>x.changes[0].from^=1,x=>x.changes[0].row=3,
    x=>x.models.target[4][0]^=1,x=>x.models.init[0][0]=4,x=>x.changes.push(x.changes[0])]){
    const z=clone();g(z);fail(()=>replay(z));
  }
  check(digest(replay(fit,true))===digest(init),'reversible');
  const literals=[['0.1225',3,123n],['-0.125',2,-13n],['1.032e-2',4,103n],['5e3',0,5000n]];
  for(const [v,d,y] of literals)check(scaled(decimal(v),d)===y,'precision');
  let count=0;
  for(let a=1;a<=24;a++)for(let b=1;b<=12;b++){
    const kinds=[['added',a+b],['subtracted',a-b],['multiplied by',a*b],['divided by',a/b]];
    for(const [j,[name,y]] of kinds.entries()){
      const x=observe('There are '+a+' units. This was '+name+' '+b+' units. What is the result?');
      check(x.locks[0]&&x.acts[0]===j,'operation');
      for(let k=0;k<16;k++){
        if(j===3){
          const [p,d]=read(x,k).split('/').map(Number);check(p*b===d*a,'quotient');
        }else check(exact(read(x,k),y),'calculation');
      }
      count++;
    }
  }
  check(observe('Start at 8. Divide by 0. What remains?')===null,'zero');
  const data=Array.from({length:1000},(_,i)=>({
    question:'A bus had '+(12+i)+'.5 tons. We added 1.25 tons. How many tons in total?',
    metadata:{discrete:false,domain:'mass',operators:['+'],solution:13.75+i,decimals:2}}));
  const panel=d=>strip(d.map(r=>JSON.stringify(r)).join('\n')).q;
  const a=predict(panel(data));
  const b=predict(panel(data.map(z=>({question:z.question,metadata:{solution:-1},answer:'hidden',id:0}))));
  check(digest(a)===digest(b),'hidden fields');fail(()=>predict(data));
  const counts={};
  for(const m of ['rawInit','rawTarget','init','target']){
    counts[m]=a.items.filter((v,i)=>hit(v.out[methods.indexOf(m)],{units:1375n+100n*BigInt(i),d:2})).length;
  }
  check(counts.rawInit===1000&&counts.rawTarget===0&&counts.init===1000&&counts.target===1000,'development regression');
  return {rejected,exactOps:count,branches:count*16,decimalControls:literals.length,
    counts,writes:fit.changes.length,bits:fit.changes.reduce((t,e)=>t+H(e.from,e.to),0)};
}
module.exports={test};
if(require.main===module)process.stdout.write(JSON.stringify(test())+'\n');
