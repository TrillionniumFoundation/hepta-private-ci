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
const files=scan("ten.sha256");
const manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
const model=require("./meta_physical.json"),trace=require("./meta_rebuild.json");
a.equal(model.rounds.length,6);
a.equal(model.rounds.at(-1).final,trace.final);
a.deepEqual(trace,{checks:36,unique:30,main:4096,policies:1312,mutations:5408,choices:118,
    outcomesIncludingAblations:154248,final:"6cfbac6d0608061c2352586df2bb3fc1e22668cc6e17aa2def2b9f09e40256ca"});
a.equal(require("./meta_reject.json").rejected,8);
a.equal(require("./budget_gate_result.json").checks,426194);
a.equal(require("./inventory_extended.json").passed,506);
a.equal(require("./joint_adapter_fixture.json").report.oldPaths,7119);
const pc=require("./district_hosts.json");
a.deepEqual(pc.androidLocal,pc.androidRemote);
a.equal(pc.androidRemote.reply.input_sha256,pc.desktop.reply.body);
a.equal(pc.desktop.reply.fields,92);
a.equal(pc.androidRemote.reply.app_launches,0);
a.equal(require("./meta_ja_results.json").passed,false);
for(const name of ["depth_verify","depth_delay_verify","depth_reg_verify","meta_ja_verify"]){
    const s=require("node:child_process").execFileSync(process.execPath,[path.join(__dirname,name+".cjs")],{encoding:"utf8"});
    a(JSON.parse(s));
}
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
  references:refs.length,unique:new Set(refs).size,earlierOrExternal:new Set(refs.filter(x=>!files.includes(x))).size}));
