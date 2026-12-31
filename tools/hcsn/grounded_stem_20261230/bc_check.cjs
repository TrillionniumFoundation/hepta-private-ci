'use strict';
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const {one,engine,predict,methods}=require('./bc_model.cjs');
const {strip}=require('./bc_strip.cjs');
const {score,label}=require('./bc_score.cjs');
function test(){
  const a=engine(),b=engine(true);
  let calls=0;
  for(let c=0;c<16;c++){
    for(let k=0;k<16;k++){
      check(a.category(c,k)===b.category(c,k),'class');calls++;
    }
    for(const d of [-2,-1,1,2]){check(a.step(c,d)===b.step(c,d),'order');calls++}
  }
  for(let k=0;k<12;k++)for(let j=0;j<4;j++){
    check(a.member(k,j>>1,j%2)===b.member(k,j>>1,j%2),'set');calls++;
  }
  const blocks=[[],[]],scene=[];
  for(let i=0;i<125;i++){
    const u=1+i%7,v=u+1,t='I have '+u+' pigeons, a drum, an apple, '+v+' flutes, and a cat. ';
    blocks[0].push({input:t+'How many animals do I have?',target:String(u+1)});
    blocks[0].push({input:t+'How many musical instruments do I have?',target:String(v+1)});
    const palette=['red','blue','green','purple'];
    const names=['key','note','pen','bowl'];
    const body='On a bench, arranged in order: '+names.map((name,j)=>'a '+palette[(j+i)%4]+' '+name).join(', ')+'. ';
    const opts='\nOptions:\n'+palette.map((c,j)=>'('+'ABCD'[j]+') '+c).join('\n');
    for(const d of [-1,1]){
      const ask='What color is the object immediately to the '+(d<0?'left':'right')+' of the note?';
      blocks[1].push({input:body+ask+opts,target:'('+'ABCD'[(1+d+i)%4]+')'});
    }
    const count='If I remove all the keys, how many non-'+palette[(1+i)%4]+' items remain?';
    const ans=one(body+count+' Options: (A) one (B) two (C) three (D) four').out;
    check(ans[1]==='(B)','exclusion');scene.push(ans[1]);
  }
  const files=v=>v.map(examples=>JSON.stringify({examples}));
  const q=strip(...files(blocks)).q,p=predict(q);
  const altered=blocks.map(u=>u.map(o=>({input:o.input,target:'X',source:'unused'})));
  check(digest(p)===digest(predict(strip(...files(altered)).q)),'hidden fields');
  const paired=blocks.map((data,j)=>{
    const lo=j*250,hi=lo+250,panel=score(q.slice(lo,hi),p.items.slice(lo,hi),data.map(o=>label(o.target,j)),j);
    check(panel.passed&&panel.table.typed.correct===250,'paired');
    return methods.map(m=>panel.table[m].correct);
  });
  const ambiguous=one('Objects: a red key, a gray pen, a blue key. What color is the key? Options: (A) red (B) gray (C) blue');
  check(ambiguous.out[2]===null&&ambiguous.out[1]==='(A)','ambiguity');
  return {methods,calls,paired,exclusions:scene.length,strictReject:true};
}
module.exports={test};
if(require.main===module)process.stdout.write(JSON.stringify(test())+'\n');
