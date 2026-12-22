function checkFixedCContinuationEvidence(blobs,I,applyOne){
 let checks=0;const need=(ok,m)=>{checks++;if(!ok)throw Error(m);},norm=x=>Array.isArray(x)?x.map(norm):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,norm(x[k])])):x,eq=(a,b)=>JSON.stringify(norm(a))===JSON.stringify(norm(b)),jb=x=>JSON.stringify(norm(x))+"\n",pure=x=>({bytes:x.bytes,sha256:x.sha256});
 const get=id=>{const s=blobs[id];need(typeof s==="string"&&I.pinText(s).git_blob===id,"whole ordinary Git blob "+id);return s;},J=id=>JSON.parse(get(id)),pin=id=>pure(I.pinText(get(id)));
 const original=J("07649f0e1ca7fd3daf5fa73841aabb075f8b68b1"),p5=J("5dc8fec446c2be9533fe872ee451359a05985246"),d4=J("50edac1ae1a68a9e922eafe1d00f316693795cbd"),d5=J("2fb1c37964af448f715ad3f24598a5b33d898319");
 const m4=J("1118b206c984804c9bd483ce418ad46e12a82505"),m5=J("300558e22a92514ca1b7f99b2b066103c92bafa3"),s4=J("f31ebca61ca20ad04eaa98413fef0d3ed869b371"),s5=J("c838ae9e4e7fb582cc5950234989674db29fa10e");
 const pre160=J("bde84bd6a51d3e7992d03e7843f555cc46c729f6"),pre272=J("e651ed47d514279e983dbae614c04f7e6938ba4c"),pr4=J("dc7a1eac2f052c9135da45900567fbbfbc0e297f"),pr5=J("6979d46cd0af8bbaaafe1c05e889a6338d7f6ada"),f4=J("5760984e5a93ce587653c1255f9dd6a911bd149c"),f5=J("e497b75c8a25d8c56e5ad77c4a1c5d15fbe34362");
 const sequence=n=>Array.from({length:n},(_,i)=>i),c20=sequence(20),c305=sequence(305),p4=JSON.parse(JSON.stringify(original));
 need(jb(original)===get("07649f0e1ca7fd3daf5fa73841aabb075f8b68b1")&&jb(p5)===get("5dc8fec446c2be9533fe872ee451359a05985246"),"canonical complete saved prepared inputs");
 need(eq(d4.transport_changes.map(x=>x.batch_index),c20.slice(10)),"exact ten v3-to-v4 request changes");
 for(const change of d4.transport_changes){
  const i=change.batch_index,r=p4.batches[i],dir=pr4.remote_root+"/construct/construct_"+String(i).padStart(2,"0");
  need(eq(change.before_batch,r.batch)&&eq(change.before_declaration,r.declaration)&&eq(change.before_transport_archive,r.private_protocol.archive)&&change.before_request===r.request_id,"all old transport pins bound "+i);
  need(eq(change.scientific_payload,pure(r.private_inventory.find(x=>x.name==="PAYLOAD.zip"))),"unchanged original scientific payload identity "+i);
  r.request_id=change.after_request;r.batch=change.after_batch;r.batch_path=dir+"/BATCH.json";r.declaration=change.after_declaration;r.declaration_path=dir+"/PRIVATE_INPUT_MANIFEST.json";
  Object.assign(r.private_inventory.find(x=>x.name==="BATCH.json"),r.batch);r.private_protocol.archive=change.after_transport_archive;
  for(const [flag,value]of [["--request-id",r.request_id],["--source",pr4.remote_root+"/construct/stage_entry.py"],["--private-input-manifest",r.declaration_path]]){need(r.plan_argv.filter(x=>x===flag).length===1,"unique original plan flag");r.plan_argv[r.plan_argv.indexOf(flag)+1]=value;}
 }
 p4.source_manifest=d4.new_manifest;p4.resource_continuation={schema:"fixed-c-resource-envelope-v4",resource_batch_map:d4.map,original_prepared_index:d4.parent_prepared_index,parent_preparation_counts_and_timing_are_historical:true,first160_reused_without_reexecution:true,all_scientific_payload_bytes_unchanged:true,actual_input_Batch_change:"request_id metadata only on original batches10..19",all_new_router_calls_unstarted:true,all305_seal_required_before_any_audit:true,predicted_transport_archive_to_be_checked_by_official_plan:true};
 const p4raw=jb(p4),p4pin=pure(I.pinText(p4raw));
 need(p4raw===get("c163fdd28cef25eb4b79021ad3c140ba343b3ee0")&&eq(p4pin,d4.new_prepared_index)&&eq(p4pin,d5.parent_prepared_index),"independent full44148-byte v4 preimage reconstruction matches all immutable pins");
 need(eq(p4.batches.slice(0,10),original.batches.slice(0,10)),"all ten first160 prepared rows fully identical");
 need(eq(p4.batches.map((r,i)=>eq(r,p5.batches[i])?null:i).filter(x=>x!==null),[17]),"exactly c17 whole prepared row changes between v4/v5");
 need(eq(d5.changed_prepared_rows,[17])&&eq(d5.unchanged_prepared_rows,c20.filter(i=>i!==17)),"saved changed-row declarations match actual full rows");
 need(eq(d5.c17_before_batch,p4.batches[17].batch)&&eq(d5.c17_after_batch,p5.batches[17].batch)&&eq(d5.c17_before_declaration,p4.batches[17].declaration)&&eq(d5.c17_after_declaration,p5.batches[17].declaration),"exact c17 old/new batch and declaration bindings");
 need(eq(d5.c17_before_private_protocol,p4.batches[17].private_protocol)&&eq(d5.c17_after_private_protocol,p5.batches[17].private_protocol),"exact c17 original complete process envelopes");
 for(const [prepared,mapping]of [[p4,m4],[p5,m5]]){
  need(prepared.exact_case_count===305&&prepared.phase==="construct"&&prepared.input_role==="candidate_files"&&prepared.global_seal===null,"construction, not independent-law or released global result");
  need(eq(prepared.batches.map(r=>r.batch_index),c20)&&eq(prepared.batches.flatMap(r=>r.cases),c305),"complete unfiltered twenty-batch 305-case axis");
  need(eq(mapping.construct.map(r=>r.batch_index),c20)&&eq(mapping.audit.map(r=>r.batch_index),c20),"full construct/audit mapping axes");
  need(new Set([...mapping.construct,...mapping.audit].map(r=>r.actual_request_id)).size===40,"all forty selected request identities unique");
  for(let i=0;i<20;i++){
   const row=prepared.batches[i],ref=original.batches[i],mr=mapping.construct[i];
   need(row.dispatch_attempts===0&&row.account_binding_verified===false,"prepared row records no live runtime check or dispatch "+i);
   need(eq(row.cases,ref.cases)&&row.cases.length===(i===19?1:16),"same complete case order "+i);
   need(eq(pure(I.pinText(jb(row))),mr.prepared_row)&&mr.actual_request_id===row.request_id,"exact saved prepared-row bytes "+i);
   need(eq(mr.scientific_batch,ref.batch)&&eq(mr.cases,ref.cases)&&mr.original_scientific_request_id===ref.request_id,"unchanged scientific batch provenance "+i);
   need(eq(row.private_inventory.filter(r=>r.name!=="BATCH.json"),ref.private_inventory.filter(r=>r.name!=="BATCH.json")),"CODE and PAYLOAD identities unchanged "+i);
   need(eq(pure(row.private_inventory.find(r=>r.name==="PAYLOAD.zip")),mr.scientific_payload),"map matches actual unchanged payload identity "+i);
   need(eq(row.private_protocol.process_profile,ref.private_protocol.process_profile)&&row.private_protocol.protocol_sha256===ref.private_protocol.protocol_sha256,"all original resource/process/private protocol fields unchanged "+i);
   need(eq(pure(row.private_inventory.find(r=>r.name==="BATCH.json")),row.batch),"private batch identity "+i);
  }
 }
 need(eq(m4.audit,m5.audit)&&eq(p4.batches[18],p5.batches[18])&&eq(p4.batches[19],p5.batches[19]),"audit IDs and never-started r4 c18/c19 fully retained");
 need(eq(m4.scientific_modules,m5.scientific_modules)&&eq(s4.modules,s5.modules)&&eq(s4.modules,d4.scientific_modules_unchanged)&&eq(s4.modules,d5.scientific_modules),"all six scientific-module identity declarations unchanged");
 need(eq(s4.entry,s5.entry)&&eq(s4.code_zip,s5.code_zip)&&eq(s4.entry,original.entry)&&eq(s4.code_zip,original.code_zip),"scientific stage and CODE identities unchanged");
 const roles=["artifact_manifest","dispatch_payload","input_attestation","remote_status","resources","result","router_record","stderr","stdout"];
 const prefixStats=[];
 for(const [prefix,count]of [[pre160,10],[pre272,17]]){
  need(prefix.schema==="fixed-c-prefix-reuse-manifest-v1"&&prefix.worlds===count*16&&prefix.batches.length===count,"exact saved prefix size");
  need(prefix.no_inner_candidate_decoding===true&&prefix.Actor===0&&prefix.LP===0&&prefix.DP===0,"prefix exporter claims metadata only");
  need(new Set(prefix.batches.map(r=>r.job_id)).size===count,"no duplicated original scientific job in prefix");
  let eta=0,members=0;
  for(let i=0;i<count;i++){
   const row=prefix.batches[i],expectedRequest=(i<10?"wsp0b80-fixedc-305-v2-c":"wsp0b80-fixedc-305-r4-c")+String(i).padStart(2,"0");
   need(row.batch_index===i&&row.cases===16&&row.request_id===expectedRequest,"original prefix request/index axis "+i);
   need(eq(Object.keys(row.raw_formal_receipts).sort(),roles)&&eq(row.artifact,row.raw_formal_receipts.result),"all nine raw roles/result identity "+i);
   for(const [name,p]of Object.entries(row.raw_formal_receipts))need(Number.isSafeInteger(p.bytes)&&p.bytes>=0&&/^[a-f0-9]{64}$/.test(p.sha256),"well-formed retained role pin "+i+"/"+name);
   const expectedNames=[...sequence(16).map(k=>"cases/"+String(16*i+k).padStart(3,"0")+".json.gz"),"BATCH_RESULT.json"];
   need(eq(row.members.map(r=>r.name).sort(),expectedNames.sort())&&new Set(row.members.map(r=>r.name)).size===17,"all original sixteen case members plus batch report "+i);
   for(const m of row.members){need(Number.isSafeInteger(m.bytes)&&m.bytes>0&&m.bytes<7*2**19&&/^[a-f0-9]{64}$/.test(m.sha256),"complete member pin "+i+"/"+m.name);members++;}
   need(row.artifact.bytes===22+row.members.reduce((n,m)=>n+m.bytes+76+2*I.utf8(m.name).length,0),"stored ZIP complete length matches declared complete member set "+i);
   const counters=row.original_counts;
   for(const [key,v]of Object.entries(counters))need(Number.isSafeInteger(v)&&v>=0,"nonnegative integer historical counter "+key);
   need(counters.Actor===0&&counters.Bellman_max_DP===0&&counters.new_worlds===0&&counters.history_forward_requested===0&&counters.history_forward_completed===0&&counters.history_policy_audits===0&&counters.sealed_candidate_JSON_decodes===0,"no Actor/max-DP/history/audit-law work claimed by original construction "+i);
   need(counters.fixed_path_forward_requested===16&&counters.fixed_path_forward_completed===16&&counters.eta_requested===counters.eta_returned&&counters.eta_returned===counters.eta_verified,"complete retained path/eta construction counters "+i);
   eta+=counters.eta_verified;
  }
  prefixStats.push({batches:count,cases:16*count,members,historical_eta_verified:eta,complete_raw_role_pin_sets:count,original_payloads_redecoded_by_this_checker:false});
 }
 need(eq(pre160.batches,pre272.batches.slice(0,10)),"all first160 original receipt/member/counter records exactly retained in prefix272");
 need(prefixStats[1].historical_eta_verified===942,"272 prefix actual historical eta sum942");
 const retirements=[];
 for(const [id,row]of [["67116dc305fea473cf205a7f651f54a3986f1b96",original.batches[10]],["e503b7747d244580f14ccad42e4d08f6de216c0f",p4.batches[17]]]){
  const wrapper=J(id),r=wrapper.result,o=r.receipts.provision_observation,a=o.allocation_reconciliation;
  need(wrapper.ok===true&&r.state==="REJECTED"&&r.request_id===row.request_id&&!r.adapter_job_id,"original request retired before adapter job");
  need(eq(Object.keys(r.effects),["allocate"])&&r.effects.allocate.status==="unknown"&&o.phase==="allocation_absent"&&o.runtime_submit_attempts===1&&o.kernel_submit_attempts===0,"allocation-only attempt, no scientific kernel submit");
  need(r.outcome.compute_succeeded===false&&r.outcome.original_request_must_not_be_replayed===true&&r.outcome.historical_allocation_outcome==="unknown","retirement is neither success nor erased unknown history");
  need(a.current_allocation_absence_verified===true&&a.original_request_must_not_be_replayed===true&&a.future_allocation_impossibility_proven===false&&a.atomic_provider_snapshot===false&&a.historical_allocation_outcome==="unknown","exact limited non-atomic absence conclusion");
  const obs=o.allocation_absence_observations.observations;
  need(obs.length===2&&obs[0].scope_sha256===obs[1].scope_sha256&&eq(obs[0].scope,obs[1].scope)&&obs[0].observed_at<obs[1].observed_at,"two ordered observations of same frozen scope");
  for(const v of obs)need(v.account_identity_verified===true&&v.notebook_identity_verified===true&&v.request_spec_bound===true&&v.assignment_list_count===0&&v.consumption_assignment_count===0,"typed same-account absence observation");
  need(eq(r.intent.private_input_files,row.private_inventory)&&eq(r.intent.colab_private_input_protocol,row.private_protocol)&&r.intent.private_input_manifest_sha256===row.declaration.sha256&&r.intent.source_sha256===original.entry.sha256,"retired intent binds exactly to original complete prepared row");
  need(r.intent.private_input_total_bytes===row.private_inventory.reduce((n,v)=>n+v.bytes,0)&&r.intent.timeout===60,"retired complete byte count and original timeout");
  need(!m5.construct.some(x=>x.actual_request_id===r.request_id),"no retired request appears in v5 selected scientific mapping");
  retirements.push({request_id:r.request_id,historical_allocation_outcome:"unknown",runtime_submit_attempts:1,kernel_submit_attempts:0,original_request_must_not_be_replayed:true});
 }
 need(eq(m4.c10_retirement,pin("67116dc305fea473cf205a7f651f54a3986f1b96"))&&eq(m5.c10_retirement,m4.c10_retirement)&&eq(m5.c17_retirement,pin("e503b7747d244580f14ccad42e4d08f6de216c0f")),"both original retirement full-record pins retained");
 const verify=J("857e76c181262b8c8b07bed139c72c824a1c9eb6"),completion=J("4b7d8436a2fa1affebfb18bb717c27562fa41832"),prov=J("91853e7a2d667074c5b4a237d5a7be8f40e5ef86"),admission=J("7a93dc3749fba28ab788bfaf556e29a5413d99ea"),rootAdmission=J("f1a901acdbd655666edf8ee69b42d102409b24e1"),inputPins=J("398d71b45e29725b4b607126b13c4e9825d4b2ef");
 need(eq(completion.verified,pin("857e76c181262b8c8b07bed139c72c824a1c9eb6"))&&eq(pre272.batches[10].verified,completion.verified),"actual completed c10 verifier bound into272 prefix");
 need(verify.batch_index===10&&verify.cases===16&&eq(verify.outcomes,{OPTIMAL:16})&&verify.all_required_original_seal_checks_passed===true&&verify.own_runtime_released===true,"retained c10 original sixteen fixed-C optimal results and release verification");
 need(eq(verify.prepared_index,p4pin)&&eq(verify.source_manifest,pin("f31ebca61ca20ad04eaa98413fef0d3ed869b371")),"c10 binds exact reconstructed v4 index and actual source manifest");
 need(eq(verify.binding.raw_receipt_pins,pre272.batches[10].raw_formal_receipts)&&eq(verify.artifact,pre272.batches[10].artifact)&&eq(verify.original_counts,pre272.batches[10].original_counts),"all c10 original receipt pins/artifact/counters exact");
 need(verify.global_seal_not_created===true&&verify.independent_law_not_released===true&&verify.new_Actor===0&&verify.new_LP===0&&verify.new_DP===0,"c10 receipt verification makes no global/law/new-compute claim");
 need(completion.scientific_or_provider_calls===0&&completion.original_scientific_job_reused===true&&completion.original_failed_export_retained===true,"c10 receipt completion did not replay scientific work");
 need(prov.dispatch_payload_reconstructed===true&&prov.original_dispatch_payload_file_exists===false&&prov.ledger_mode==="read-only transaction"&&prov.original_status_string===true&&prov.original_manifest_string===true,"explicit reconstructed dispatch versus original ledger/status/manifest provenance");
 need(prov.no_adapter_or_scientific_execution===true&&prov.no_ledger_or_profile_mutation===true&&prov.original_ledger_payload_sha256===prov.submission_request_sha256,"no exporter mutation or new scientific execution claimed");
 need(prov.item.sha256===verify.receipt_item.sha256&&prov.item.bytes===verify.receipt_item.bytes&&prov.job_id===verify.binding.job_id&&prov.request_id===verify.request_id&&completion.adapter_job_id===prov.job_id,"same original completed c10 identity and physical item pin");
 need(rootAdmission.protocol_sha256===pin("7a93dc3749fba28ab788bfaf556e29a5413d99ea").sha256&&rootAdmission.c10_scientific_reexecution_forbidden===true&&rootAdmission.future_runner_automatic_admission_forbidden===true,"specific source admission; no automatic future admission");
 need(eq(inputPins.source_files_checked,admission.source_files)&&inputPins.exporter_exact_two_constant_replacement_only===true&&inputPins.science_or_exporter_executions===0,"stored source review metadata bound; not a new review of missing external member bodies");
 const adapterDiff=pin("c7cd23cd534572f29cb89a0ef8d7c23a10c16c8c"),runnerDiff=pin("911d239df1caceaf54d3bf874f0f8e354706f432");
 need(eq(pure(admission.source_files.find(x=>x.name==="actual_source/hepta_colab.py.diff")),adapterDiff)&&eq(pure(admission.source_files.find(x=>x.name==="actual_source/remote_runner.py.diff")),runnerDiff),"actual two retained release diff files bound");
 const helper4={"continue_audit_once.py":"143cb1e1e3bc624e3346b76f04649e1795ec2b88","continue_construct_once.py":"946bebc1e119f714ac965becca990e41d203810d","export_formal_receipts.py":"4581a42096a3697f5cc7ae2af3b68aefcbc9593c","seal_construct_once.py":"ebc37a9b7d200342709b1bec06bde3974dd11d24","verify_audit_batch.py":"807452eba52b0902ad2eeb73ec85a2d20d1666fe","verify_construct_batch.py":"8811049e18ab075af5e8cfc7b8236abf877dff63"};
 const helper5={"continue_audit_once.py":"7e5e130e7bce09e4e596a9cbd2cc34654ed4e8f6","continue_construct_remaining33_once.py":"635f91a34075c81252a6f2cbd1dfab4a8e884d95","export_formal_receipts_registered_runner_v1.py":"1b2da685b0fae97781a09989df8f699b63e4f2c6","seal_construct_once.py":"42d9aa7ef44b8ac0c0761c35b2dddb55f40748e3","verify_audit_batch.py":"ed7ccbec80390ec4bc578194e811f0fe31c0bc69"};
 for(const [name,id]of Object.entries(helper4))need(eq(pr4.helper_sources[name],pin(id)),"all actual v4 helper source bytes bound "+name);
 for(const [name,id]of Object.entries(helper5))need(eq(pr5.helper_sources[name],pin(id)),"actual retained v5 helper source bytes bound "+name);
 function replaceOnce(s,a,b){need(s.split(a).length===2,"unique literal source substitution");return s.replace(a,b);}
 let v5Verifier=replaceOnce(get(helper4["verify_construct_batch.py"]),pr4.source_manifest.sha256,pr5.source_manifest.sha256);
 v5Verifier=replaceOnce(v5Verifier,pr4.prepared_index.sha256,pr5.prepared_index.sha256);
 need(eq(pure(I.pinText(v5Verifier)),pr5.helper_sources["verify_construct_batch.py"]),"two-literal complete v5 construct verifier reconstruction matches declared source pin");
 need(eq(d4.preparation_source,pin("00b1a6276e6a15ef75559f3b40abeed7b9bbf311"))&&eq(d5.preparation_source,pin("3e987c71d86f83c62d0c032946bb3610da773fbd"))&&eq(d4.template,pin("3b257a190cf7444a7222ffdee3eddb3299dd7f88")),"actual metadata preparers and template frozen identities");
 for(const [version,protocol,freeze,prepared,source,mapId,sourceId,protocolId]of [
  [4,pr4,f4,p4,s4,"1118b206c984804c9bd483ce418ad46e12a82505","f31ebca61ca20ad04eaa98413fef0d3ed869b371","dc7a1eac2f052c9135da45900567fbbfbc0e297f"],
  [5,pr5,f5,p5,s5,"300558e22a92514ca1b7f99b2b066103c92bafa3","c838ae9e4e7fb582cc5950234989674db29fa10e","6979d46cd0af8bbaaafe1c05e889a6338d7f6ada"]]){
  need(eq(protocol.source_manifest,pin(sourceId))&&eq(protocol.resource_batch_map,pin(mapId))&&eq(protocol.prepared_index,pure(I.pinText(jb(prepared)))),"complete protocol pin triangle "+version);
  need(eq(freeze.protocol,pin(protocolId))&&eq(freeze.source_manifest,pin(sourceId))&&eq(freeze.map,pin(mapId))&&eq(freeze.prepared_index,protocol.prepared_index),"whole preparation receipt binds exact frozen protocol "+version);
  need(protocol.status==="PREPARED_AWAITING_ROOT_REVIEW_NO_PROVIDER_CALLS"&&protocol.no_production_NDU_or_original196_weight_equivalence_claim===true&&protocol.no_automatic_retry===true&&protocol.no_account_rotation===true,"metadata frozen plan has no global/model equivalence claim "+version);
  need(prepared.resource_continuation.parent_preparation_counts_and_timing_are_historical===true&&prepared.resource_continuation.all305_seal_required_before_any_audit===true&&prepared.resource_continuation.all_new_router_calls_unstarted===true,"historical preparation labels not evidence of current job status "+version);
  need(eq(protocol.official_private_profile,original.batches[0].private_protocol.process_profile)&&protocol.official_private_profile.aggregate_memory_or_CPU_quota_claimed===false&&protocol.official_private_profile.cgroup_enforced===false,"original per-process profile; no aggregate enforcement claim "+version);
  need(new Set(source.files.map(r=>r.name)).size===source.files.length,"source manifest has unique full relative names "+version);
  for(const row of source.files)need(!row.name.startsWith("/")&&!row.name.split("/").includes("..")&&Number.isSafeInteger(row.bytes)&&row.bytes>0&&/^[a-f0-9]{64}$/.test(row.sha256),"bounded immutable source/reference entry "+version+"/"+row.name);
  for(const [name,p]of Object.entries(source.modules)){const r=source.files.filter(x=>x.name===name+".py");need(r.length===1&&eq(pure(r[0]),p),"six exact module identity declarations "+version+"/"+name);}
 }
 need(eq(pr4.new_construct_indices,c20.slice(10))&&eq(pr5.new_construct_indices,[17,18,19])&&eq(pr4.reused_construct_indices,sequence(10))&&eq(pr5.reused_construct_indices,sequence(17)),"160 then272 reuse and remaining145 then33 exact axes");
 need(eq(pr4.remaining_cloud_scientific_calls,{construct:10,audit:20})&&eq(pr5.remaining_cloud_scientific_calls,{construct:3,audit:20}),"remaining calls are declared future work, not current successful results");
 need(pr4.output_quality_not_claimed_from_partial160===true&&pr5.output_quality_not_claimed_from_partial272===true&&pr4.no_independent_law_read_before_complete_global_seal===true&&pr5.no_independent_law_release_before_global_seal===true,"no partial quality or early independent-law claim");
 need(eq(pr4.unchanged_metadata_limits,pr5.metadata_limits)&&eq(pr5.approved_receipt_source_amendment,pin("7a93dc3749fba28ab788bfaf556e29a5413d99ea")),"metadata limits and specific receipt amendment unchanged");
 const deltas=J("38136f0469ebfdf14cd54d3b06170536e8a97a59");
 need(deltas.length===10,"ten complete reviewed source derivations");
 for(const d of deltas){const before=get(d.before.git_blob),after=get(d.after.git_blob);need(eq(I.pinText(before),d.before)&&eq(I.pinText(after),d.after),"full source identity for exact review "+d.name);need(applyOne(before,d.patch)===after,"full diff reconstruction "+d.name);}
 const exporter=get("1b2da685b0fae97781a09989df8f699b63e4f2c6");
 need(exporter.includes('ADAPTER = "'+admission.admitted_actual_release.adapter_sha256+'"')&&exporter.includes('RUNNER = "'+admission.admitted_actual_release.runner_sha256+'"'),"exporter accepts exactly admitted actual release constants");
 need(prov.source_pins["hepta_colab.py"].sha256===admission.admitted_actual_release.adapter_sha256&&prov.source_pins["remote_runner.py"].sha256===admission.admitted_actual_release.runner_sha256,"actual retained exporter provenance binds admitted source release");
 const dExport=deltas.find(d=>d.name==="export amended");need(dExport.add===2&&dExport.del===2,"exporter amendment exactly two constants; payload reconstruction untouched");
 const oldDriver=get("915014b8218f7b92b73f66ad4b8cddfed1c6bbe3"),driver4=get("946bebc1e119f714ac965becca990e41d203810d");
 need(oldDriver.includes("complete_stdout_stderr=True, retries=0")&&driver4.includes("complete_stdout_stderr=(state == 'PROCESS_RETURNED'), prefix_only=(state != 'PROCESS_RETURNED'), retries=0"),"historical timeout-completeness flag defect is corrected by v4 source");
 return {schema:"hepta.R23.fixed-C-continuation.saved-evidence-check.v1",checks,passed:true,source_derivations_checked:10,source_semantic_review_is_manual:true,full_v4_prepared_reconstruction:I.pinText(p4raw),reconstructed_v5_construct_verifier:I.pinText(v5Verifier),prepared_case_axis:305,construction_batches:20,audit_requests:20,first160_full_prepared_rows_retained:10,v4_to_v5_changed_prepared_rows:[17],prefix_stats:prefixStats,retired_original_requests:retirements,c10_retained_verifier:{cases:16,outcomes:{OPTIMAL:16},scientific_or_provider_calls_in_receipt_completion:0,global_seal_not_created:true,independent_law_not_released:true},limitations:["Original CODE/PAYLOAD identities and raw artifact/member pin lists are checked; this checker does not fetch or decode all referenced 272 scientific case bodies or remote ledger rows.","No actual current allocation observation, no cloud work, no LP/DP/Actor/model, no aggregate independent-law quality validation.","OPTIMAL in retained c10 evidence is fixed-C candidate-domain status, not global NDU/shared-parameter or original196-equivalence proof.","Historical first driver marks timeout prefixes complete; v4 corrects that label. Legacy PIPE capture and some pre-size/read_bytes helpers are not qualified bounded-capture products."],new_native_runs:0,Python_execution:false,H_calls:0,refs_changed:false,all_repository_audit_complete:false};
}
