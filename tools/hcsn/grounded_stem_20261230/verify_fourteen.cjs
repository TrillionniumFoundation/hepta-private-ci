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
const files=scan("fourteen.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],[121,24,300,229]);
const p=require("./bind_trial.json"),z=require("./bind_trial_native.json");
a.equal(z.panel,p.results[2].input);
a.equal(z.seed,p.seed);
a.equal(z.calls,16*z.steps);
a.equal(p.results.reduce((s,v)=>s+v.frames,0),1869876);
for(const x of p.results){
  for(const k of ["masked","wide","m8192"]){
    a.equal(x.group.pair.models[k].correct,96);
    a.equal(x.group.invalid.models[k].correct,0);
  }
}
const r=require("./owner_peer_replay.json");
a.equal(r.confirmed,5);
a.equal(r.root,require("./owner_peer_exchange.json").last);
a.deepEqual(r.exits,[71,81,72,72,82,71]);
const j=require("./redial_result.json"),u=require("./redial_link_live.json");
a.equal(j.passed,false);
a.equal(j.rows.linked.within,true);
a.equal(j.rows.raw.within,false);
a.equal(j.meta.overlap,0);
a.equal(j.rows.linked.predictions,u.linked.predictions);
a.deepEqual(u.linked,require("./redial_link.json"));
a.equal(u.port.order_u32le,u.linked.order_u32le);
a.equal(u.port.edits,1440);
a.equal(u.port.edits,u.port.restored);
a.equal(u.port.changed_floats,21389);
a.equal(u.port.protection.protected,2318);
a.equal(u.port.parent,require("./redial_physical.json").steps[16].pin);
for(const [k,x] of [["main",require("./redial_physical.json")],["extended",require("./redial_expanded.json")]]){
  const q=require("./redial_capacity.json")[k].oracle;
  a.equal(q.wrote,x.wrote);
  a.deepEqual(q.folds,x.folds);
  a.deepEqual(q.forecasts,x.forecasts);
  a.equal(q.trace,x.trace);
  a.equal(q.readout,x.readout);
}
const g=require("./redial_address_run.json");
a.ok(g.original.bounds.low < -88 && g.revised.bounds.low > -87);
for(const [e,m,b] of g.revised.probes)a.ok(e<.25 && !m && b);
const k=require("./kcycle_live.json").score,f=require("./openmic_result.json"),t=require("./openmic_tasks.json");
a.equal(k.restored,1715);
a.equal(k.arms.coded.strict_wrong,117);
a.equal(t.main.arms.coded.strict_wrong,13);
a.equal(t.main.arms.coded.counts.same.correct,55);
a.equal(Object.values(t).reduce((s,x)=>s+x.restored,0),3806);
for(const [name,q] of Object.entries(t)){
  a.equal(q.tasks,k.tasks);
  a.equal(q.readout,f.filtered[name]);
  a.equal(q.observations,5980);
  a.equal(q.restored,Object.values(q.arms).reduce((s,y)=>s+y.strict_wrong+(y.counts.same.correct||0),0));
}
a.equal(f.comparison.main.passed,true);
const seal=require("./gword_seal.json"),base=require("./openmic_seal.json");
a.equal(seal.vm.calls,1755);
a.equal(seal.bank,base.bank[0]);
a.deepEqual(seal.cut,base.cut[0]);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
