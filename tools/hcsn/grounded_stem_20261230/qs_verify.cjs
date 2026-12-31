'use strict';
// Check the primal and dual evidence without calling the solver or the table.
const {check}=require('./sv_form.cjs');
const E=[[1,1,1,1],[0,0,1,1],[0,1,0,1],[0,0,0,1]];
const I=[0,1,2,3];
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function meaning(k){
  check(Number.isInteger(k)&&0<=k&&k<12,'code');
  return I.map(i=>{
    const a=!!(i&2),b=!!(i&1);
    return Number([true,a,b,a&&b,a||b,a&&!b,!a&&!b,!a,!b,!a&&b,a!==b,a===b][k]);
  });
}
function verify(y,k,z){
  check(Array.isArray(y)&&y.length===4&&y.every(x=>x===null||
    Number.isSafeInteger(x)&&x>=0&&x<=1e12),'input');
  const q=meaning(k),rows=I.filter(i=>y[i]!==null),b=rows.map(i=>y[i]);
  check(Array.isArray(z.coef)&&z.coef.length===4&&q.every((v,j)=>v===z.coef[j]),'semantics');
  const primal=x=>Array.isArray(x)&&x.length===4&&x.every(v=>Number.isSafeInteger(v)&&v>=0&&v<=4e12+1)
    &&rows.every(i=>dot(E[i],x)===y[i]);
  function dual(d){
    check(Array.isArray(d)&&d.length===b.length&&d.every(v=>Number.isInteger(v)&&Math.abs(v)<=4),'dual');
    return I.map(j=>dot(d,rows.map(i=>E[i][j])));
  }
  if(z.status==='conflict'){
    check(dual(z.dual).every(t=>t>=0)&&dot(z.dual,b)<0,'Farkas');
    return true;
  }
  const bound=(w,s)=>{
    check(primal(w.x)&&dot(q,w.x)===w.v,'primal');
    check(dual(w.dual).every((v,i)=>s*(v-q[i])>=0)&&dot(w.dual,b)===w.v,'optimality');
  };
  bound(z.low,-1);
  if(z.status==='unbounded'){
    const j=z.free;
    check(I.includes(j)&&q[j]===1&&rows.every(i=>E[i][j]===0),'ray');
    check(primal(z.second)&&I.every(i=>z.second[i]===z.low.x[i]+Number(i===j)),'second');
  }else{
    bound(z.high,1);
    check(z.status===(z.low.v===z.high.v?'unique':'ambiguous')&&z.low.v<=z.high.v,'interval');
  }
  return true;
}
module.exports={verify,meaning};
