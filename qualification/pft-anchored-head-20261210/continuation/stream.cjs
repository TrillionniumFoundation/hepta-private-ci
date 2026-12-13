"use strict";
// Causal first-token calibration with at most three distinct stored vectors per cluster.
const {seq,minus,dot}=require("./geometry.cjs");
const {reopen}=require("./cells.cjs");
const {sha256,encode64}=require("./arrays.cjs");
function lift(h){
 const b=new Uint8Array(8*h.weights.length),v=new DataView(b.buffer);
 h.weights.forEach((x,j)=>v.setBigInt64(8*j,BigInt(x),false));
 if(sha256(b)!==h.sha)throw Error("weights");
 return {cols:h.cols,actions:h.actions,scale:h.scale,sha:h.sha,payload:encode64(b)};
}
function classify(fixtures,parameters,g,meta,neg,open=reopen){
 const groups=[[0],[1],[2,3]].map((indexes,j)=>{
   const block=open(indexes.map(i=>lift(fixtures[i])));
   const {mu,labels}=parameters[j];
   return x=>{
     let row=x;
     if(j!==1){const a=minus(x,mu),n=Math.sqrt(dot(a,a));row=a.map(t=>t/n);}
     const q=block.logits(row),best=Math.max(...q);
     return q.filter(t=>t===best).length===1?labels[q.indexOf(best)]:-1;
   };
 });
 const [gate,first,next]=groups;
 const backup=fixtures.length>4?open([lift(fixtures[4])]):null;
 const dist=(u,v)=>{const d=minus(u,v);return dot(d,d)};
 const centroid=rows=>rows[0].map((_,j)=>rows.reduce((z,x)=>z+x[j],0)/rows.length);
 let offset=0;
 const train=meta.targets.map(t=>{const r=g.h[offset];offset+=t.length;return r;});
 const radius2=Math.max(...train.flatMap(x=>train.map(z=>dist(x,z))));
 const cases=[];
 let j=61;
 for(let k=0;k<2;k++)for(const t of meta.targets){
   const h=g.h[j],y=g.lab[j],tail=[];
   for(let a=j+1;a<j+t.length;a++)tail.push(gate(g.h[a])>0&&next(g.h[a])===g.lab[a]);
   cases.push({h,y,tail:tail.every(Boolean),category:0});
   j+=t.length;
 }
 cases.push(...g.h.slice(183).map(h=>({h,category:1})),...neg.map(h=>({h,category:2})));
 const flags=cases.map(r=>gate(r.h)>0);
 let state=0x03261224;
 function rand(){state^=state<<13;state^=state>>>17;state^=state<<5;return state>>>0;}
 const trials=[0,1].map(()=>({correct:0,refused:0,wrong:0,guard:0,extra:0,guardAction:0,extraAction:0}));
 const persisted=[];
 for(let trial=0;trial<64;trial++){
    const permutation=seq(cases.length);
    for(let i=permutation.length-1;i>0;i--){
       const j=rand()%(i+1);[permutation[i],permutation[j]]=[permutation[j],permutation[i]];
    }
    const clusters=[];
    function emit(h,passed){
       if(!passed)return -1;
       const candidates=clusters.filter(c=>dist(h,c.center)<=4*radius2);
       if(candidates.length>1)return -1;
       if(!candidates.length){clusters.push({history:[h],center:h});return -1;}
       const c=candidates[0];
       if(c.history.length<3&&c.history.every(x=>dist(x,h)>radius2/25)){
         c.history.push(h);c.center=centroid(c.history);
       }
       if(c.history.length===2&&backup){
          const x=minus(h,c.center).map(v=>v/16);
          const p=first(x),v=backup.logits(x),m=Math.max(...v);
          if(v.filter(t=>t===m).length!==1||fixtures[4].labels[v.indexOf(m)]!==p)return -1;
          return p;
       }
       if(c.history.length<3)return -1;
       return first(minus(h,c.center).map(v=>v/16));
    }
    for(const t of trials)for(const i of permutation){
       const r=cases[i],prediction=emit(r.h,flags[i]);
       if(r.category===0){
          if(prediction<0)t.refused++;
          else if(prediction===r.y&&r.tail)t.correct++;
          else t.wrong++;
       }else if(r.category===1){t.guard++;if(prediction>=0)t.guardAction++;}
       else {t.extra++;if(prediction>=0)t.extraAction++;}
    }
    persisted.push({all:clusters.length,ready:clusters.filter(c=>c.history.length===3).length});
 }
 return {seed:"0x03261224",rounds:64,uniqueTransfer:32,uniqueGuard:24,uniqueOther:40,
  radius:2*Math.sqrt(radius2),trials,
  maximumClusters:Math.max(...persisted.map(x=>x.all)),minReady:Math.min(...persisted.map(x=>x.ready)),maxReady:Math.max(...persisted.map(x=>x.ready))};
}
module.exports=classify;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const neg=require("./hidden.cjs").readNeg(Uint8Array.from(fs.readFileSync(process.argv[3])));
 const fixtures=["gate","start","next0","next1"].map(k=>require("./hepta-parity/"+k+".json"));
 if(process.argv[4]==="two")fixtures.push(require("./hepta-parity/start_alt.json"));
 console.log(JSON.stringify(classify(fixtures,require("./hepta-parity/preprocess.json"),g,f,neg),null,2));
}
