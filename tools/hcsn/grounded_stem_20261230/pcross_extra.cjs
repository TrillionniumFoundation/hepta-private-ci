"use strict";
// Optional fresh speaker-side second word. No derivation from the machine's first answer.
const D=Array.from({length:10},(_,i)=>i),K=D.slice(0,8),min=(x,y)=>x<y?x:y;
const plus=x=>x>0n?x:0n;
const ratio=(n,d)=>Number(n)/Number(d);
function challenge(plan,lib,weights,x,y,z,shift=5){
 const p=lib.proposal(plan,weights,x,y);
 if(p<0)return -1;
 if(!Array.isArray(z)||z.length!==3||!z.every(Number.isInteger)||z[0]<-1||z[0]>9||
    z[1]<0||z[1]>1||z[2]<0||z[2]>1000)throw Error("proof input");
 const h=weights[p][2];
 return K.includes(h)&&z[0]===(p+shift)%10&&(h===0||(z[1]&&z[2]>=plan.audio[h]))?p:-1;
}
function component(v,a,d,u,w,h,shift,receive=shift){
 const L=a.scale,all=v.totals[d]*a.totals[d]*L;
 let good=0n,wrong=0n,conflict=0n,minGood=0n,maxWrong=0n,maxConflict=0n;
 for(let i of D){
   const counts=v.bins[u][i][d];
   for(let j of D){
     const second=(j+shift)%10;
     const q=a.bins[w][j][d],r=a.bins[h][second][(d+receive)%10],n=a.totals[second];
     const p=counts*q*r*(L/n);
     // Image random and independent of both sounds. Coupling of the two sounds is arbitrary.
     const f=q*L,g=r*a.totals[j]*(L/n);
     const upper=counts*min(f,g),lower=counts*plus(f+g-a.totals[j]*L);
     if(i!==j){conflict+=p;maxConflict+=upper;}
     else if(i===d){good+=p;minGood+=lower;}
     else {wrong+=p;maxWrong+=upper;}
   }
 }
 return {all,good,wrong,conflict,minGood,maxWrong,maxConflict,choice:[u,w,h]};
}
function trim(candidates){
 let keep=new Map(),top=-1n;
 for(const [e,t] of [...candidates].sort((x,y)=>Number(x[0]-y[0]))){
   if(t.hit>top){keep.set(e,t);top=t.hit;}
 }
 return keep;
}
function fit(v,a,shift,cap,floor){
 const limit=BigInt(cap)*a.scale;
 let dp=new Map([[0n,{hit:0n,cols:[]}]]);
 for(let d of D){
   let all=new Map();
   for(let i of K)for(let j of K)for(let k of K){
     let c=component(v,a,d,i,j,k,shift),err=c.wrong+c.conflict;
     if(!c.good||1000n*c.good<BigInt(floor)*c.all||err>limit)continue;
     if(!all.has(err)||c.good>all.get(err).hit)all.set(err,{hit:c.good,choice:c.choice});
   }
   let more=new Map();
   for(let [z,t] of trim(all))for(let [u,r] of dp){
     const err=z+u,hit=t.hit+r.hit;
     if(err>limit)continue;
     if(!more.has(err)||more.get(err).hit<hit)more.set(err,{hit,cols:[...r.cols,t.choice]});
   }
   dp=trim(more);
 }
 return [...dp.values()].at(-1)?.cols||null;
}
function measure(v,a,weights,shift,receive=shift){
 const c=weights.map(([i,j,k],d)=>component(v,a,d,i,j,k,shift,receive));
 const sum=name=>c.reduce((s,z)=>s+z[name],0n);
 return {normalized:["good","wrong","conflict"].map(n=>ratio(sum(n),a.scale)),
   mixed_witness_bounds:["minGood","maxWrong","maxConflict"].map(n=>ratio(sum(n),a.scale)),
   supported:c.filter(t=>t.good).length,worst_supported:c.filter(t=>t.minGood).length,
   floor:Math.min(...c.map(t=>ratio(t.good,t.all)))};
}
function run(plan,get,lib){
 const s=lib.source(plan,get),cap=983,floor=20;
 const weights=fit(s.USPS,s.A0,5,cap,floor);
 const repeat=fit(s.USPS,s.A0,0,cap,floor);
 if(!weights)throw Error("no feasible cross-check plan");
 const panels={};
 for(let v of ["USPS","UCI"])for(let a of ["A0","A1","GSC"]){
   panels[v+"_"+a]={shift5:measure(s[v],s[a],weights,5),wrong_key:measure(s[v],s[a],weights,5,4),
                    repeat:repeat?measure(s[v],s[a],repeat,0):null};
 }
 return {schema:"pcross.extra.v1",cap,floor,weights,repeat,panels};
}
module.exports={component,fit,challenge,measure,run};
if(require.main===module){
 const fs=require("node:fs"),path=require("node:path"),get=n=>JSON.parse(fs.readFileSync(path.join(__dirname,n),"utf8"));
 console.log(JSON.stringify(run(get("pcross_plan.json"),get,require("./pcross.cjs")),null,2));
}
