'use strict';
function lower(bank,d,count){
 function run(k,v,bit,[B,A],noise){
  const clip=x=>Math.max(0,Math.min(255,x));
  for(let t=0;t<5;t++){
   const [u,r,w,x,y]=(t===0&&v?bank.pulse:bank.cold)[Number(k===t&&bit)];
   B=clip(Math.floor((u*B+r*A+127)/255)+w+noise[t][0]);
   A=clip(Math.floor((x*A+127)/255)+y+noise[t][1]);
  }
  return [B,A];
 }
 const fill=(b,a)=>Array.from({length:5},()=>[b,a]);
 const startVersions=d===4?[0,1]:[0];
 const shared=[];
 for(let k=0;k<count;k++){
  let p=bank.start;
  for(let v of startVersions)p=run(k,v,1,p,fill(-d,-d));
  const zero=fill(-d,-d),one=fill(-d,-d);
  const val0=()=>run(k,0,0,p,zero),val1=()=>run(k,0,1,p,one);
  const aim=val0()[1];
  for(let i=0;i<5;i++)while(one[i][1]<d&&val1()[1]<aim)one[i][1]++;
  const goal=Math.max(val0()[0],val1()[0]);
  for(let i=0;i<5;i++){
   while(one[i][0]<d && val1()[0]<goal)one[i][0]++;
   while(zero[i][0]<d && val0()[0]<goal)zero[i][0]++;
  }
  if(val0().join()!==val1().join())throw Error('no collision '+[d,k,p,val0(),val1()].join());
  shared.push({k,p,zero,one,end:val0()});
 }
 return {d,startVersions,preBit:1,preNoise:-d,version:0,shared};
}
function upper(bank,d){
 const step=(A,t,q,v,n)=>{
  const [, , ,x,y]=(t===0&&v?bank.pulse:bank.cold)[q];
  return Math.max(0,Math.min(255,Math.floor((x*A+127)/255)+y+n));
 };
 const result=[];
 for(let k=0;k<4;k++){
  function run(a,v,bit,n,steps=5){
   for(let t=0;t<steps;t++)a=step(a,t,Number(bit&&k===t),v,n);
   return a
  }
  let lo=bank.start[1],last;
  do{last=lo;lo=Math.min(lo,run(lo,0,1,-d),run(lo,1,1,-d))}while(last!==lo);
  let earlier=1000,end=1000;
  for(let v of [0,1]){
   const min=run(lo,v,0,-d,k);
   for(let a=min;a<=255;a++)earlier=Math.min(earlier,step(a,k,0,v,-d)-step(a,k,1,v,d));
   for(let a=lo;a<=255;a++)end=Math.min(end,run(a,v,0,-d)-run(a,v,1,d));
  }
  result.push({k,lo,earlier,end});
 }
 return result;
}
function alias(bank) {
  const clip=n=>Math.max(0,Math.min(255,n));
  function step(v,bit,t,[B,A],db,da) {
    const [u,r,w,x,y]=(t===0&&v?bank.pulse:bank.cold)[Number(bit&&t===0)];
    return [clip(Math.floor((u*B+r*A+127)/255)+w+db),clip(Math.floor((x*A+127)/255)+y+da)];
  }
  let p=bank.start;
  for(let i=0;i<3;i++)for(let t=0;t<5;t++)p=step(1,1,t,p,-25,-25);
  let a=step(0,0,0,p,15,-25), b=step(0,1,0,p,-25,25);
  if(p.join()!=='0,120'||a.join()!=='31,126'||b.join()!==a.join())throw Error('alias');
  return {past:p,same:a};
}
function certificate(bank) {
  let frontier=[],witnesses=[];
  for(const [d,groups]of [[3,0],[5,1],[7,2],[10,3],[24,4]]){
    const rows=upper(bank,d);
    if(rows.some(x=>(x.k<groups?x.earlier:x.end)<=0))throw Error('not separated');
    frontier.push({d,bits:groups*10,rows});
  }
  for(const [d,n]of [[4,1],[6,2],[8,3],[11,4]])witnesses.push(lower(bank,d,n));
  return {frontier,witnesses,alias25:alias(bank)};
}
if(typeof module!=='undefined'&&require.main===module){
  const data=require('node:fs').readFileSync(process.argv[2]);
  const h=require('node:crypto').createHash('sha256').update(data).digest('hex');
  if(h!=='73c35fb6a7ac1b566820e04e4a52e4b57f55552d1cf7d90b02e147e51d07c949')throw Error('bank');
  console.log(JSON.stringify(certificate(JSON.parse(data))));
}
