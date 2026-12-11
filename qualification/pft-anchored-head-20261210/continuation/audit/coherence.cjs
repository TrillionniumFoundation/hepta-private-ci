"use strict";
const {prepare,stream,distance}=require("./negatives.cjs");
function run(p){
 const {H,start,alt,truth,pass,shift,radius,near,R2}=p;
 const eligible=p.indices.filter(i=>pass[i]&&shift[i]<=radius);
 const stats={};
 for(const i of eligible){
    for(const j of near[i]){
       if(!pass[j]||shift[j]>radius||distance(H[i],H[j])<=R2/25)continue;
       const group=i<48?p.ids[i]:"external";
       const row=stats[group]??={n:0,correct:0,agree:0,majority:0,strict:0,wrong:0,minimum:1,maximum:0};
       const center=Array.from(H[i],(x,k)=>(x+H[j][k])/2);
       const a=start(H[i],center),b=alt(H[i],center),fraction=Math.min(a.fraction,b.fraction);
       row.n++;row.minimum=Math.min(row.minimum,fraction);row.maximum=Math.max(row.maximum,fraction);
       if(a.id>=0&&a.id===b.id){
         row.agree++;
         if(a.majority&&b.majority){
           row.majority++;if(i<48&&a.id===truth[i])row.correct++;else row.wrong++;
         }
         if(a.strict&&b.strict)row.strict++;
       }
    }
 }
 return {eligible:eligible.length,pairs:stats,stream:stream(p,true,64,true)};
}
module.exports=run;
if(require.main===module)console.log(JSON.stringify(run(prepare(require("./read.cjs").load(process.argv[2]))),null,2));
