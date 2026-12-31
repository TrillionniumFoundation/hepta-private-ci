'use strict';
const assert=require('node:assert/strict');
const data=require('./progress_select_counts.json'),first=require('./progress_select_first.json');
const joint=require('./joint_physical.json'),trial=require('./joint_select.json');
const L=require('./progress_update.cjs')(require('./lifetime_model.cjs')(),require('./lifetime_results.json').patch);
const ops=require('./progress_select.cjs')(L);
assert.deepEqual(trial.act,joint.act);
assert.equal(trial.parent,joint.full);
let report={};
for(const mode of ['rollback','root']){
  const states=Object.fromEntries(Object.keys(data).map(k=>[k,data[k].initial]));
  let current=trial.parent;
  const result={proposals:0,retain:0,passed:0,edits:0,kept:0,q32:0,externalDrift:0,maxError:0,final:''};
  for(const [i,row] of trial.modes[mode].entries()){
    assert.equal(row.start,current);
    assert.equal(row.graph,joint.progress.graph);
    assert.deepEqual(row.stats,joint.progress.stats);
    assert.deepEqual(row.drift,[0,0]);
    assert(row.errors.every(v=>v>=0&&v<.25));
    result.maxError=Math.max(result.maxError,...row.errors);
    for(const k of Object.keys(data)){
      const f=data[k],w=f.windows[i],t=first[k].modes[mode][i];
      assert.deepEqual(states[k],w[mode]);
      const {candidate,...decision}=ops.select(f.initial,states[k],w.train,w.valid,'root');
      assert.deepEqual(decision,t.decision);
      const q=row.q32[k];
      assert.deepEqual(q,L.table(candidate));
      result.q32+=q.length*2;
      for(const [key,obs] of [['a',w.full],['b',w.distinct]]){
        const after=L.measure(q,obs),parent=L.measure(L.table(states[k]),obs);
        const anchor=L.measure(L.table(f.initial),obs);
        assert.deepEqual(after,t[key].after);
        assert.deepEqual(parent,t[key].current);
        assert.deepEqual(anchor,t[key].anchor);
        assert.equal(ops.wins(after,parent)&&ops.wins(after,anchor),t[key].gate);
      }
      const retention=ops.keep(L.measure(q,f.initial),L.measure(L.table(f.initial),f.initial));
      const pass=t.a.gate&&t.b.gate&&retention;
      assert.equal(pass,t.pass);
      const keep=mode==='root'||pass;
      assert.equal(row.edits[k],decision.changes);
      assert.equal(row.retained[k],keep?decision.changes:0);
      result.proposals+=+!!decision.changes;
      result.retain+=+!!row.retained[k];
      result.passed+=+pass;
      result.edits+=decision.changes;
      result.kept+=row.retained[k];
      if(keep)states[k]=candidate;
    }
    current=row.final;
  }
  result.final=current;
  report[mode]=result;
}
assert.equal(report.rollback.passed,4);
assert.equal(report.root.passed,3);
console.log(JSON.stringify(report));
