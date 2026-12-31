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
const files=scan("seventeen.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],[265,38,586,441]);
a.equal(new Set([...files,...refs]).size,465);
const g=require("./feedback_cpu.json"),s=require("./feedback_sv_cpu.json"),bank=require("./joinrun_bank_learned.json");
for(const r of [g,s,bank]){
  a.equal(r.inverse,r.parent);
  a.equal(r.requests,2382);
  a.equal(r.base,g.base);
}
for(const r of [g,s]){
  a.equal(r.batches.length,15);
  a.equal(r.vm.returned,960);
}
a.deepEqual([g.changes,g.totals.hit,g.totals.fixed,g.totals.floats],[39,505,433,8861]);
a.deepEqual([s.changes,s.totals.hit,s.totals.fixed],[40,421,339]);
a.equal(require("./gsm_results.json").gate.beyondBatch,false);
const sv=require("./sv_results.json"),ap=require("./ap_results.json");
a.deepEqual([sv.passed,sv.res.base.correct,sv.res.stream.correct,sv.res.direct.correct],[false,298,270,270]);
a.deepEqual([ap.clean,ap.passed,ap.all.init.correct,ap.all.target.correct,ap.all.noQuery.correct],[true,false,153,153,246]);
const pair=require("./pair_physical_cpu.json"),cam=require("./vision_physical_cpu.json");
a.equal(pair.vm.done,768);
const sum=k=>pair.streams.reduce((v,x)=>v+x[k],0);
a.deepEqual([sum("right"),sum("last"),sum("writes")],[566,562,533]);
a.ok(pair.streams.every(x=>x.direct===x.right));
a.ok(pair.streams.some(x=>x.right<x.last));
a.equal(pair.base,g.base);
a.equal(cam.live.base,g.base);
a.deepEqual([cam.live.compose.good,cam.control.good,cam.control.denied],[1056,33,72]);
const audio=require("./audcard_scores.json"),t=audio.tasks;
a.deepEqual([audio.strict_pass,audio.control_ok,t.main.success,t.main.wrong_delivery,t.main.saved_and_reversed],[false,true,25,15,40]);
for(const k of ["empty","no_audio","no_image","silence"])a.equal(t[k].abstain,40);
const d=require("./route_cpu_checks.json"),mobile=require("./joinrun_android.json");
a.deepEqual(d.dates.node,d.dates.python);
a.deepEqual(d.streams[0],d.streams[1]);
a.deepEqual([bank.vm.good,bank.promoted,mobile.apps,mobile.removed],[104,false,0,true]);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
