"use strict";
const {V,need}=require("./token_fit.cjs");
function sameObjective(m,cfg){
  const u=m.get(""), {mass,lambda}=cfg;
  const base=y=>((u.t.get(y)||0)+mass/V)/(u.N+mass);
  const list=[];
  let terms=0,weight=0;
  for(const [x,h] of m){
    if(!x.length||x.includes(","))continue;
    const y=Array.from(h.t.keys()),a=lambda*y.length,z=h.N+a;
    const b=y.map(base),priorRest=1-b.reduce((s,t)=>s+t,0);
    const pStar=b.map((x,i)=>(h.t.get(y[i])+a*x)/z);
    const direct=b.map((x,i)=>Math.log1p(h.t.get(y[i])/(a*x)));
    need(priorRest>0,"support");
    list.push({z,b,priorRest,pStar,rest:a*priorRest/z,direct,w:b.map(()=>0)});
    weight+=z;
    terms+=b.length;
  }
  function compare(useDirect,step){
    let gap=0,maxProbError=0;
    for(const {z,b,priorRest,pStar,rest,direct,w} of list){
      const logits=useDirect?direct:w;
      const p=b.map((x,i)=>x*Math.exp(logits[i]));
      const den=p.reduce((s,x)=>s+x,priorRest);
      let kl=rest*Math.log(rest*den/priorRest);
      maxProbError=Math.max(maxProbError,Math.abs(priorRest/den-rest));
      for(let j=0;j<p.length;j++){
        const v=p[j]/den,r=pStar[j];
        kl+=r*Math.log(r/v);
        maxProbError=Math.max(maxProbError,Math.abs(v-r));
        if(step)w[j]+=step*(r-v);
      }
      gap+=z*kl;
    }
    return {weightedExcessCE:gap/weight,maxProbError};
  }
  const direct=compare(true,0),gd={};
  need(direct.maxProbError<2e-13,"direct");
  for(let t=0;t<=512;t++){
    const r=compare(false,t===512?0:2);
    if([0,1,8,32,128,512].includes(t))gd[t]=r;
  }
  return {contexts:list.length,sparseTerms:terms,weight,direct,gd,step:2};
}
module.exports=sameObjective;
