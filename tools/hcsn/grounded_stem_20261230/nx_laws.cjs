'use strict';
// Synthetic scene laws. No task files or per-row reference answers.
const {compile,answer,choices}=require('./na_model.cjs');
const {aggregate}=require('./nh_feedback.cjs');
const {check}=require('./sv_form.cjs');
const colors=['blue','yellow','black'],forms=['circle','square','triangle'];
const singles=[
  (c,t)=>'There is a '+c+' '+t+'.',
  (c,t)=>'At least one '+c+' '+t+' is present.',
  (c,t)=>'A box contains a '+c+' '+t+'.'
];
const groups=[
  c=>'There is a '+c+' tower.',
  c=>'There is a '+c+' stack.',
  c=>'A '+c+' column is present.'
];
const combo=n=>n?combo(n-1).flatMap(xs=>colors.map(c=>xs.concat(c))):[[]];
const scene=(cs,t='square')=>[cs.map((c,i)=>[30,80-20*i,t,c,20]),[],[]];
const reads=(text,boxes)=>{
  const x=compile({text,boxes});return choices.map(c=>answer(x,c));
};
function make(onQuery=null,forward=reads){
  const bins={A:[],B:[]};
  let calls=0;
  const infer=(t,b)=>{if(onQuery)onQuery({text:t,boxes:b});calls++;return forward(t,b)};
  function constraint(batch,key,className,answers){
    const pass=xs=>{
      if(className!=='uniform')return xs.reduce((a,b)=>a+b,0)===1;
      check(xs.length===9,'channels');
      const left=xs.slice(0,3),right=xs.slice(3,6),whole=xs.slice(6);
      return whole.every((x,k)=>x===Number(left[k]&&right[k]));
    };
    function permute(xs){
      if(className==='single')return xs.slice(3).concat(xs.slice(0,3));
      if(className==='rank')return xs.slice(1).concat(xs[0]);
      return xs.map((_,i)=>xs[i-i%3+(i+1)%3]);
    }
    const hit=choices.map((_,j)=>{
      const column=answers.map(a=>a[j]),h=pass(column);
      check(h===pass(permute(column)),'permutation');
      return h;
    });
    const zero=pass(answers.map(()=>0)),one=pass(answers.map(()=>1));
    bins[batch].push({key,className,hit,zero,one});
  }
  for(const [i,sentence] of singles.entries())for(const c of colors)for(const t of forms){
    const boxes=scene([c],t);
    const set=colors.flatMap(color=>forms.map(type=>infer(sentence(color,type),boxes)));
    constraint('A','single'+i,'single',set);
  }
  for(let n=2;n<=4;n++)for(const edge of ['top','bottom'])for(const cs of combo(n)){
    const boxes=scene(cs);
    const set=colors.map(c=>infer('A tower containing '+n+' objects has a '+c+' square at the '+edge+'.',boxes));
    constraint('B','rank'+edge+n,'rank',set);
  }
  for(const [i,sentence] of groups.entries())for(const cs of combo(2)){
    const set=[[cs[0]],[cs[1]],cs].flatMap(xs=>colors.map(c=>infer(sentence(c),scene(xs))));
    constraint('B','uniform'+i,'uniform',set);
  }
  return {bins,calls};
}
function table(rows){
  return [0,4].map(old=>choices.map((_,id)=>aggregate(rows,old,id)));
}
function generate(){
  const {bins:{A,B},calls}=make();
  const stats={};
  for(const name of ['single','rank','uniform']){
    const rows=A.concat(B).filter(r=>r.className===name);
    stats[name]={n:rows.length,groups:new Set(rows.map(t=>t.key)).size,
       pass:choices.map((_,j)=>rows.filter(t=>t.hit[j]).length),
       constant0:rows.filter(t=>t.zero).length,constant1:rows.filter(t=>t.one).length};
  }
  return {feedback:{A:table(A),B:table(B)},size:{A:A.length,B:B.length},stats,calls};
}
module.exports={make,table,generate};
if(require.main===module)process.stdout.write(JSON.stringify(generate())+'\n');
