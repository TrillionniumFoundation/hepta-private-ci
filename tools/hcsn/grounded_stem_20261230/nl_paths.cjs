'use strict';
// A changed output requires a first changed local answer along the original execution.
const {methods,make}=require('./nl_model.cjs');
const {check}=require('./sv_form.cjs');
const {sha}=require('./gsm_edit.cjs');
const seal=require('./nl_seal.json');
function audit(raw){
  check(sha(raw)===seal.prediction,'prediction');
  const {items}=JSON.parse(raw);
  check(items.length===seal.n,'size');
  const names=['prior','lex','zero','noExist','noExclude','noSide','noExtreme'];
  const values=names.map(k=>{
    const f=make(k);
    return Array.from({length:16},(_,i)=>Number(f(i>>2,!!(i&2),!!(i&1))));
  });
  const evidence={};
  for(let j=1;j<names.length;j++){
    const name=names[j],at=methods.indexOf(name);
    const diff=[];
    for(let i=0;i<16;i++)if(values[j][i]!==values[0][i])diff.push(i);
    let exposed=0,effective=0,trials=0;
    for(const {out,u} of items){
      for(let r=0;r<4;r++){
        let total=0;
        for(let i=4*r;i<4*r+4;i++)total+=u[i]*values[0][i];
        check(total===u[16+r],'histogram');
      }
      const n=diff.reduce((s,i)=>s+u[i],0);
      const altered=out[at]!==out[0];
      check(!altered||n>0,'counterfactual path');
      trials+=n;exposed+=n>0;effective+=altered;
    }
    evidence[name]={diff,trials,exposed,effective};
  }
  const pattern=Array(16).fill(0),interaction=[0,0,0,0];
  for(const {out} of items){
    const mask=out.slice(7,11).reduce((v,z,r)=>v+(Number(z!==out[0])<<r),0);
    pattern[mask]++;
    interaction[2*Number(mask>0)+Number(out[3]!==out[0])]++;
  }
  return {evidence,pattern,interaction};
}
module.exports={audit};
if(require.main===module){
  process.stdout.write(JSON.stringify(audit(require('node:fs').readFileSync(process.argv[2],'utf8')))+'\n');
}
