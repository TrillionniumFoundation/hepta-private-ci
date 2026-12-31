'use strict';
const {weights,operators}=require('./qs_membership.json');
const {check,good}=require('./sv_form.cjs');
const rows=[[1,1,1,1],[0,0,1,1],[0,1,0,1],[0,0,0,1]];
const ids=[0,1,2,3];
const asSet=t=>ids.filter(i=>(t>>i)&1);
const mask=Array.from({length:16},(_,i)=>asSet(i));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function det(A){
  if(!A.length)return 1;
  return A[0].reduce((s,v,j)=>s+(j%2?-1:1)*v*det(A.slice(1).map(x=>x.filter((_,k)=>j!==k))),0);
}
function index(){
  const bases=[];
  let minors=0,nonzero=0;
  for(const R of mask){
    const list=[];
    for(const C of mask.filter(k=>k.length===R.length)){
      const M=R.map(r=>C.map(c=>rows[r][c])),d=det(M);
      check(Math.abs(d)<=1,'integer basis');minors++;
      if(!d)continue;
      nonzero++;
      const inverse=C.map((_,j)=>R.map((_,i)=>det(M.map((row,k)=>row.map((v,h)=>
        h===j?Number(k===i):v)))/d));
      list.push({C,inverse});
    }
    bases.push(list);
  }
  return {bases,minors,nonzero};
}
const inventory=index();
function coefficients(op,w=weights){
  check(Number.isInteger(op)&&op>=0&&op<operators.length&&good(w),'query');
  const r=4+(op>>2),s=w[op&3][0];
  const k=ids.map(j=>w[r][w[j][s]]);
  check(k.every(x=>x===0||x===1),'membership');
  return k;
}
function farkas(R,b){
  for(let i=0;i<3**R.length;i++){
    const dual=R.map((_,j)=>Math.floor(i/3**j)%3-1);
    if(dot(dual,b)>=0)continue;
    if(ids.every(k=>dot(dual,R.map(j=>rows[j][k]))>=0))return dual;
  }
  throw Error('no impossibility certificate');
}
function solve(y,op,w=weights){
  check(Array.isArray(y)&&y.length===4&&y.every(v=>v===null||
    Number.isSafeInteger(v)&&0<=v&&v<=1e12),'bounds');
  const which=y.reduce((s,n,i)=>n===null?s:s|(1<<i),0);
  const R=mask[which],b=R.map(i=>y[i]),coef=coefficients(op,w);
  const ok=x=>x.every(t=>Number.isSafeInteger(t)&&t>=0)&&R.every(i=>dot(rows[i],x)===y[i]);
  let low=null,high=null,seen=0;
  for(const {C,inverse} of inventory.bases[which]){
    const x=[0,0,0,0];
    C.forEach((c,j)=>x[c]=dot(inverse[j],b));
    if(!ok(x))continue;
    const v=dot(coef,x);seen++;
    const dual=R.map((_,j)=>C.reduce((s,k,h)=>s+coef[k]*inverse[h][j],0));
    check(dot(dual,b)===v,'basis value');
    const d=ids.map(k=>dot(dual,R.map(i=>rows[i][k]))-coef[k]);
    if(d.every(z=>z<=0))low={v,x,dual};
    if(d.every(z=>z>=0))high={v,x,dual};
  }
  if(!seen)return {status:'conflict',coef,dual:farkas(R,b)};
  check(!!low,'minimum dual');
  const free=ids.find(j=>coef[j]&&R.every(i=>!rows[i][j]));
  if(free!==undefined){
    const second=low.x.slice();second[free]++;
    check(ok(second)&&dot(coef,second)>low.v,'open ray');
    return {status:'unbounded',coef,low,free,second};
  }
  check(!!high,'maximum dual');
  return {status:low.v===high.v?'unique':'ambiguous',coef,low,high};
}
module.exports={solve,coefficients,inventory,rows,dot};
