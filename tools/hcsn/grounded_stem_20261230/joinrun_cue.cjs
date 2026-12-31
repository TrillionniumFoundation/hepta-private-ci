"use strict";
// Post-hoc sensitivity on disclosed cases. Candidate counts stay frozen.
function stress(task,sha){
  const labels=task.cases,train=task.train,tests=task.eval;
  const n=tests.length,base=9*n;
  function y(i,rule){return rule[1]==="min"?labels[i][5]>=rule[2]:labels[i][5]<=rule[2]}
  const prefer=new Map();
  for(const i of train){
    const a=labels[i][3],ok=y(i,task.rules[0]);
    if(prefer.has(a)&&prefer.get(a)!==ok)throw Error("not a single shared grade");
    prefer.set(a,ok);
  }
  const all=[];
  for(const rule of task.rules){
    const matches=tests.map(i=>{
      const p=prefer.get(labels[i][3]);
      if(p===undefined)throw Error("unseen region");
      return (rule[1]==="min"?p:!p)===y(i,rule);
    });
    const initial=matches.filter(x=>!x).length, exact=Array.from({length:n+1},()=>new Array(n+1).fill(-1));
    let better=0,equal=0,worse=0;
    function visit(j,flip,unknown,loss){
      if(j===n){
        exact[unknown][flip]=Math.max(exact[unknown][flip],loss);
        if(loss<base)better++;else if(loss===base)equal++;else worse++;return;
      }
      visit(j+1,flip,unknown,loss+(matches[j]?4:16));
      visit(j+1,flip+1,unknown,loss+(matches[j]?16:4));
      visit(j+1,flip,unknown+1,loss+9);
    }
    visit(0,0,0,0);
    let checks=0;
    const safe=[],bounds=[],attenuation=[];
    for(let u=0;u<=n;u++){
      let worst=-1,threshold=-1;
      const band=[];
      for(let f=0;f<=n-u;f++){
        worst=Math.max(worst,exact[u][f]);
        const hi=4*(n-u)+9*u+12*Math.min(n-u,initial+f);
        if(worst!==hi)throw Error("nonsharp bound");
        if(worst<=base)threshold=f;
        const m=n-u,E=Math.min(m,initial+f);
        // Limit the distance to 1/2 to the original 1/6. Use only integer comparisons.
        let p=0,q=1;
        if(0<m-2*E){
          if(3*E<=m){p=1;q=6}
          else {p=m-2*E;q=2*m}
        }
        const term=m*p*p-p*q*(m-2*E);
        if(term>0||36*term>(worst-base)*q*q)throw Error("attenuation");
        if(!u)attenuation.push([p,q,n*q*q+4*term,4*n*q*q]);
        band.push(worst);checks++;
      }
      safe.push(threshold);bounds.push(band);
    }
    if(better+equal+worse!==3**n)throw Error("coverage");
    all.push({policy:rule[0],initial,better,equal,worse,checks,safe,
              full:bounds[0],attenuation,bounds:sha(JSON.stringify(bounds))});
  }
  return {n,base,denominator:36*n,total:3**n*all.length,all};
}
if(typeof module!=="undefined"&&require.main===module){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
  const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
  const raw=fs.readFileSync(path.join(__dirname,"joinrun_reward_tasks.json"),"ascii");
  if(sha(raw)!=="f5de383be9e6535c9b265aa597b02d85b8c94e9ac45be12ec68fac724cc057c5")throw Error("schedule");
  const task=JSON.parse(raw);
  console.log(JSON.stringify(stress(task,sha)));
}
