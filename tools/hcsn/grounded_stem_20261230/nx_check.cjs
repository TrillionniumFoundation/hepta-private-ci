'use strict';
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const {make,generate}=require('./nx_laws.cjs');
const {fit}=require('./nx_fit.cjs');
const {compile,answer,choices}=require('./na_model.cjs');
const {rotate,strip,predict}=require('./nx_blind.cjs');
function verify(){
  const spec=fit(),counts=generate();
  check(spec.histogram===digest(counts.feedback),'histogram');
  const questions=[],ref=make(q=>questions.push(q));
  const shifted=make(null,(text,boxes)=>{
    const x=rotate(compile({text,boxes}));
    return choices.map(c=>answer(x,c));
  });
  check(digest(ref)===digest(shifted),'semantic ambiguity');
  const pred=predict(questions,spec);
  const flips=pred.items.filter(t=>t.out[2]!==t.out[6]).length;
  check(flips>0&&pred.items.every(t=>t.invariant),'permutation effect');
  const raw=v=>JSON.stringify({sentence:'A yellow triangle is present.',identifier:v,label:v,evals:{r:v},
    structured_rep:[[{x_loc:10,y_loc:10,size:20,type:'triangle',color:'Yellow'}],[],[]]});
  check(digest(predict(strip(raw(1)).q,spec))===digest(predict(strip(raw(0)).q,spec)),'projection');
  return {queries:questions.length,states:counts.stats,normal:digest(ref),permuted:digest(shifted),
          flips,choices:spec.f.ids,omissions:spec.omissions,sensitivity:spec.sensitivity};
}
module.exports={verify};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
