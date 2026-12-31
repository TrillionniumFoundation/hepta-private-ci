'use strict';
// Optional fixed-point read-only audit at main 36dfe373f20fa2e26eaf835b95d5a27e210aa703.
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
const read=(name,hash)=>{
  const raw=fs.readFileSync(path.join(process.argv[2],'tools/hcsn',name));
  ok(require('node:crypto').createHash('sha256').update(raw).digest('hex')===hash,name);
  return raw.toString('utf8');
};
const q=read('phase_response_edit_20261230_r2/qualify.py','734ca06e4b7087dc0104f2354baad991faa565c889c14070b8b31628e308da4b');
read('phase_response_edit_20261230_r2/model.py','1c7c5c7adfd0abd359880570e68ccc6fa7e5c5c40af6818f670c502471d30780');
read('../parameter_field/linear_feasibility.py','8130ce5686efa0442a7172d28512a5b9e6adf5ffd04d8636025738281228089e');
const pin=JSON.parse(q.match(/PINNED_ORBIT = (\{[^}]*\})/)[1]);
ok(Object.keys(pin).length===11);
const V=['lower','upper'].map((profile,k)=>{
  const t=JSON.parse(read('phase_orbit_20261230_r2/results/'+profile.toUpperCase()+'_RESULTS.json',
    ['21fd0615ef51a1b2683ad62fe512faa4ff1f8217d3fe6cf53ebf90052ec3b6bc',
     '038cbe7c5f18425376196d9196778e7ef8b4263e82674bf258bbc1a50a332c57'][k]));
  ok(t.status==='completed'&&t.acceptance===true&&t.profile===profile&&t.execution_id);
  ok(t.schema==='hepta.hcsn.phase-orbit-qualification.v1');
  ok(t.source_commit==='e4f92a0f14efe2f38e581cf4fc933f6e8f521f47');
  ok(t.refinement_addendum_commit==='03650f2f08a6ffd24f9155e97a57e4062bd85a03');
  ok(Object.keys(t.source_sha256).length===11&&Object.keys(pin).every(n=>t.source_sha256[n]===pin[n]));
  ok(t.checks&&Object.values(t.checks).length>=19&&Object.values(t.checks).every(v=>v===true));
  if(!k)ok(Object.keys(t.checks).filter(n=>n.startsWith('refined_')).length===10&&t.checks.tenfold_ode_tolerance_run_completed);
  ok(t.steps.join(',')==='0.0002,0.00005'&&t.comparisons.length===2&&t.columns.length===7);
  ok(t.columns.every((v,i)=>v===i+k*7)&&t.perturbations.length===28);
  for(const col of t.columns)for(const step of t.steps)for(const sign of [-1,1])
    ok(t.perturbations.filter(v=>v.step===step&&v.column===col&&v.sign===sign&&v.status==='completed').length===1);
  return t;
});
ok(V[0].execution_id!==V[1].execution_id);
const T=V[0],J=T.base_samples.phase_jacobian[0][2];
ok(J.length===14&&J.every((x,i)=>V[1].base_samples.phase_jacobian[0][2][i]===x));
const c=J.map((x,i)=>x*T.financial_scales[i%7]/.1);
const free=Math.hypot(...c),projected=Math.hypot(...c.slice(7));
const linear=[.0005,.00025,.000125].map(delta=>{
  const dx=c.map((v,i)=>i<7?0:v*(delta/.1/projected)/projected);
  const norm=Math.hypot(...dx),residual=Math.abs(dx.reduce((z,x,i)=>z+x*c[i],0)-delta/.1);
  ok(projected>1e-6&&norm<=.1&&residual<=1e-12);
  return {delta,norm,linearResidual:residual,unprotectedNorm:delta/.1/free};
});
const data=JSON.parse(read('task_margin_edit_20261230_r3/results/DEVELOPMENT_V1.json',
  'b82a86e00f9277adfe3a437ea50281d1cb04c5d87a904e8ce98ddb586a62f815'));
ok(data.actual_lp_calls===8&&data.core_forward_calls===0);
const rows=[];
for(const [name,v] of Object.entries(data.fitted))for(const [key,t] of Object.entries(v.candidates)){
  ok(t.admitted&&t.stored_guarantee.accepted);
  if(key!=='p0')ok(t.training_static_accuracy===v.prior_static_accuracy&&t.training_protected_prediction_changes===0);
  rows.push([name,key,t.training_static_accuracy*128,t.training_protected_label_accuracy*256,
             t.training_protected_prediction_changes]);
}
ok(rows.length===8);
console.log(JSON.stringify({execution:V.map(t=>t.execution_id),free,projected,linear,rows},null,2));
