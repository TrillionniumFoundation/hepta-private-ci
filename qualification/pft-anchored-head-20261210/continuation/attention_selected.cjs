"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,err}=require("./geometry.cjs");
// Thin QR by reflections. Apply the transformations in reverse order to the trailing
// identity vectors, retaining a basis for the orthogonal complement, even for N = p+1.
function factors(A){
 const p=A[0].length,n=A.length;
 if(n<=p)throw Error("insufficient states");
 const columns=transpose(A),Q=[];
 for(let j=0;j<p;j++){
   const x=columns[j].slice();x.fill(0,0,j);
   const norm=Math.sqrt(dot(x,x));
   x[j]+=Math.sign(x[j]||1)*norm;
   const len=Math.sqrt(dot(x,x));if(!(len>1e-14))throw Error("rank");
   for(let k=j;k<n;k++)x[k]/=len;
   Q.push(x);
   for(let k=j;k<p;k++)reflect(columns[k],x,j);
 }
 function reflect(z,x,j){const f=2*dot(z,x);for(let i=j;i<n;i++)z[i]-=f*x[i];}
 function Qt(x){const z=x.slice();for(let j=0;j<p;j++)reflect(z,Q[j],j);return z;}
 const L=seq(n-p).map(i=>{
    const e=vec(n);e[p+i]=1;
    for(let j=p-1;j>=0;j--)reflect(e,Q[j],j);
    return e;
 });
 const solve=x=>{
    const z=Qt(x).slice(0,p);
    for(let i=p-1;i>=0;i--){
      z[i]/=columns[i][i];
      for(let j=0;j<i;j++)z[j]-=columns[i][j]*z[i];
    }
    return z;
 };
 return {solve,L};
}
function direct(A,C,V){
 const n=A.length,{solve,L}=factors(A),basis=transpose(L);
 const U=V.map(row=>{const z=Math.sqrt(dot(row,row));return row.map(x=>x/z)});
 const G=seq(n).map(i=>Float64Array.from(seq(n),j=>dot(basis[i],basis[j])*dot(U[i],U[j])));
 const PC=transpose(transpose(C).map(row=>mv(basis,mv(L,row))));
 const rhs=Float64Array.from(U,(u,i)=>dot(u,PC[i]));
 const s=ls(G)(rhs);
 const rhsField=transpose(U.map((r,i)=>r.map((x,k)=>s[i]*x-C[i][k])));
 const W=transpose(rhsField.map(solve));
 const residual=minus(mv(G,s),rhs);
 return {W,summary:{n,minScale:Math.min(...s),positive:s.filter(x=>x>0).length,
   equation:Math.sqrt(dot(residual,residual)/dot(rhs,rhs)),minProjectedCoordinate:Math.sqrt(Math.min(...basis.map(b=>dot(b,b))))}};
}
function reduceRows(A,ids,policy){
  const {L}=factors(ids.map(i=>A[i])),bases=transpose(L);
  const P=bases.map(x=>Float64Array.from(bases,y=>dot(x,y)));
  let live=seq(ids.length);
  const snapshots={160:ids.slice()};
  while(live.length>129){
    let best=-Infinity,q=-1;
    for(const i of live){
       const x=P[i][i];if(!(x>1e-13))continue;
       let s=x;
       if(policy==="balance"&&live.length<=139){
         let risk=0;
         for(const j of live)if(j!==i)risk+=1/Math.max(1e-30,P[j][j]-P[i][j]**2/x);
         s=x/risk;
       }
       if(s>best){best=s;q=i;}
    }
    if(q<0)throw Error("no pivot");
    live=live.filter(i=>i!==q);
    const p=P[q][q];
    for(const i of live)for(const j of live)P[i][j]-=P[i][q]*P[j][q]/p;
    snapshots[live.length]=live.map(i=>ids[i]);
  }
  return snapshots;
}
function run(bytes,shards){
 const data=mat(bytes,"e35fdf025290cfeddac953c4029be981f265a31f55bd7a278380846c16c55b2e");
 const A=data("A",312,128),R=data("R",312,512),full=data("v_full",312,512);
 const C=R.map(helmert);
 const panels=["full","milli","centi","literal"];
 const order=seq(2).map(k=>seq(312).filter(i=>Math.floor(i/6)%2===k).slice(0,80));
 const ids=order.flat().sort((a,b)=>a-b);
 const ref=["8247c62872683688dae2c3aa8d1b5ce70c426a4849c88117cbf9047ea5d4ce5e","6db3c0edce119493c2ea82be9d1e1f3af37e9d18e18dafaad5d3bd9bc4bb1a73"];
 const checks=shards.map((b,k)=>{
    const m=mat(b,ref[k]);let verified=0;
    for(const [x,Y] of [["A",A],["R",R],["v",full]]){
      const block=m(x,80,Y[0].length);
      order[k].forEach((i,j)=>{if(!block[j].every((v,l)=>Object.is(v,Y[i][l])))throw Error("alignment");verified++});
    }
    return verified;
 });
 const fits=[];
 for(const policy of ["volume","balance"]){
    const sets=reduceRows(A,ids,policy);
    const V=full.map(helmert);
    for(let n of [129,130,131,132,133,134,135,136,138,140,144,152]){
       if(n>=139&&policy==="balance")continue;
       const subset=z=>sets[n].map(i=>z[i]);
       fits.push({...direct(subset(A),subset(C),subset(V)),mode:policy,used:sets[n]});
    }
 }
 const original=transpose(data("original",512,128)).map(helmert);
 const Y=transpose(original);
 const gold=A.slice(168).map(x=>mv(Y,x));
 const results=fits.map(({W,summary,mode,used})=>{
    const H=transpose(W);
    const pred=A.slice(168).map(x=>mv(H,x));
    return {mode,used,...summary,relativeField:err(W,original),unseenWikiChange:err(pred.slice(0,72),gold.slice(0,72)),
       unseenCodeChange:err(pred.slice(72),gold.slice(72))};
 });
 return {results,checks,trainingMax:Math.max(...ids),evalFirst:168,actualNewModelCalls:0,physicalTransfers:0};
}
module.exports={factors,direct,run};
if(require.main===module){
 const read=k=>Uint8Array.from(require("fs").readFileSync(process.argv[2]+"/"+k+".npz"));
 console.log(JSON.stringify(run(read("captured"),[read("physical/owner0"),read("physical/owner1")]),null,2));
}
