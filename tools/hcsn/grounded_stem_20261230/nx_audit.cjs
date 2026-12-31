'use strict';
// Post-score analysis of all six palette conventions, without changing the policy.
const {norm,sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse}=require('./nl_strip.cjs');
const {label}=require('./nl_score.cjs');
const {strip,separate}=require('./nx_blind.cjs');
const {compile,answer,choices}=require('./na_model.cjs');
const receipt=require('./nx_seal.json');
const fit=require('./nx_fit.json');
const colors=['blue','yellow','black'];
const perms=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];
function audit(H,U,N,T){
  check(sha(H)===receipt.meta.sha256&&sha(U)===receipt.prediction,'files');
  const {q}=strip(H),{main,extra}=separate(q,N,T);
  check(digest(main)===receipt.separate.main.digest&&digest(extra)===receipt.separate.extra.digest,'sample');
  const answers=parse(H).map(t=>label(t.label));
  const {items}=JSON.parse(U),policy=choices[fit.f.ids[2]];
  const subsets=[main,extra].map(ids=>{
    const hits=perms.map(()=>0),diff=perms.map(()=>0),groups=new Map();
    const aliases=new Map();
    let conflicts=0,constant=0;
    for(const i of ids){
      const x=compile(q[i]),goal=answers[i];
      const text=norm(q[i].text);
      const code=digest([text,x.boxes.map(g=>JSON.stringify(g.map(o=>JSON.stringify(o)).sort())).sort()]);
      if(!aliases.has(code))aliases.set(code,goal);
      else conflicts+=aliases.get(code)!==goal;
      if(!groups.has(text))groups.set(text,[0,0]);
      groups.get(text)[goal]++;
      const outcomes=perms.map((p,j)=>{
        const boxes=x.boxes.map(g=>g.map(o=>{
          const k=colors.indexOf(o.c);return {...o,c:k<0?o.c:colors[p[k]]};
        }));
        const y=answer({...x,boxes},policy);
        hits[j]+=goal===y;diff[j]+=y!==items[i].out[2];
        return y;
      });
      check(outcomes[0]===items[i].out[2]&&outcomes[4]===items[i].out[6],'orbit');
      constant+=new Set(outcomes).size===1;
    }
    const oracle=[...groups.values()].reduce((s,v)=>s+Math.max(...v),0);
    return {n:ids.length,unique:aliases.size,conflicts,oracle,hits,diff,constant};
  });
  return {colors,perms,subsets};
}
module.exports={audit};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(audit(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
