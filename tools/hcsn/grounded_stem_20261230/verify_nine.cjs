"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const {strict:a}=require("node:assert");
const main=process.argv[2];
function scan(file){
  const base=file==="predictor_revision_main.sha256"?main:__dirname;
  a.ok(base,"provide tree root at main commit 31c959d1");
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
const files=scan("nine.sha256");
const manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
const d=require("./dogo_scores.json"),s=require("./progress_summary.json");
a.equal(d.events,40208);
a.equal(s.events,60115);
a.deepEqual(["reset","half","carry"].map(k=>s.out[k].commit),[0,1,3]);
a.equal(s.out.half.changes,1784);
a.equal(s.eligible,false);
for(const [f,n] of [["late_optic",40522],["late_pred",33892]]){
  const v=require("./"+f+".json");
  const t=Object.values(v.both||v.stats);
  a.equal(t.reduce((a,x)=>a+x.direct_drift,0),n);
  a.ok(t.every(x=>x.late_drift===0));
}
const p=require("./knowledge_first.json").output;
a.equal(p.pass,false);
a.equal(p.world.trigger.full.right,62);
a.equal(p.geography.trigger.full.right,29);
a.equal(p.countries.cross.full.right,541);
a.equal(require("./progress_step.json").totals[0].excluded,13);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
  references:refs.length,unique:new Set(refs).size,earlierOrExternal:new Set(refs.filter(x=>!files.includes(x))).size}));
