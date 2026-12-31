'use strict';
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const {infer}=require('./ss_model.cjs');
const {selector,motor}=require('./sg_model.cjs');
function verify(){
  const proof=[];
  const counts={ok:0,tie:0,noComparison:0,missing:0};
  const effects={rank:0,local:0};
  for(let n=0;n<81;n++)for(const small of [true,false]){
    const sizes=[1,2,3,4].flatMap((x,i)=>Array(Math.floor(n/3**i)%3).fill(x));
    const items=sizes.map((size,i)=>({x:i%4,y:i>>2,type:'circle',color:'red',size}));
    items.push({x:1,y:2,type:'square',color:'red',size:4},{x:2,y:2,type:'circle',color:'blue',size:1});
    const q={cmd:'walk to a '+(small?'small':'big')+' red circle',grid:4,at:[3,3,0],items};
    const a=infer(q),direct=infer(q,selector,motor,'direct');
    check(JSON.stringify(a)===JSON.stringify(direct),'minmax');
    const edge=small?Math.min(...sizes):Math.max(...sizes);
    const candidates=sizes.flatMap((s,j)=>s===edge?[j]:[]);
    const result=!sizes.length?'missing':new Set(sizes).size===1?'no comparison':
                 candidates.length>1?'ambiguous':'done';
    const i=result==='done'?candidates[0]:-1;
    check(a.reason===result&&(!a.target?i===-1:i===a.target[0]+4*a.target[1]),'index');
    proof.push(i);
    counts[{done:'ok',missing:'missing','no comparison':'noComparison',ambiguous:'tie'}[result]]++;
    if(i>=0){
      const t=selector.map(r=>r.slice());t[7][15]=3;
      const b=infer(q,t,motor);
      effects.rank+=b.target===null;
      const c=motor.map(r=>r.slice());c[5].fill(4);
      const bad=infer(q,selector,c);
      effects.local+=bad.reason==='ambiguous';
    }
  }
  check(effects.rank===counts.ok&&effects.local===counts.ok,'mutation sensitivity');
  return {n:proof.length,indices:digest(proof),counts,effects};
}
module.exports={verify};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
