'use strict';
const a=require('node:assert/strict'),digits=require('./star_bank_check.cjs');
const v=require('./star_isolated.json'),m=v.manifest,control=require('./star_front.json'),
     prev=require('./star_bank.json'),run=require('./star_load.json');
a.deepEqual(m.digits,digits);
a.equal(m.anchor,prev.anchor);a.equal(m.anchor,control.parent);
a.equal(m.blank,control.new);a.equal(m.scale,control.budget.scale);
a.equal(new Set(m.rows).size,18);a.equal(m.digits.length,1216);
a.equal(v.checks.program,prev.split_vm.program);
a.deepEqual(v.checks,prev.split_vm);a.deepEqual(v.agent,prev.selection_vm);
a.equal(v.stages.length,16);a.equal(v.restored,16);a.equal(v.outputs,1024);
a.equal(v.stages.at(-1).pin,m.pin);a.equal(m.pin,run.pin);
a.equal(v.stages[0].pin,control.rows[0].pin);
a.equal(v.devices,0);a.equal(run.cases,64);a.equal(run.invalid,9);
a.equal(run.size,100824092*4);a.equal(run.probabilities,128);
a.equal(control.budget.checked,1017+129+32);
a(control.budget.bound<control.budget.min_half_ulp/4);
for(const s of control.rows){a.equal(s.drift,0);a(s.act);a(s.err<.000002)}
for(const [i,s] of v.stages.entries()){
  const r=prev.states[i];
  a.equal(s.stream,v.ref.sha);a.equal(s.same_bits,1017*1024);
  a.equal(s.tag,r.tag);a.equal(s.writes,r.writes);
  a.equal(s.joined,r.field);a.equal(s.old_error,run.old_error);
  a(s.new_error<.000002);a.notEqual(s.pin,r.pin);
}
for(const ex of run.samples)a.deepEqual(ex.q32,prev.forecasts.at(-1).q[ex.address]);
console.log(JSON.stringify({checkpoint:m.pin,serialized:run.size,oldFloatValues:v.stages[0].same_bits,
  edits:v.stages.reduce((x,r)=>x+r.writes,0),states:v.stages.length,served:run.probabilities}));
