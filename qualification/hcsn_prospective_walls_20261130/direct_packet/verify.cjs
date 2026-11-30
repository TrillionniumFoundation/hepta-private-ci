const {receiver,random}=require("../bit_channel/study.cjs");
const {risk,headSolve,probabilities,differences,tables}=require("./fit.cjs");
const rand=random(11983), k=3;
const f=receiver("physical"), weights=Float64Array.from([.4,-.2,.13]);
const data=Array.from({length:14},(_,i)=>({x:Array.from({length:6},()=>[rand()-.5,rand()-.5]),y:i%k}));
const optimum=headSolve(data,weights,f,k), head=optimum.map(r=>r.map(v=>v+(rand()-.5)*.07));
const g=risk(data,weights,f,head,k,true);
let gradError=0, optResidual=0, interventionError=0;
function central(array,index,value) {
  const h=1e-5, orig=array[index];
  array[index]=orig+h;const plus=value();array[index]=orig-h;const minus=value();
  array[index]=orig;return (plus-minus)/(2*h);
}
const value=()=>risk(data,weights,f,head,k).obj;
for(let i=0;i<weights.length;i++) gradError=Math.max(gradError,Math.abs(central(weights,i,value)-g.g[i]));
for(let i=0;i<head.length;i++)for(let j=0;j<k;j++)gradError=Math.max(gradError,Math.abs(central(head[i],j,value)-g.gh[i][j]));
const og=risk(data,weights,f,optimum,k,true);
for(const row of og.gh)for(const v of row)optResidual=Math.max(optResidual,Math.abs(v));
const tab=tables(f,head,k);
for(const s of data) {
  const {q}=probabilities(s.x,weights), effects=differences(q,tab.sq[s.y]);
  for(let t=0;t<6;t++){
    let diff=0;
    for(let w=0;w<64;w++)if(!(w&(1<<t))){
      let p=1;
      for(let j=0;j<6;j++)if(j!==t)p*=(w&(1<<j))?q[j]:1-q[j];
      diff+=p*(tab.sq[s.y][w|(1<<t)]-tab.sq[s.y][w]);
    }
    interventionError=Math.max(interventionError,Math.abs(diff-effects[t]));
  }
}
if(gradError>1e-7||optResidual>1e-9||interventionError>1e-12)throw Error("validation failed");
console.log(JSON.stringify({gradError,optResidual,interventionError}));
