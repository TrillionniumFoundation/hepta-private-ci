"use strict";
const {mat}=require("./geometry.cjs");
const {test}=require("./panel.cjs");
function run(a,g,f,other,captured,known){
 const vectors=mat(captured,"e35fdf025290cfeddac953c4029be981f265a31f55bd7a278380846c16c55b2e");
 const ref=mat(known,"e123453fda9d628744f3a27d94f4282d202fb97eed5d3aa70fd2f6d86512ca08");
 const gam=ref("gamma",512,0),beta=ref("beta",512,0);
 const heads=["gate","start"].map(k=>require("./hepta-parity/"+k+".json"));
 const params=require("./hepta-parity/preprocess.json");
 const trial=x=>test(x,a,g,f,other,params,heads);
 const residual=ref("residual",40,512);
 const parent=residual.map(row=>{
    const m=row.reduce((a,b)=>a+b,0)/512;
    const d=Math.sqrt(row.reduce((a,b)=>a+(b-m)**2,0)/512+1e-5);
    return Array.from(row,(x,j)=>Math.fround((x-m)/d*gam[j]+beta[j]));
 });
 const parent40=trial(parent);
 const estimated=["full","milli","centi","literal"].map(mode=>{
   const h=vectors("v_"+mode,312,512).map(t=>Array.from(t,(x,j)=>Math.fround(x*gam[j]+beta[j])));
   return {mode,wiki:trial(h.slice(0,240)),code:trial(h.slice(240)),both:trial(h)};
 });
 return {parent40,estimated};
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const read=s=>Uint8Array.from(fs.readFileSync(s));
 const [,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>read(d+"cache.npz")),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const other=require("./hidden.cjs").readNeg(read(process.argv[3]));
 console.log(JSON.stringify(run(a,g,f,other,read(process.argv[4]),read(process.argv[5])),null,2));
}
