function audit(read, digest) {
  const commits={
  "main": "24bc6b3d7f50cb6fad647b50b2218c488c79b545",
  "base": "a8119162d689c9b5ee950ff85bad29226a501c78",
  "patch": "a48d5ab93e3beb83e7830549ead99b6b3aec57c8",
  "study": "2ab999a899536ccd464daf4f16ab6e55ca5a6937",
  "patch_base": "26686f182825bc04f05d9030b76ac55ed90c1e3a"
}
  const ordinary=[
  "codex-rs/hepta-agentd/src/config.rs",
  "codex-rs/hepta-agentd/src/intelligence_bootstrap.rs",
  "codex-rs/hepta-agentd/src/intelligence_evaluation.rs",
  "codex-rs/hepta-agentd/src/intelligence_ingress.rs",
  "codex-rs/hepta-agentd/src/intelligence_product.rs",
  "codex-rs/hepta-agentd/src/intelligence_product_runner.rs",
  "codex-rs/hepta-agentd/src/intuition_policy_admission.rs",
  "codex-rs/hepta-agentd/src/intuition_policy_serving.rs",
  "codex-rs/hepta-agentd/src/lib.rs",
  "codex-rs/hepta-agentd/src/native_terminal_capture.rs",
  "codex-rs/hepta-agentd/src/objective_canonical_input.rs",
  "codex-rs/hepta-agentd/src/objective_runtime.rs",
  "codex-rs/hepta-agentd/src/ordinary_run.rs",
  "codex-rs/hepta-agentd/src/prompt_runtime.rs",
  "codex-rs/hepta-agentd/src/prompt_runtime_registry.rs",
  "codex-rs/hepta-agentd/src/runtime.rs",
  "codex-rs/hepta-agentd/src/selected_request.rs",
  "codex-rs/hepta-agentd/src/shared_terminal_runtime.rs",
  "codex-rs/hepta-agentd/src/state.rs",
  "codex-rs/hepta-infer-worker-host/src/native_app_server.rs",
  "codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs",
  "codex-rs/hepta-infer-worker-host/src/ordinary_native.rs"
]
  const study=[
  "tools/hcsn/ordinary_host_20261229/n/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/n/port.rs",
  "tools/hcsn/ordinary_host_20261229/n/record.rs",
  "tools/hcsn/ordinary_host_20261229/n/start.py",
  "tools/hcsn/ordinary_host_20261229/o/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/o/dual.py",
  "tools/hcsn/ordinary_host_20261229/o/edit.in",
  "tools/hcsn/ordinary_host_20261229/o/next.rs",
  "tools/hcsn/ordinary_host_20261229/p/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/p/credit.rs",
  "tools/hcsn/ordinary_host_20261229/q/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/q/accept.in",
  "tools/hcsn/ordinary_host_20261229/q/ett.py",
  "tools/hcsn/ordinary_host_20261229/q/model.py",
  "tools/hcsn/ordinary_host_20261229/r/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/r/host.py",
  "tools/hcsn/ordinary_host_20261229/r/restore.rs",
  "tools/hcsn/ordinary_host_20261229/r/switch.py",
  "tools/hcsn/ordinary_host_20261229/s/CHECK.json",
  "tools/hcsn/ordinary_host_20261229/s/COST.json",
  "tools/hcsn/ordinary_host_20261229/s/panel.py",
  "tools/hcsn/ordinary_host_20261229/s/scan.py"
]
  const baseline=["cell_role.rs","cell_update.rs","cell_update_typed_journal_tests.rs","cell_role_journal_tests.rs","cell_binding.rs","cell_kernel.rs","cell_owner.rs","cell_mixed.rs"]
  const root='codex-rs/hepta-neuron/src/'
  const modules=(k,s)=>{let dir=k.includes('/')?k.slice(0,k.lastIndexOf('/')+1):'',m=[],base=k==='lib.rs'?dir:k.endsWith('mod.rs')?dir:k.slice(0,-3)+'/'
  let re=/^(?:\s*#\[path\s*=\s*"([^"]+)"\]\s*\n)?\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;/gm;for(let r of s.matchAll(re)){let v=r[1]?dir+r[1]:base+r[2]+'.rs';m.push(v)}
  return m}
  function need(q,name) { if(!q)throw Error(name) }
  const blobs={main:{},base:{},patch:{},study:{}}
  const get=(group,k)=>{
    let text=read(group,k)
    need(typeof text==='string'&&text.length>0,'source '+k)
    blobs[group][k]=digest(text)
    return text
  }
  const main={},pending=['lib.rs']
  while(pending.length){
    const name=pending.shift()
    if(Object.hasOwn(main,name))continue
    need(!name.startsWith('/')&&!name.includes('..'),'module path')
    main[name]=get('main',root+name)
    pending.push(...modules(name,main[name]))
  }
  need(Object.keys(main).length===115,'module closure')
  need(!Object.values(main).some(s=>s.includes('include!')),'unreviewed include')
  const hits=pattern=>Object.keys(main).sort().filter(k=>pattern.test(main[k]))
  const sources={
    update:hits(/\bpropose_cell_update\b/),
    port:hits(/\bCellUpdatePortV1\b/),
    direct:hits(/\.propose\s*\(/),
    policy:hits(/\bInferenceOnly\b/),
    seal:hits(/\brole_seal\s*\(/),
    implementations:hits(/impl(?:<[^{}]+>)?\s+sealed::Kernel\s+for\s+/)
  }
  const proposal=['cell_tests.rs','cell_update.rs','cell_update_typed_journal_tests.rs','lib.rs']
  need(JSON.stringify(sources.update)===JSON.stringify(proposal)&&JSON.stringify(sources.port)===JSON.stringify(proposal),'entry')
  need(String(sources.direct)==='cell_update.rs','dispatch')
  const before={}
  for(let file of baseline)before[file]=get('base',root+file)
  const edits=baseline.filter(k=>main[k]!==before[k])
  need(edits.join(',')==='cell_role.rs,cell_update.rs,cell_update_typed_journal_tests.rs','base diff')
  const u=main['cell_update.rs']
  const gate='        || definition.native.role_seal().is_some_and(|seal| {\n            seal.role.capability_profile.update_mode == CellUpdateModeV1::InferenceOnly\n        })\n'
  need(u.includes(gate)&&u.replace('use codex_hepta_types::CellUpdateModeV1;\n','').replace(gate,'')===before['cell_update.rs'],'exact guard')
  const role=main['cell_role.rs']
  need(role.replace('pub(crate) role: CellDefinitionV2,','role: CellDefinitionV2,')===before['cell_role.rs'],'visibility')
  const checkFields=(text,list)=>{for(const x of list)need(text.includes(x),x)}
  checkFields(main['cell_binding.rs'],['self.native.role_seal()','return Ok(original)','original != seal.original','Ok(seal.bound)'])
  checkFields(main['cell_owner.rs'],['definition.native.role_seal()','seal.check_scope(&scope)?'])
  checkFields(main['cell_kernel.rs'],['pub(crate) mod sealed','fn role_seal(&self) -> Option<&crate::cell_role::RoleSeal> {\n            None','pub trait CellKernelV1: sealed::Kernel'])
  checkFields(role,['self.native.role_seal().is_some()','!family.admits(role.role)','role.scope_digest != scope.digest()','Some(&self.seal)','bytes.push(family.tag())','bytes.extend_from_slice(typed.as_array())'])
  const mixed=Array.from(main['cell_mixed.rs'].matchAll(/impl From<(\w+)> for CellMixedKernelV1/g),m=>m[1])
  need(String(mixed)==='SparseConfig,TemporalTraceConfigV1,TemporalTraceConfigV2','mixed')
  const types=get('main','codex-rs/hepta-types/src/cell_role.rs')
  checkFields(types,['self.update_mode.tag()','CellUpdateModeV1::InferenceOnly'])
  const enumValues=(code,name)=>code.split('enum '+name+' {')[1].split('}')[0].split(',').map(v=>v.trim()).filter(Boolean)
  const families=enumValues(role,'CellFamilyV1')
  const roles=enumValues(types,'CellRoleV1')
  const modes=enumValues(types,'CellUpdateModeV1')
  const cases=role.split('fn admits(self, role: CellRoleV1) -> bool {')[1].split('\n    }')[0].replace(/\s+/g,' ')
  const combinations=[]
  for(const m of cases.matchAll(/((?:CellRoleV1::\w+\s*(?:\|\s*)?)+)=>\s*(?:\{\s*)?(?:Self::(\w+)|return true)/g)) {
    for(let name of m[1].matchAll(/CellRoleV1::(\w+)/g))
      for(const group of m[2]?[m[2]]:families)combinations.push([group,name[1]])
  }
  const test=main['cell_role_journal_tests.rs']
  const row=test.split('const MAP:')[1].split('];')[0]
  const journal=Array.from(row.matchAll(/\(CellFamilyV1::(\w+), CellRoleV1::(\w+)\)/g),m=>[m[1],m[2]])
  need(families.length===7&&roles.length===11&&modes.length===4&&journal.length===17&&combinations.length===17,'counts')
  need(new Set(combinations.map(String)).size===17&&combinations.map(String).sort().join(';')===journal.map(String).sort().join(';'),'agreement')
  checkFields(test,['let roles = &MAP[..11]','let families = &MAP[10..]','assert_eq!(ok, MAP.contains(&(family, role)))','assert_eq!(accepted, 17)','for (family, role) in MAP'])
  need(new Set(journal.slice(0,11).map(v=>v[1])).size===11&&new Set(journal.slice(10).map(v=>v[0])).size===7,'cartesian')
  const matrix=families.map(family=>({family,roles:roles.filter(role=>combinations.some(([f,r])=>f===family&&r===role))}))
  need(matrix.reduce((n,v)=>n+v.roles.length,0)===17,'subset')
  const checks=main['cell_update_typed_journal_tests.rs']
  const neg=checks.split('fn exercise_inference_only')[1].split('fn mixed_update_proposals_preserve')[0]
  checkFields(neg,['CellRoleV1::Predictor','CellFamilyV1::Prediction','CellUpdateModeV1::InferenceOnly',
                  'exercise_inference_only(definition_v2(), &encoder)','exercise_inference_only(definition_v2().into_mixed(), &encoders)',
                  'CellUpdateOutcomeV1::NoUpdate','CellUpdateOutcomeV1::Candidate','assert!(learner.requests.is_empty())',
                  'for _ in 0..2','drop(owner)','owner = checked(open_typed','Err(CellExecutionError::InvalidInput)',
                  'assert_eq!((model.calls, model.reads), (2, 0))'])
  const yes=checks.split('fn role_bound_v2_update_proposals_preserve')[1].split('fn exercise_inference_only')[0]
  checkFields(yes,['CellRoleV1::Predictor','CellFamilyV1::Prediction','exercise_typed(definition',...modes.slice(1).map(m=>'CellUpdateModeV1::'+m)])
  need(!yes.includes('InferenceOnly'),'allowed modes')
  const linked=/\b(?:propose_cell_update|CellUpdatePortV1|CellUpdateRequestV1|CellUpdateOutcomeV1|bind_role|CellRoleKernelV1)\b/
  for(const path of ordinary)need(!linked.test(get('patch',path)),'ordinary Rust reference')
  const payload={}
  for(const path of study) {
    const file=get('study',path)
    need(!linked.test(file),'previous experiment update route')
    payload[path.split('/').slice(-2).join('/')]=file
  }
  checkFields(payload['o/next.rs'],['ObjectiveStartOutcome::Admitted'])
  checkFields(payload['o/dual.py'],['edit_natively(', 'heads.PRED.weight'])
  checkFields(payload['o/edit.in'],['.prediction_child'])
  checkFields(payload['r/switch.py'],['restore_required(', 'model.seal('])
  checkFields(payload['p/credit.rs'],['CreditAllocator','Observer'])
  const z={}
  for(let k of 'nopqrs')z[k]=JSON.parse(payload[k+'/CHECK.json'])
  need(z.n.admitted_objectives===1&&z.n.actual_edit_count===0&&!z.n.external_user_feedback,'N')
  need(z.o.ordinary_admissions===6&&!z.o.automatic_adoption&&!z.o.manual_admission&&z.o.test_signing_identities,'O')
  need(!z.p.production_authority&&!z.p.active_writer_credits&&z.p.credit_after_host_released_ledger,'P')
  need(z.q.regressions===3&&z.q.improvements===0&&!z.q.automatic_promotion,'Q')
  need(z.r.third_restoration_better===z.r.permanent_parent_better&&z.r.permanent_parent_better===3&&!z.r.automatic_promotion,'R')
  need(z.s.passing_sizes.length===0&&!z.s.autonomous_adoption,'S')
  return {commits,source_sha256:blobs,modules:Object.keys(main).length,sources,mixed,changed_from_baseline:edits,
    family_count:families.length,role_count:roles.length,modes,cartesian:77,accepted:17,denied:60,matrix,
    tested_refusal:{role:'Prediction/Predictor',paths:['TemporalTraceConfigV2','Mixed(TemporalTraceConfigV2)'],
      reply_variants:2,owner_states:['after two commits','after reopen'],expected_pre_dispatch_errors:8},
    ordinary:{patch_files:ordinary.length,study_files:study.length,typed_entry_references:0,manual_one_admit:z.o.manual_admission,
      admissions:z.o.ordinary_admissions,credit_after_release:z.p.credit_after_host_released_ledger,
      regressions:z.q.regressions,parent_better:z.r.permanent_parent_better,passing_sizes:z.s.passing_sizes},
    executed_rust:false,qualification:false}
}
if(require.main===module){
  const fs=require('node:fs')
  const path=require('node:path')
  const crypto=require('node:crypto')
  const [main,base,patch,study]=process.argv.slice(2)
  if(!study)throw Error('Expected four fixed checkouts')
  const roots={main,base,patch,study}
  const read=(group,key)=>fs.readFileSync(path.resolve(roots[group],key),'utf8')
  const digest=str=>crypto.createHash('sha256').update(str,'utf8').digest('hex')
  process.stdout.write(JSON.stringify(audit(read,digest),null,2)+'\n')
}
