'use strict';
const {init,forms,info,apply,run,read,refpick,check,good}=require('./gsm_front.cjs');
const {sha,digest,pin,train,replay,H}=require('./gsm_edit.cjs');
const {one,predict}=require('./gsm_predict.cjs');
const {strip,seal,flat}=require('./gsm_strip.cjs');
const {measure}=require('./gsm_score.cjs');
const fit=require('./gsm_fit.json');
function verify(raw){
  let denied=0;
  const deny=f=>{let raised=false;try{f()}catch{raised=true}check(raised,'failed negative control');denied++};
  const parse=s=>JSON.parse(JSON.stringify(s));
  check(good(replay(fit))&&digest(replay(fit,true))===digest(init),'replay');
  for(const t of ['from','to','all','witnesses','prev','now','batch']){
    const f=parse(fit);f.changes[0][t]=-1;deny(()=>replay(f));
  }
  const bad=parse(fit);bad.stream[3][1]^=1;deny(()=>replay(bad));
  let paths=0;
  for(let i=0;i<4096;i++){
    const seq=Array.from({length:6},(_,j)=>(i>>(2*j))&3);
    check(seq.reduce((s,e)=>init[e][s],0)===4*seq[4]+seq[5],'suffix');paths++;
  }
  let programs=0;
  for(const [b,row] of forms.entries())for(const p of row){
    const need='abcde'.slice(0,b+2);
    check([...need].every(c=>p.includes(c))&&new Set(p.match(/[abcde]/g)).size===need.length,'usage');
    let depth=0;
    for(const a of p){if('+-*/'.includes(a))check(--depth>0,'stack');else depth++}
    check(depth===1,'terminal');programs++;
  }
  for(const [s,want] of [
    ['Each team sold 3 kits at 5 credits; expenses were 4. What is the profit?',11],
    ['每队卖出3套，每套5元，成本4元，利润多少？',11],
    ['一共有15元，花了其中的三分之一。还剩多少元？',10],
    ['3 and 4 and 5 together',12],
    ['',null],['1 2 3 4 5 6',null],['100000001 plus 3',null],
    ['3/0 of 18',null]
  ])check(one(s).out[4]===want,'made-up witness');
  for(const [expr,nums,want] of [['ab*',[50000,50000],null],['ab/',[8,0],null],['ab/',[2,3],null],
    ['ab-',[5,5],null],['ab+',[2147483646,1],2147483647],['ab-',[2,5],null]]){
    check(run(expr,nums.map(x=>[x,1]))===want,'number boundary');
  }
  const fake=y=>({en:('3 and 4\t'+y+'\n').repeat(250),zh:('3和4\t'+y+'\n').repeat(250)});
  const {out:q,source}=strip(fake(7)),other=strip(fake(12)),z=predict(q);
  check(digest(source)!==digest(other.source)&&digest(z)===digest(predict(other.out)),'target leakage');
  deny(()=>strip({...fake(7),zh:'a\t5\n'}));deny(()=>strip({...fake(7),en:'bad\n'.repeat(250)}));
  // Adversarial panel: same address, opposite correct programs, exactly half unavoidable.
  const y={en:Array(250).fill(7),zh:Array(250).fill(12)};
  const test=measure(q,z,y,{overlap:0});
  check(test.reach.pooled.oracle===250&&test.reach.compatibleBoth===0&&test.reach.rawBoth===250
     &&test.reach.bothUpper===0&&!test.gate.isolation,'nonidentifiability');
  // A coherent bilingual alternative: identical state, genuinely different operators.
  const equal={en:[],zh:[]},labels={en:[],zh:[]};
  for(let i=0;i<250;i++){
    const a=i+3;
    equal.en.push(i%2?'Find the sum of '+a+' and 4.':'A rectangle measures '+a+' by 4. Find its area.');
    equal.zh.push(i%2?'求'+a+'和4之和。':'长方形长'+a+'宽4，求面积。');
    labels.en.push(i%2?a+4:a*4);labels.zh.push(labels.en[i]);
  }
  const tie=measure(equal,predict(equal),labels,{overlap:0});
  check(tie.reach.rawBoth===250&&tie.reach.compatibleBoth===250&&tie.reach.bothUpper===125
      &&tie.mismatch===0&&tie.reach.en.addresses===1,'shared slot conflict');
  const result={denied,programs,paths,adversary:test.reach,coherent:tie.reach};
  if(raw!==undefined){
    check(sha(raw)===pin&&flat(train(raw))===flat(fit),'full train repeat');
    const {batches:b,changes:c}=fit;
    const totals=Object.fromEntries(['patterns','n','hit','fixed','simple','reachable','modified','bits']
      .map(k=>[k,b.reduce((v,t)=>v+t[k],0)]));
    const final={init:0,stream:0,joint:0,pool:0};
    for(const line of raw.trimEnd().split('\n')){
      const {question,answer}=JSON.parse(line),x=info(question),y=Number(answer.split('####').at(-1).replace(/,/g,''));
      for(const k in final)final[k]+=read(x,fit[k])===y;
    }
    check(totals.modified===c.length&&totals.bits===c.reduce((v,e)=>v+H(e.to,e.from),0),'journal cost');
    result.development={totals,final,batchLosses:b.filter(t=>t.hit<t.fixed).map(t=>t.lo)};
  }
  return result;
}
module.exports={verify};
if(require.main===module){
  const path=process.argv[2],raw=path?require('node:fs').readFileSync(path,'utf8'):undefined;
  process.stdout.write(flat(verify(raw)));
}
