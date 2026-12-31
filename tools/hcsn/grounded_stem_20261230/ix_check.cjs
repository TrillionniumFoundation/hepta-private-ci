'use strict';
const {sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {domain}=require('./ip_verify.cjs');
const {acquire}=require('./ip_stage.cjs');
const {predict,edit,planner}=require('./ix_model.cjs');
const {summarize}=require('./ix_score.cjs');
function audit(root){
  const {q,domains,meta}=acquire(root);
  const seal=require('./ip_seal.json');
  check(digest(meta)===digest(seal.meta),'source');
  const old=require('./ip_model.cjs');
  check(sha(JSON.stringify(old.predict(q))+'\n')===seal.prediction,'prior forecast');
  check(digest(planner)===digest(require('./ix_weights.json').planner),'weight');
  const diff=[];
  for(let i=0;i<8;i++)for(let j=0;j<16;j++)if(planner[i][j]!==old.planner[i][j])diff.push([i,j,old.planner[i][j],planner[i][j]]);
  const rollback=edit(planner,2,1);
  check(digest(old.planner)===digest(rollback)&&diff.length===1,'locality');
  const results={};
  for(const [name,raw] of Object.entries(domains)){
    const d=domain(raw),tasks=q.filter(t=>t.domain===d.name);
    const run=predict(tasks);
    results[name]=summarize(tasks,run.items,d);
  }
  const {blocks:b,gripper:g}=results;
  const passed=b.passed&&b.table.edited.optimal===b.n&&g.kept&&g.table.edited.changed===0&&g.table.edited.solved===g.n;
  return {diff,prior:seal.prediction,restored:digest(rollback),results,passed};
}
module.exports={audit};
if(require.main===module)process.stdout.write(JSON.stringify(audit(process.argv[2]))+'\n');
