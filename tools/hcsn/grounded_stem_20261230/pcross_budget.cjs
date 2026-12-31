"use strict";
// Post-hoc diagnostics. Optimize on USPS+A0 only, then transfer the exact same choices.
const check=(x,s)=>{if(!x)throw Error(s)};
function frontier(B,floor,L){
 let dp=new Map([[0n,{hit:0n,cols:[]}]]);
 for(let row of B){
   let more=new Map();
   for(let c of row)if(c.c>0n&&c.c*1000n>=BigInt(floor)*L)for(let [cost,prev] of dp){
     const k=cost+c.raw[1]+c.raw[2],h=prev.hit+c.raw[0];
     if(!more.has(k)||more.get(k).hit<h)more.set(k,{hit:h,cols:[...prev.cols,[c.u,c.w]]});
   }
   dp=new Map();
   let best=-1n;
   for(let k of [...more.keys()].sort((a,b)=>Number(a-b))){
     const z=more.get(k);
     if(z.hit>best){dp.set(k,z);best=z.hit;}
   }
 }
 return dp;
}
function two(v,a){
 const count=(t,k)=>Number(t.bins[k][2][2]),others=(t,k)=>Number(t.bins[k].reduce((s,row)=>s+row[2],0n))-count(t,k);
 const right=count(a,0),wrong=others(a,0);
 check(right>0&&wrong>0&&count(a,1)+others(a,1)===0,'all-or-none audio 2');
 const n=Number(v.totals[2]*a.totals[2]);
 const tiles=[];
 for(let i=0;i<8;i++){
   const good=count(v,i)-(i===7?0:count(v,i+1));
   const bad=others(v,i)-(i===7?0:others(v,i+1));
   tiles.push([good*right,good*wrong+bad*(right+wrong)]);
 }
 let rows=[];
 for(let mask=0;mask<256;mask++){
   let hit=0,err=0;
   tiles.forEach(([h,e],k)=>{if((mask>>k)&1){hit+=h;err+=e;}});
   rows.push({hit,err});
 }
 const lower=[0,10,20,50].map(floor=>Math.min(...rows.filter(x=>x.hit>0&&1000*x.hit>=floor*n).map(x=>x.err)));
 return {n,right,wrong,tiles,any_band_min_conflicts:lower};
}
function run(plan,get,lib){
 const D=lib.source(plan,get),ref=lib.scenario(D.USPS,D.A0),k=1n,b=4n,c=10n;
 const cap=lib.payoff(ref,Array.from({length:10},()=>[4,4]),k,b,c).show.full_pairs.slice(1).reduce((x,y)=>x+y);
 const fit=frontier(ref.B,0,ref.L);
 const col=[...fit].filter(([z])=>z<=BigInt(cap)).at(-1)[1].cols;
 const per=ref.B.map(row=>{
   const items=row.filter(z=>z.c>0n&&10n*(z.raw[1]+z.raw[2])<=BigInt(cap));
   const top=items.reduce((a,b)=>a.raw[0]>=b.raw[0]?a:b);
   return [top.u,top.w];
 });
 const diag={};
 for(let v of ["USPS","UCI"])for(let a of ["A0","A1","GSC"]){
   const scene=lib.scenario(D[v],D[a]);
   let minima=[0,10,20,50].map(floor=>{
     let options=scene.B.map(t=>t.filter(q=>q.c>0n&&1000n*q.c>=BigInt(floor)*scene.L));
     const lower=options.map(t=>t.reduce((x,y)=>x.raw[2]<=y.raw[2]?x:y).raw[2]);
     return {floor,conflict:Number(lower.reduce((x,y)=>x+y)),digit2:Number(lower[2])};
   });
   diag[v+"_"+a]={minima,budget:lib.payoff(scene,col,k,b,c).show,
                   equal_budget:lib.payoff(scene,per,k,b,c).show};
   if(a!=="GSC")diag[v+"_"+a].two=two(D[v],D[a]);
 }
 return {schema:"pcross.budget.v1",cap,frontier_points:fit.size,weights:{budget:col,equal_budget:per},diag};
}
module.exports={frontier,two,run};
if(require.main===module){
 const fs=require("node:fs"),path=require("node:path"),get=n=>JSON.parse(fs.readFileSync(path.join(__dirname,n),"utf8"));
 console.log(JSON.stringify(run(get("pcross_plan.json"),get,require("./pcross.cjs")),null,2));
}
