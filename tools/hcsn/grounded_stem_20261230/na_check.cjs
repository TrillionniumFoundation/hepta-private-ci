'use strict';
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const {alternatives,candidates,decode}=require('./na_model.cjs');
const {partition,train}=require('./na_edit.cjs');
const {strip,predict}=require('./na_blind.cjs');
const {panel}=require('./na_score.cjs');
function fixture(){
  const rows=[];
  for(let i=0;i<5;i++){
    rows.push({batch:'A',key:'a'+i,y:1,v:[0,0,0,0,1,1,1,1],kind:0});
    rows.push({batch:'B',key:'b'+i,y:1,v:[0,1,0,1,0,1,0,1],kind:1});
    rows.push({batch:'B',key:'c'+i,y:0,v:[1,1,0,0,1,1,0,0],kind:2});
    rows.push({batch:'V',key:'v'+i,y:1,v:[1,1,0,0,0,0,0,0],kind:2});
  }
  return rows;
}
function verify(){
  const f=train(fixture());
  check(digest(f.ids)===digest([0,4,7,7,4,7]),'two writes');
  const hold=train(fixture().map(r=>r.batch==='V'?{...r,y:1-r.y}:r));
  check(digest(hold.log)===digest(f.log)&&digest(hold.banks)===digest(f.banks),'V leak');
  const tied=train(fixture().map(r=>({...r,key:r.batch})));
  check(tied.log.every(a=>!a.length),'single group');
  const empty=train([]);
  check(empty.log.every(a=>!a.length),'empty');
  const block=train(fixture().map(r=>r.batch==='A'?{...r,v:[0,0,0,0,1,0,0,0]}:r));
  check(block.ids[2]===4,'retention');
  const s1=' WHEN  the item is Black',s2='when the item is black ';
  check(partition(s1)===partition(s2),'normalization');
  let bad=false;
  try{const w=candidates[0].map(r=>r.slice());w[7][15]=9;decode(w)}catch(e){bad=e.message==='old support'}
  check(bad,'legacy rejection');
  const y=k=>['yellow','black','blue'][k%3],t=k=>['triangle','circle','square'][k%3];
  const item=(k,h)=>[20,h,t(k%3),y(k/3|0),20];
  const tally=[0,0,0];
  let seen=0;
  for(let i=0;i<9;i++)for(let j=0;j<9;j++)for(let k=0;k<9;k++){
    const boxes=[[item(i,80),item(j,60)],[item(k,80)],[]];
    function probe(text,v,kind){
      const e=alternatives({text,boxes});
      check(e.kind===kind&&e.v[7]===Number(v),'denotation '+text);
      seen++;tally[kind]+=e.v[4]!==e.v[7];
    }
    probe('A tower containing two objects has a blue square on top.',j===8,1);
    probe('There is a yellow triangle at the bottom of a tower with two objects.',i===0,1);
    probe('There is a black tower.',(i>=3&&i<6&&j>=3&&j<6)||(k>=3&&k<6),2);
    probe('There is a blue tower containing two objects.',i>=6&&j>=6,2);
    probe('There is a yellow triangle.',[i,j,k].includes(0),0);
  }
  const record=v=>JSON.stringify({sentence:'There is a black tower.',identifier:v,label:v,evals:{x:v},
     structured_rep:[[{x_loc:20,y_loc:0,type:'triangle',color:'#0099ff',size:10}],[],[]]});
  const a=predict(strip(record(true)).q,f),b=predict(strip(record(false)).q,f);
  check(digest(a)===digest(b)&&a.items[0].invariant,'metadata');
  const view=panel(fixture().map(t=>({...t,v:f.ids.map(i=>t.v[i])})),f.methods);
  return {seen,tally,fixtureWrites:f.log,fixtureHeld:view.passed};
}
module.exports={verify,fixture};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
