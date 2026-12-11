"use strict";
// Bounds are exact decimal endpoints with 7 digits after the decimal point.
const bounds=[
  [543387n,543389n,80296753378790n,80296753378810n],
  [624321n,624323n,84387752478180n,84387752478190n],
  [1695962n,1695964n,164675514065070n,164675514065080n]
];
const unit=1n<<256n, factor=10000000n*(unit>>54n);
function floorRatio(x,y){return x>=0n?x/y:-((-x+y-1n)/y);}
function test(G,t,s) {
  const n=G.length;
  const L=G.map((r,i)=>r.map((x,j)=>s*(factor*x-(i===j?t*unit:0n))));
  const R=L.map(r=>r.slice());
  let count=0;
  for(let k=0;k<n;k++){
    const p=L[k][k],q=R[k][k];
    if(q<0n)return {positive:k,negativeAt:k,updates:count};
    if(p<=0n)throw Error("inconclusive");
    for(let i=k+1;i<n;i++)for(let j=k+1;j<=i;j++){
      const a=L[i][k],b=R[i][k],c=L[j][k],d=R[j][k];
      let l=a*c,u=l;
      for(const z of [a*d,b*c,b*d]){
        if(z<l)l=z;
        if(z>u)u=z;
      }
      L[i][j]+=floorRatio(-u,u<0n?q:p);
      R[i][j]-=floorRatio(l,l>=0n?q:p);
      count++;
    }
  }
  return {positive:n,negativeAt:null,updates:count};
}
function solve(h){
  const scaled=h.map(r=>r.map(x=>BigInt(x*2**27)));
  const blocks=[0,256].map(k=>{
    const X=scaled.map(r=>r.slice(k,k+256));
    return X.map((r,i)=>X.slice(0,i+1).map(v=>v.reduce((s,x,j)=>s+x*r[j],0n)));
  });
  blocks.push(blocks[0].map((r,i)=>r.map((x,j)=>x+blocks[1][i][j])));
  return blocks.map((G,k)=>{
     const vals=bounds[k];
     const results=vals.map((v,i)=>test(G,v,i<2?1n:-1n));
     if(h.length!==85||results.some((r,i)=>r.positive!==[85,84,84,85][i]))throw Error("interval");
     const endpoints=vals.map(t=>Number(t)/1e7);
     const conditionUpper=Math.sqrt(endpoints[3]/endpoints[0]);
     const bound=conditionUpper*Math.sqrt(61)*2**-24+Math.sqrt((k===2?512:256)*endpoints[3])*2**-150;
     return {endpoints,results,diagnosticConditionUpper:conditionUpper,diagnosticF32RouterErrorUpper:bound};
  });
}
module.exports=solve;
if(require.main===module){
  const {readFileSync:read}=require("fs"),root=process.argv[2]+"/";
  const p=["data/","generalization/data/"].map(d=>root+d);
  const a=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(read(d+"cache.npz"))),...p.map(d=>read(d+"acquisition.json","utf8")));
  console.log(JSON.stringify(solve(a[1].h),null,2));
}
