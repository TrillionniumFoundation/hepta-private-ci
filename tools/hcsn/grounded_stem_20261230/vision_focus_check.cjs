"use strict";
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const hash=x=>require('node:crypto').createHash('sha256').update(x).digest('hex');
const file=n=>fs.readFileSync(path.join(__dirname,n));
const load=n=>JSON.parse(file(n+".json"));
const names=["vision_browser_smoke","vision_browser_trial","vision_focus_smoke","vision_focus_replay","vision_focus_trial"];
const tasks=["visual-addition","count-sides"];
const counts=[4,32,4,32,48],starts=[11,8275460,11,8275460,9134560];
const history=[new Set(),new Set()],stats=[];
const ref=load(names[1]);
for(let i=0;i<names.length;i++){
  const z=load(names[i]),n=counts[i],log=z.witness;
  a.equal(log.frames,6*n);a.equal(log.model.returned,6*n);
  a.equal(log.model.compose.good,32*6*n);a.equal(log.model.decoder.good,6*n);
  a.equal(log.model.child,ref.witness.model.child);
  a.equal(log.model.base,ref.witness.model.base);
  a.equal(z.worker,hash(file(i<2?"vision_pixels.py":"vision_focus.py")));
  a.equal(z.physical,hash(file("vision_physical.py")));
  a.deepEqual(z.files,ref.files);
  for(const [ti,t] of tasks.entries()){
    const seen=history[ti],screens=new Map();
    const vis=z.results.visible[t].rows;
    const ordered=vis.map(r=>[hash(JSON.stringify(["fixed-vision-shuffle-v1",t,r[0]])),r[0]]).sort();
    const next=new Map(ordered.map(([,k],j)=>[k,ordered[(j+1)%n][1]]));
    const totals={};
    for(const lane of ["visible","shuffle","blank"]){
      const rec=z.results[lane][t];
      a.equal(rec.count,n);a.equal(rec.rows.length,n);
      let ok=0,wrong=0,abstain=0,timeout=0,identical=0;
      for(const [j,r] of rec.rows.entries()){
        const [seed,screen,donor,frame,mask,valid,out,layout,action,done,reward,expired,success,ms]=r;
        a.equal(seed,starts[i]+j);
        a.equal(screen,vis[j][1]);a.ok(ms>=0);
        if(i===3)a.equal(screen,ref.results.visible[t].rows[j][1]);
        const d=lane==="blank"?null:lane==="visible"?seed:next.get(seed);
        a.equal(donor,d);
        if(d===null){
          a.equal(frame,z.blank);a.equal(mask,0);a.equal(valid,false);
        } else a.deepEqual([frame,mask,valid,out],vis[d-starts[i]].slice(3,7));
        if(lane==="visible")a.equal(frame,screen);
        a.equal(out,mask.toString(2).split("1").length-1);
        a.equal(success,done&&reward===1&&!expired&&["type-submit","click"].includes(action));
        if(success)a.equal(action,ti?"click":"type-submit");
        if(!valid)a.equal(action,"abstain");
        if(action==="abstain")a.ok(!done&&reward===null);
        ok+=+success;wrong+=+(reward===-1&&!expired);timeout+=+expired;abstain+=+(action==="abstain");
        identical+=+(frame===screen);
        if(lane==="visible"){
          if(screens.has(screen))a.equal(screens.get(screen),success);
          screens.set(screen,success);
        }
      }
      totals[lane]={ok,wrong,abstain,timeout,identical};
      for(const k in totals[lane])a.equal(totals[lane][k],rec[k]);
      a.equal(ok+wrong+abstain+timeout,n);
    }
    const unseen=[...screens].filter(([key])=>!seen.has(key));
    stats.push({stage:names[i],task:t,n,distinct:screens.size,novel:unseen.length,
      novelOK:unseen.filter(r=>r[1]).length,totals,
      passed:totals.visible.ok===n&&totals.blank.abstain===n&&totals.visible.ok>totals.shuffle.ok});
    for(const key of screens.keys())seen.add(key);
  }
}
console.log(JSON.stringify(stats));
