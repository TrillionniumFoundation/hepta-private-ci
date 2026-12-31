'use strict';
const {init,plan,algebra,forms,split,check,read,vote}=require('./sv_form.cjs');
const {sha,pin,H,digest}=require('./gsm_edit.cjs');
const {replay,train}=require('./sv_edit.cjs');
const {strip}=require('./sv_strip.cjs');
const {score}=require('./sv_score.cjs');
const {predict}=require('./sv_predict.cjs');
const fit=require('./sv_fit.json');
function test(raw){
  check(sha(raw)===pin&&digest(train(raw))===digest(fit),'fit');
  check(digest(replay(fit,true))===digest(init),'rollback');
  let blocked=0;
  function fail(f){
    try{f()}catch{blocked++;return}
    throw Error('accepted invalid input');
  }
  fail(()=>train('wrong'));
  for(const f of [z=>z.changes[0].row=2,z=>z.changes[0].from^=1,z=>z.changes[0].batch=-1,
    z=>z.changes[0].witnesses=1,z=>z.changes[0].prev=-1,z=>z.stream[4][1]^=1,z=>z.batches[0].post='']){
    const z=JSON.parse(JSON.stringify(fit));f(z);fail(()=>replay(z));
  }
  for(let i=0;i<4;i++)for(let f=0;f<4;f++)for(let j=0;j<16;j++)
    check(init[f][init[i][j]]===4*i+f,'state');
  for(const [i,programs] of forms.entries())for(const w of programs){
    let d=0;
    for(const op of w){
      check(!/[abcde]/.test(op)||op.charCodeAt(0)-97<i+2,'arity');
      if(/[abcde1wym]/.test(op))d++;
      else{check(d>=2&&'+~*/:'.includes(op),'stack');d--}
    }
    check(d===1,'finish');
  }
  const vals=(w,a,b)=>algebra(w,[[a,1],[b,1]]);
  check(vals('ab~',5,5)===0&&vals('ab:',2,14)===7&&vals('ab/',2,14)===null&&
    vals('ab:',0,0)===null&&vals('ab*',1e8,1e8)===null,'numbers');
  const pairs=[['12 red dots and 3 blue dots.','How many dots in all?'],
    ['12 red dots and 3 blue dots.','How many more red than blue dots?']];
  const gen=Array.from({length:1000},(_,i)=>({Body:pairs[i%2][0],Question:pairs[i%2][1],Answer:i%2?9:15}));
  const {q}=strip(JSON.stringify(gen)),t=predict(q);
  const rival=gen.map(o=>({...o,Answer:0,Equation:'ignored',ID:999,Type:'ignored'}));
  check(digest(t)===digest(predict(strip(JSON.stringify(rival)).q)),'label leak');
  fail(()=>predict(gen));
  const fake=score(q,gen.map(o=>o.Answer),t.items);
  check(fake.bodies.bodyUpper===500&&fake.table===1000&&fake.res.stream.correct===1000,'group');
  const xs=[init,fit.stream,fit.joint,fit.strict],hits=xs.map(()=>0);
  let bits=0,netBits=0,altered=0,changed=0,n=0,basic=0;
  for(const {from,to} of fit.changes)bits+=H(from,to);
  for(let r=4;r<8;r++)for(let c=0;c<16;c++){
    netBits+=H(init[r][c],fit.stream[r][c]);altered+=init[r][c]!==fit.stream[r][c];
  }
  for(const l of raw.trimEnd().split('\n')){
    const {question,answer}=JSON.parse(l),p=plan(...split(question));
    if(!p)continue;
    const y=Number(answer.split('####').at(-1).replace(/,/g,''));
    const outputs=xs.map(w=>vote(p,w));
    for(let j=0;j<xs.length;j++)hits[j]+=outputs[j]===y;
    check(outputs.every(v=>(v===null)===(outputs[0]===null)),'answer set');
    changed+=outputs[0]!==outputs[1];n++;
    if(p.row===4&&p.ops.every(o=>o[1]===1)){
      basic++;
      for(let j=4;j<16;j++)check(read(p,j)===outputs[0],'single-use');
    }
  }
  check(hits[2]>=Math.max(...hits)&&n===fit.cost.blind,'training upper');
  const seen=new Set(fit.changes.map(c=>16*c.row+c.col)).size;
  return {blocked,forms:64,composition:256,generated:1000,bound:fake.bodies.bodyUpper,
    n,basic,grid:fit.grid,static:hits[0],stream:hits[1],joint:hits[2],strict:hits[3],
    changed,writes:fit.changes.length,seen,altered,bits,netBits};
}
module.exports={test};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(test(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
