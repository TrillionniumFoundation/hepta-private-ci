"use strict";
// Worst whole-path regret for margin m. Only y is changed. Baseline masses need not be normalized.
function trace(rows,m){
  let d=0,extra=[],increments=[];
  for(let j=rows.length-1;j>=0;j--){
    const {y,c,z}=rows[j];
    const margin=Math.max(0,Math.exp(m)*c-y);
    const repair=Math.max(margin,y*d);
    increments.unshift(margin/z);
    extra.unshift({marginOnlyLogit:Math.log1p(margin/y),optimalLogit:Math.log1p(repair/y)});
    d=repair/z;
  }
  return {path:Math.log1p(d),positive:Math.log1p(Math.max(...increments)),sum:increments.reduce((s,x)=>s+Math.log1p(x),0),extra};
}
function pathTable(g,meta,m=1){
  let k=0;
  const rows=g.L.map((v,i)=>{
    const t=Math.max(...v,g.out[i]);
    const e=v.map(x=>Math.exp(x-t)),o=Math.exp(g.out[i]-t);
    const u=e.reduce((s,x)=>s+x,0);
    const y=e[g.Y[i]], c=Math.max(o,...e.filter((_,j)=>j!==g.Y[i]));
    return {y,c,zLow:u+o,zHigh:u+(50304-e.length)*o};
  });
  const output=[];
  for(let h=0;h<3;h++){
    const cases=meta.targets.map(t=>{
      const a=rows.slice(k,k+t.length);
      k+=t.length;
      const lo=trace(a.map(x=>({...x,z:x.zHigh})),m);
      const hi=trace(a.map(x=>({...x,z:x.zLow})),m);
      if(lo.path>hi.path+1e-13||hi.path>hi.positive+1e-13||hi.positive>hi.sum+1e-13)throw Error("order");
      return {lo,hi};
    });
    const caps=[.005,.05,.125,.25,.5,1,1.32].map(cap=>{
       const feasible=cases.filter(r=>r.hi.path<=cap).length;
       const impossible=cases.filter(r=>r.lo.path>cap).length;
       return {cap,feasible,impossible,uncertain:16-feasible-impossible,positiveFeasible:cases.filter(r=>r.hi.positive<=cap).length,
         sumFeasible:cases.filter(r=>r.hi.sum<=cap).length};
    });
    const max=key=>Math.max(...cases.map(v=>v.hi[key]));
    output.push({template:h,peak:[max("path"),max("positive"),max("sum")],caps,
       preallocate:cases.filter(v=>v.hi.extra.some(p=>p.optimalLogit>p.marginOnlyLogit+1e-12)).length,cases});
  }
  if(k!==183)throw Error("shape");
  return output;
}
function run(g,meta){
  const simple=trace([{y:.75,c:.25,z:1},{y:.25,c:.75,z:1}],Math.log(2));
  if(Math.abs(Math.exp(simple.path)-31/16)>1e-13)throw Error("recurrence");
  return {simple,data:pathTable(g,meta)};
}
module.exports={trace,pathTable,run};
if(require.main===module){
  const {readFileSync:read}=require("fs"),root=process.argv[2]+"/";
  const p=["data/","generalization/data/"].map(d=>root+d);
  const a=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(read(d+"cache.npz"))),...p.map(d=>read(d+"acquisition.json","utf8")));
  console.log(JSON.stringify(run(a[2],a[4]),null,2));
}
