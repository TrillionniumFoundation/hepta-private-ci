"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const {strict:a}=require("node:assert");
function scan(file){
  const base=__dirname;
  const lines=fs.readFileSync(path.join(__dirname,file),"utf8").trimEnd().split("\n");
  const seen=new Set();
  for (const line of lines){
    const parsed=/^([0-9a-f]{64})  ([A-Za-z0-9_][A-Za-z0-9_./-]*)$/.exec(line);
    a.ok(parsed&&!parsed[2].includes("..")&&!seen.has(parsed[2]),file);
    const [,hash,k]=parsed;
    const bytes=fs.readFileSync(path.join(base,k));
    a.equal(crypto.createHash("sha256").update(bytes).digest("hex"),hash,k);
    seen.add(k);
  }
  return [...seen];
}
const files=scan("thirteen.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],[102,20,310,230]);
const panel=require("./bind_fresh.json");
a.equal(panel.hia.totals.events,224004);
a.equal(panel.hia.totals.prediction_counts.stem.raw_wrong_nonzero,112);
a.deepEqual(panel.attend.counts.binary.ordered,[512,512]);
a.deepEqual(panel.attend.counts.invalid.ordered,[0,112]);
const z=require("./bind_interval_hia.json"),np=require("./bind_interval_numpy.json");
a.equal(z.reduce((s,r)=>s+r.native,0),1475200);
a.equal(z[1].rows[0].before.wrong,712);
a.equal(z[0].rows[0].before.wrong,0);
for(let i=0;i<2;i++){
  a.deepEqual(z[i].rows,np[i].rows);
  for(const r of z[i].rows.slice(1))a.equal(r.after.correct,2*r.k);
}
const c=require("./cross_score.json");
a.equal(c.passed,false);
a.equal(c.window.full,4238);
const u=require("./timed_cell.json").output;
for(const [o,w] of [[require("./abc_transfer.json"),3283],[require("./cross_transfer.json"),2311]]){
  a.equal(o.parent,u);
  a.equal(o.restored,17);
  a.equal(o.wrote,w);
  a.equal(o.protected,1041408);
}
a.equal(require("./kroute_pair_live.json").length,4);
const r=require("./kcycle_routes.json"),i=require("./kcycle_input.json");
a.equal(r.model,u);
a.equal(r.routes.length,26);
a.deepEqual(r.clock,[[94,1],[92,1],[91,0],[31,0]]);
a.deepEqual([i.image.count,i.audio.count,i.audio.log.negative],[2007,600,8]);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
