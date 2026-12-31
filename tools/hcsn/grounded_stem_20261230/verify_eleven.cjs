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
const files=scan("eleven.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.equal(files.length,173);a.equal(manifests.length,29);
const p=require("./packet_physical.json"),d=require("./regional_delay.json");
a.deepEqual([p.normal,p.repaired,p.blocked,p.cities,p.effects],[1017,1017,1017,26,0]);
a.deepEqual([d.valid,d.lag,d.rows,d.gain],[728,12,26,340]);
a.deepEqual(d.request.map(x=>x[2]),[150,150,200,110,120,130]);
const hosts=require("./regional_hosts.json"),phone=hosts.android.reply;
a.equal(phone.plan,hosts.desktop.reply.plan);
a.deepEqual(phone.sums,[600,860,600]);a.equal(phone.digests[0],phone.digests[2]);
const bank=require("./star_isolated.json"),load=require("./star_load.json"),serve=require("./star_stage.json");
a.equal(bank.manifest.pin,load.pin);a.equal(load.pin,"520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f");
a.deepEqual([bank.outputs,bank.stages.length,bank.restored,bank.devices],[1024,16,16,0]);
a.equal(bank.stages.reduce((s,z)=>s+z.writes,0),2388);
for(const t of bank.stages){a.equal(t.same_bits,1017*1024);a.equal(t.stream,bank.ref.sha)}
a.deepEqual([serve.files,serve.probs,serve.removed,serve.n],[89,128,true,64]);
const doc=require("./doc2_scores.json");
a.deepEqual(doc.joint,{source:false,adaptive:false,transfer:false});
a.equal(doc.partitions.primary.full,3173);
a.deepEqual(doc.partitions.primary.scores.full.adaptive.map(x=>x[3]),[426,546]);
a.equal(require("./doc2_bank.json").parent,load.pin);
const run=k=>require("node:child_process").execFileSync(process.execPath,[path.join(__dirname,k+".cjs")],{encoding:"utf8"});
a.deepEqual(JSON.parse(run("doc2_bank_check")),{writes:1463,versions:17,pairs:2048,controlled:2025,inside:0});
a.deepEqual(JSON.parse(run("doc2_ece")),require("./doc2_ece.json"));
a.ok(run("star_isolated_check").trim());
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
  references:refs.length,unique:new Set(refs).size,earlierOrExternal:new Set(refs.filter(x=>!files.includes(x))).size}));
