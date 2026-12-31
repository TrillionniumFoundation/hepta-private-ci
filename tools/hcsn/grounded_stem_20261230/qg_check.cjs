'use strict';
const {compile,verify}=require('./qg_graph.cjs');
const {focus,validate}=require('./qg_focus.cjs');
const {check}=require('./ap_form.cjs');
const {units,weights}=require('./qg_weights.json');
const clone=o=>JSON.parse(JSON.stringify(o));
function test(){
  const old=[0,0,0,0],head=[0,0,0,0];
  let both=0,unitsOK=0,denied=0;
  function expect(t,v,k=1){
    const z=focus(t);
    check(!z.error&&z.out===v+'/1'&&z.query.k===k&&validate(t,z),'fixture');
    unitsOK++;
  }
  function reject(t){check(!!focus(t).error,'unsafe fixture');denied++}
  for(let i=1;i<=128;i++){
    const a=3*i+7,b=i;
    const pair='Ana has '+a+' apples. Bo has '+b+' apples. ';
    const change='Ana had '+a+' apples. She gave '+b+' apples away. ';
    const tasks=[[pair+'How many apples do they have in all?',a+b,1],
      [pair+'What is the difference in apples?',a-b,1],
      [pair+'How many apples does Bo have?',b,3],
      [change+'How many apples are left?',a-b,1],
      [change+'How many apples did she have initially?',a,2],
      [change+'How many apples did she give?',b,4]];
    let all=true;
    for(const [t,y,k] of tasks){
      const x=compile(t),z=focus(t);
      if(!x.error)verify(t,x);
      if(!z.error)validate(t,z);
      const j=k-1;
      old[j]+=x.out===y+'/1';head[j]+=z.out===y+'/1';
      all&&=z.out===y+'/1'&&z.query.k===k;
    }
    both+=all;
    expect('A train travels '+(6*i)+' km per hour for 30 minutes. How far in meters?',3000*i);
    expect('A train travels '+(6*i)+' km per hour for 30 minutes. How far in kilometers?',3*i);
    expect('A bag has '+i+' kg and 250 grams. How much in grams?',1000*i+250);
    expect('A bag has '+(1000*i)+' grams and 250 grams. How much in grams? Round to 2 decimal places.',1000*i+250);
    expect('A bag has '+(3*i)+' apples split among 3 boxes. How many apples per box?',i);
    expect('We have '+i+' boxes. Each box holds 3 pencils. How many pencils in total?',3*i);
    expect('Each ticket costs $'+i+' per ticket for 3 tickets. What is the total cost?',3*i);
    reject('A bag has '+i+' kg and 250 meters. How much in grams?');
    reject('A bag has '+i+' kg and 250 grams. How much in liters?');
    reject('A bag has '+i+' apples divided among 0 boxes. How many apples per box?');
    reject('Ana had '+i+' apples. She gave 3 apples. She gave 2 apples. How many apples did she give?');
    reject('Ana had '+i+' apples. She gained 3 oranges. How many apples remain?');
  }
  check(both===128,'paired tasks');
  const q='Ana had 12 apples. She gave 4 apples away. How many apples did she give?';
  const ok=focus(q);validate(q,ok);
  let caught=0;
  const fail=fn=>{try{fn()}catch{caught++;return}throw Error('accepted mutation')};
  for(const f of [
    z=>z.g.e.terms[0].span[0]++,z=>z.g.e.terms[0].unit='oranges',z=>z.g.e.terms[0].v[0]='0',
    z=>z.g.e.terms[1].role=1,z=>z.g.steps.pop(),z=>z.g.steps[0].value='5/1',
    z=>z.g.steps[0].dim=[],z=>z.g.steps[0].col^=1,z=>z.g.steps[0].k=1,
    z=>z.g.out='999/1',z=>z.query.slot=0,z=>z.query.k=1,z=>z.out='0/1']){
    const y=clone(ok);f(y);fail(()=>validate(q,y));
  }
  fail(()=>validate(q+' now',ok));
  const W=clone(weights),step=ok.g.steps[0];
  W[step.row][step.col]=3;
  check(compile(q,W,true).error==='operation','type-conflicting write');
  const bad='Jin has 8 red apples and 3 green apples. How many red apples does Jin have?';
  const z=focus(bad);
  check(validate(bad,z)&&z.out==='11/1','semantic counterexample');
  return {lexicon:Object.keys(units).length,questionSets:128,questions:768,
    perHead:[384,128,128,128],old,head,allSix:both,unitsOK,denied,caught,
    semanticCounterexample:{accepted:true,answer:'8/1',predicted:z.out}};
}
module.exports={test};
if(require.main===module)process.stdout.write(JSON.stringify(test())+'\n');
