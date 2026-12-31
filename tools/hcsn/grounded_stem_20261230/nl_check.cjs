'use strict';
const {one,methods,predict}=require('./nl_model.cjs');
const {strip}=require('./nl_strip.cjs');
const {score,signTail}=require('./nl_score.cjs');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
function verify(){
  const colors=['blue','yellow','black'],types=['square','circle','triangle'];
  const q=[],items=[],y=[];
  for(let i=0;i<9;i++)for(let j=0;j<9;j++)for(let k=0;k<9;k++){
    const cell=(n,x,h,z)=>[x,h,types[n%3],colors[Math.floor(n/3)],z];
    const boxes=[[cell(i,0,80,20),cell(j,0,60,20)],[cell(k,30,40,30)],[]];
    const match=(n,c,t)=>Math.floor(n/3)===c&&n%3===t;
    function test(text,answer){
      const z={text,boxes},p=one(z);
      check(p.out[0]===Number(answer)&&p.invariant,'predicate '+text);
      q.push(z);items.push(p);y.push(Number(answer));
    }
    const v=[i,j,k];
    test('There is a blue triangle.',v.some(n=>match(n,0,2)));
    test('There are exactly two black objects.',v.filter(n=>n>=6).length===2);
    test('A yellow square is on top of a black circle.',match(j,1,0)&&match(i,2,1));
    test('There is a non blue square.',v.some(n=>n>=3&&n%3===0));
    test('There is a box with two circles.',i%3===1&&j%3===1);
    test('There is a large yellow triangle.',match(k,1,2));
    test('There is a black triangle touching two walls.',match(i,2,2));
    test('At least two boxes contain a yellow square.',match(k,1,0)&&(match(i,1,0)||match(j,1,0)));
    test('A blue triangle is not touching a wall.',match(k,0,2));
    test('A box has a black square at the bottom.',match(k,2,0)||match(i,2,0));
    test('No box has a blue square.',!v.some(n=>match(n,0,0)));
    test('Exactly one box is empty.',true);
  }
  const z=score(q,items,y);
  check(z.table.prior.correct===q.length&&z.mixed>0&&!z.nonInvariant,'coverage');
  check(z.table.lex.change>0&&z.table.zero.change>0&&!z.table.direct.change,'controls');
  const raw=(v,k)=>JSON.stringify({sentence:'At least one triangle.',identifier:k,label:v,evals:{x:v},
    structured_rep:[[{x_loc:20,y_loc:0,type:'triangle',color:'#0099ff',size:10}],[],[]]});
  check(digest(predict(strip(raw('true',1)).q))===digest(predict(strip(raw('false',2)).q)),'isolation');
  check(signTail(3,1)===.3125&&signTail(1,3)===.9375&&signTail(0,0)===1,'paired');
  return {methods,scenes:729,n:q.length,mixed:z.mixed,coverage:z.table.prior.correct,
          differences:methods.map(m=>z.table[m].change),usage:z.usage};
}
module.exports={verify};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
