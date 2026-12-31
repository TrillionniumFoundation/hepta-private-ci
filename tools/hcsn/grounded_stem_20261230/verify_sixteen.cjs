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
const files=scan("sixteen.sha256"),manifests=files.filter(x=>x.endsWith(".sha256"));
const refs=manifests.flatMap(scan);
a.deepEqual([files.length,manifests.length,refs.length,new Set(refs).size],[186,34,462,320]);
const tail=require("./pf_tail_node.json");
a.deepEqual([tail.N,tail.completions,tail.old.atLeast120,tail.combined.atLeast120],[65536,4194304,false,true]);
const q=require("./pf_minimum_cpu.json"),s=require("./pf_divide_cpu.json");
a.deepEqual([q.records,q.steps,q.budget12,q.rollback,q.subtractionFailures,q.witness.shorterChecked],[66,396,24,66,7,510]);
a.ok(q.minMargin>=.25&&q.queryPeak<=.000002);
a.ok(require("./pf_minimum_compare.json").same_weights);
a.deepEqual([s.cases,s.operatorQueries,s.legacyVectors,s.hia],[34,2992,442,true]);
a.ok(s.details.every(x=>x.peakThetaDifference>0&&x.rollback&&x.siblingJump<=12));
const c=require("./pf_feedback_cpu.json"),j=require("./pf_feedback_node.json"),m=require("./pf_feedback_result.json");
a.deepEqual(c.summary,{n:84495,thetaComparisons:87232,legacy:2737,calls:257,vmSteps:39835,bad:0,unsafe:0});
a.equal(c.seed,j.seed);
a.equal(c.hia.calls,64);
a.ok(c.records.every(t=>!t.bad&&!t.unsafe));
a.equal(j.events,349455);
a.deepEqual(j.stats,m.stats);
for(const key of ["hcsn","attention","table","hard"])a.deepEqual([j.stats[key].wrong,j.stats[key].unsafe],[0,0]);
a.deepEqual([j.stats.noFeedback.wrong,j.stats.weakGate.wrong,j.stats.noSwitch.wrong],[209908,53607,58278]);
for (const ix of [7,9]){
  const h=j.cases[ix].state.weakGate;
  const ref=m.cases[ix].state.weakGate.min;
  a.ok(Math.abs(h.min-ref)<2e-17);
  h.min=ref;
}
a.deepEqual(j,m);
const g=require("./pf_gain_cpu.json");
a.equal(g.probes,3456);
a.ok(Object.values(g.views).every(t=>t.unpaired[1]<.25&&t.unpaired[2]>=.3125&&t.weak[3]>0));
const nav=require("./sail_event_cpu.json"), replay=require("./sail_event_replay.json"), check=require("./sail_event_node.json");
const hash=n=>crypto.createHash("sha256").update(fs.readFileSync(path.join(__dirname,n))).digest("hex");
a.deepEqual(check.covers,check.order.map(x=>hash("sail_event_"+x+".json")));
a.deepEqual(check.long,check.order.map(x=>hash("sail_long_"+x+".json")));
a.equal(check.support,hash("sail_support.json"));
a.equal(nav.requests,2382);
for(const name of check.order){
  const ctrl=nav.replay[name];
  a.equal(ctrl.prediction,replay[name].prediction);
  a.equal(ctrl.vm.good,replay[name].subset.queries+8);
  a.equal(ctrl.vm.denied,0);
  if(name==="jelly")continue;
  const b=require("./sail_"+name+"_results.json"),z=require("./sail_physical_"+name+".json"),d=require("./sail_physical_map_"+name+".json");
  const A=b.methods.legal.all,B=b.methods.legal_no_map.all;
  a.ok(A.nonemptyExact>B.nonemptyExact&&A.errors<=B.errors&&A.validRoute===A.n);
  a.equal(z.replay.hia.denied,0);
  a.equal(z.replay.replay,require("./sail_"+name+"_results_replay.json").replay);
  a.equal(d.replay.replay.legal.blocked,0);
  a.equal(nav.protected,z.protected);
  a.equal(z.protected,d.protected);
  a.equal(z.replay.prediction,d.replay.prediction);
}
const old=require("./pmetric_score.json"),now=require("./pacap_score.json"),vm=require("./pacap_vm_arguments.json");
a.deepEqual([old.passed,old.model.metric.q12_l1,now.passed,now.model.proof.resolved],[false,0,false,4]);
a.deepEqual([now.panels.valid.arms.guard.correct,now.panels.valid.arms.guard.other_as_digit,now.raw_expansion.guard],[163,42,0]);
a.ok(now.model.diag.guard.norm<1&&now.model.diag.guard.norm>0.99);
a.ok(vm.pacap.previous===vm.pmetric.previous&&vm.pacap.argument_stream!==vm.pmetric.argument_stream);
const x=require("./japp_cpu.json"),z=require("./jguard_cpu.json");
a.ok(require("./jhandoff_cpu.json").paired_rollback_reaccepted);
a.deepEqual([z.paired_rewind_reaccepted,z.paired_and_witness_rewind_reaccepted,z.unobserved_decision_reaccepted_if_witness_rewinds],[false,true,true]);
a.deepEqual([x.swing.editor_commits,x.swing.events,x.workbook.atomic_edit_winner,x.removed],[24,42,1,true]);
for(const mode of ["offline","android"]){
  const t=require("./jphone_"+mode+".json"),ref=require("./jphone_ref.json");
  a.ok(t.removed&&!t.external_authority&&!t.paired_rollback_reaccepted);
  a.equal(t.simultaneous_rollback_reaccepted,mode==="offline"?true:null);
  a.equal(t.app,hash("japp_cpu.json"));
  a.deepEqual(t.timeline,ref.timeline);
  a.deepEqual(t.timeline.map(u=>u.state),x.digest_states);
  a.deepEqual(t.timeline.map(u=>u.book),x.workbook.archive_sha256);
  a.deepEqual(t.repair.entries,[0,2]);
}
console.log(JSON.stringify({files:files.length,manifests:manifests.length,
    references:refs.length,unique:new Set(refs).size,prior:new Set(refs.filter(x=>!files.includes(x))).size}));
