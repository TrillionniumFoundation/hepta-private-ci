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
const files=scan("twelve.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],[121,25,389,315]);
const v=require("./kroute_hia_full.json"),expected=require("./kroute_hia_goldens.json");
a.deepEqual(v.full,expected.full);
a.deepEqual(v.controls,expected.controls);
a.equal(v.program,expected.program);
const phone=require("./kroute_android.json").reply;
a.deepEqual(phone.history.map(x=>x.total),[830,860,830]);
a.equal(phone.removed,true);
const s=require("./kroute_sources_run.json"),w=require("./kroute_witness_run.json");
a.equal(s.paired_rollback_reaccepted,true);
a.equal(s.replicas,35);
a.equal(w.restores["data+fence"],"repaired");
a.equal(w.restores["data+fence+witness"],"reaccepted");
a.equal(w.trace,35);
const act=require("./timed_cell.json"),g=require("./gate_recover.json");
a.equal(act.source,require("./star_isolated.json").manifest.pin);
for(const x of g.recover){
  a.deepEqual(x.changes,[39,0]);
  a.equal(x.parent,act.source);
  a.equal(x.child,act.output);
}
a.deepEqual(g.physical[0].raw,[false,false]);
a.equal(act.protected,1017*1024);
a.equal(act.timer.weights,require("./theta_age_hia.json").weights);
a.equal(act.queries,8256);
const p=require("./abc_fit_plan.json"),z=require("./abc_scores.json"),o=z.panels.full.scores;
a.equal(p.trainEvents,53272);
a.deepEqual(p.reasons,["carry-not-certified"]);
a.equal(z.positions.full,9544);
a.equal(z.passed,false);
a.deepEqual(o.U,o.fixed8);
a.deepEqual(o.U.map((r,j)=>o.carry[j][3]-r[3]),[32,29]);
a.ok(o.U[1][2]>o.carry[1][2]);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
