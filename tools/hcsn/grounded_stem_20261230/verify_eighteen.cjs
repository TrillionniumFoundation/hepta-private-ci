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
const files=scan("eighteen.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],
    [356,53,946,592]);
a.equal(new Set([...files,...refs]).size,633);
const seed=require('./organ_mixed_cpu.json'),patch=require('./nh_capsule.json');
const outcomes=require('./nh_install_checks.json');
a.equal(seed.compact.digest,patch.origin);
a.equal(patch.entries,4);
for(const h of ['desktop','ai395']){
  a.equal(outcomes[h].hash,patch.child);
  a.equal(outcomes[h].inverse.after,patch.origin);
}
for (const [kind,size,panels,gains,steps] of [
  ['nh',989,'na',[517,592,612],[165,326]],['nx',985,'nx',[406,457,488],[18,50]]]){
  const r=require('./'+kind+'_resident_cpu.json');
  const d=require('./'+panels+'_results.json');
  a.equal(d.passed,true);
  a.deepEqual(['still','first','second'].map(n=>d.held.summary[n].correct),gains);
  a.deepEqual(r.proposals.map(z=>z.log.calls),steps);
  a.deepEqual(r.proposals.map(z=>[z.row,z.col,z.before,z.after]),[[7,12,3,4],[7,15,2,11]]);
  a.equal(r.restoration,r.stages[0].model);
  a.equal(r.stages[2].model,patch.child);
  a.deepEqual([r.requests,r.actions,r.promote],[2382,129,false]);
  for(const s of r.stages)a.deepEqual([s.probe.n,s.probe.permutations],[size,size*6]);
}
const cell=require('./guard_product.json'),rr=cell.reports;
a.deepEqual(['base','A','B','AB'].map(k=>rr[k].language.accepted),[true,true,true,false]);
a.equal(cell.repaired,rr.A.sha256);
a.deepEqual(rr.AB.language.failures[0].trace,['matched','stage','inspect']);
const vis=require('./vision_attention_cpu.json'),novel=require('./route_novel.json');
a.deepEqual([vis.proposal_agreement,novel.histories,novel.passes],[720,34816,false]);
const math=require('./route_window_cpu.json');
a.deepEqual([math.potDifferences.changed,math.feedback.independent.alpha_root_excludes_J],[1,true]);
const rec=require('./saycomp_scores.json'),check=require('./saycomp_independent.json');
a.deepEqual([rec.strict_pass,rec.veto6_improves_pos3,rec.denied.absent,rec.stored_and_reversed],
            [false,true,864,618]);
a.deepEqual(check.summaries.veto6.digit,[60,36,1,23,0,36]);
a.equal(check.summaries.veto6.novel[4],5);
a.equal(require('./route_program.json').snapshot.paths,36454);
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
