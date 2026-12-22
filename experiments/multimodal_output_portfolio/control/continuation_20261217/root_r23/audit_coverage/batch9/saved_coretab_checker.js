function checkCoretabSavedResults(blobs,I,decodePinnedZlibBase64) {
 let checks=0; const need=(v,m)=>{checks++;if(!v)throw Error(m);};
 const read=sha=>{const raw=blobs[sha];need(typeof raw==="string"&&I.pinText(raw).git_blob===sha,"input blob "+sha);return raw;};
 const json=sha=>JSON.parse(read(sha));
 const bytepin=b=>{const h=I.utf8("blob "+b.length+"\0"),x=new Uint8Array(h.length+b.length);x.set(h);x.set(b,h.length);return {bytes:b.length,sha256:I.sha256(b),git_blob:I.sha1(x)};};
 const utf8=b=>decodeURIComponent(Array.from(b,v=>"%"+v.toString(16).padStart(2,"0")).join(""));
 const canonical=v=>v===null?"null":Array.isArray(v)?"["+v.map(canonical).join(",")+"]":typeof v==="object"?"{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canonical(v[k])).join(",")+"}":JSON.stringify(v);
 const source=read("4325beb77fbf26bbd26c551651034afb30da2f7f");
 const match=source.match(/^PAYLOAD_BASE64 = '([A-Za-z0-9+/=]+)'$/m);need(!!match,"one literal payload");
 need((source.match(/^PAYLOAD_BASE64 = /gm)||[]).length===1,"unique literal");
 const d=decodePinnedZlibBase64(match[1],512<<10,I);
 need(d.compressed.length===140585&&d.compressed_sha256==="a07cefbd73db1405a45e58c69d04808ee93e6e51c28c8494ab5eee971c96ed58","compressed identity");
 need(d.raw.length===256644&&d.payload_sha256==="7576b691acf0c3009440eb2cb23c10dc6f853044867cb6221486e98b0cca09d3","expanded identity");
 need(utf8(d.raw)===read("99d5fbd6c342c8425cfc95d2fe49ece775128e5e"),"retained expanded original");
 const payload=JSON.parse(utf8(d.raw)), members={};
 need(payload.schema==="hepta.coretab.cloud-fixed-payload.v1"&&payload.files.length===19,"19 fixed members");
 for(const f of payload.files){
  need(typeof f.path==="string"&&!f.path.startsWith("/")&&!f.path.split("/").some(p=>!p||p===".."||p===".")&&!Object.hasOwn(members,f.path),"canonical unique member");
  const b=d.unbase64(f.base64,512<<10),p=bytepin(b);
  need(p.bytes===f.bytes&&p.sha256===f.sha256,"member bytes "+f.path);
  members[f.path]={raw:b,pin:p};
 }
 const protocol=JSON.parse(utf8(members["PROTOCOL.json"].raw)), inputs=JSON.parse(utf8(members["inputs/INPUT_MANIFEST.json"].raw));
 need(members["PROTOCOL.json"].pin.sha256==="438c68918c36f1d9d16018fe82f59aca192e7545f10dc8999c23a6b38f2483fa","protocol original");
 need(protocol.status==="FROZEN_APPROVED_ONCE"&&protocol.reference_mode==="OFFICIAL_COMPATIBLE"&&protocol.route.qualified===true,"frozen preselected route");
 need(members["run_fixture_once.py"].pin.bytes===protocol.source_bytes&&members["run_fixture_once.py"].pin.sha256===protocol.source_sha256,"science source identity");
 need(members["inputs/INPUT_MANIFEST.json"].pin.bytes===protocol.input_manifest_bytes&&members["inputs/INPUT_MANIFEST.json"].pin.sha256===protocol.input_manifest_sha256,"input manifest identity");
 need(inputs.files.length===16&&protocol.input_files===16&&inputs.files.reduce((a,f)=>a+f.bytes,0)===protocol.input_bytes&&protocol.input_bytes===148056,"input sum");
 for(const f of inputs.files){const p=members["inputs/"+f.path]?.pin;need(p&&p.bytes===f.bytes&&p.sha256===f.sha256,"manifest member "+f.path);}
 const payloadManifest=json("53229a2e7928969e57577b5fb77b718632cd2ef5");
 need(canonical(payloadManifest.files)===canonical(payload.files.map(({path,bytes,sha256})=>({path,bytes,sha256}))),"original payload manifest entire list");
 need(payloadManifest.source_sha256===I.pinText(source).sha256&&payloadManifest.source_bytes===I.pinText(source).bytes&&payloadManifest.payload_sha256===d.payload_sha256&&payloadManifest.compressed_payload_sha256===d.compressed_sha256,"manifest envelope pins");
 function npy(name,maximum){
  const b=members[name].raw;need(b.length===3461&&Array.from(b.slice(0,10)).join(",")==="147,78,85,77,80,89,1,0,118,0","fixed NPY 1 header "+name);
  need(String.fromCharCode(...b.slice(10,128)).trim()==="{'descr': '|i1', 'fortran_order': False, 'shape': (3333,), }","fixed signed byte vector "+name);
  const a=Array.from(b.slice(128));for(const v of a)need(v<=maximum,"NPY label/fold range "+name);return a;
 }
 const labels=npy("inputs/fixture/y.npy",1),folds=npy("inputs/fixture/folds.npy",4);
 const transport=json("63ffcf370e7616b97ebcb0661c5a9e989b92d9f2");
 need(transport.commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&transport.files.length===6,"fixed binary transport scope");
 const outputs=json("74a3033189d8c711082147f10964f0c19013d3ab");
 const om=outputs.files;need(om&&Object.keys(om).length===48&&outputs.manifest_excludes_itself===true,"48 original manifest entries");
 const responses={};for(const f of transport.files){need(!responses[f.path]&&f.encoding==="base64","unique base64 response");responses[f.path]=f;}
 const got=responses["OOF_LOGITS.f64le"],oof=d.unbase64(got.content.replace(/[\r\n]/g,""),100000),op=bytepin(oof);
 need(op.git_blob===got.git_blob&&op.bytes===26664&&op.sha256===om[got.path].sha256&&op.bytes===om[got.path].bytes,"direct exact OOF bytes");
 const dv=new DataView(oof.buffer,oof.byteOffset,oof.byteLength),scores=Array.from({length:3333},(_,i)=>dv.getFloat64(i*8,true));for(const x of scores)need(Number.isFinite(x),"finite saved score");
 function auc(indices){
  const positives=indices.filter(i=>labels[i]===1),negatives=indices.filter(i=>labels[i]===0);
  need(positives.length>0&&negatives.length>0,"nondegenerate AUC");
  let wins=0,ties=0;for(const i of positives)for(const j of negatives){if(scores[i]>scores[j])wins++;else if(scores[i]===scores[j])ties++;}
  const ordered=indices.slice().sort((a,b)=>scores[a]-scores[b]);let rankTwice=0;
  for(let j=0;j<ordered.length;){let end=j+1;while(end<ordered.length&&scores[ordered[end]]===scores[ordered[j]])end++;let p=0;for(let z=j;z<end;z++)p+=labels[ordered[z]];rankTwice+=p*(j+1+end);j=end;}
  const numerator=2*wins+ties,denominator=2*positives.length*negatives.length;
  need(Number.isSafeInteger(numerator)&&Number.isSafeInteger(denominator)&&rankTwice-positives.length*(positives.length+1)===numerator,"independent pair-count and average-rank equality");
  const gcd=(a,b)=>b?gcd(b,a%b):a,g=gcd(BigInt(numerator),BigInt(denominator));
  return {rows:indices.length,positive:positives.length,negative:negatives.length,wins,ties,numerator,denominator,reduced_numerator:String(BigInt(numerator)/g),reduced_denominator:String(BigInt(denominator)/g),auc:numerator/denominator};
 }
 const originalBinaryRecovery=json("7141118c34e0e271bc60a00e36da5d41ca00149d"),recovered={};
 need(originalBinaryRecovery.schema==="hepta.git-binary-transport-recovery.v1"&&originalBinaryRecovery.files.length===13,"original lossless transport supplement");
 for(const f of originalBinaryRecovery.files){
  need(f.encoding==="base64"&&f.path.startsWith("replay/outputs/")&&!recovered[f.path],"unique original recovery member");
  const b=d.unbase64(f.content,100000),p=bytepin(b),entry=om[f.path.slice("replay/outputs/".length)];
  need(p.bytes===f.bytes&&p.git_blob===f.sha&&p.sha256===f.sha256&&entry.bytes===p.bytes&&entry.sha256===p.sha256,"entire original recovery member pin");
  recovered[f.path]=b;
 }
 read("e9afca161e7764b658896456b66bd7466b034720");
 const binary=[],byFold=[];
 for(let k=0;k<5;k++){
  const ids=folds.flatMap((v,i)=>v===k?[i]:[]),b=new Uint8Array(ids.length*8),name="FOLD_"+k+"_LOGITS.f64le",f=responses[name];
  for(let j=0;j<ids.length;j++)b.set(oof.slice(ids[j]*8,ids[j]*8+8),j*8);
  const p=bytepin(b);need(p.git_blob===f.git_blob&&p.bytes===f.bytes&&p.bytes===om[name].bytes&&p.sha256===om[name].sha256,"entire saved fold equals OOF selected bytes "+k);
  const returned=d.unbase64(f.content.replace(/[\r\n]/g,""),100000),rp=bytepin(returned);let recoding=null;
  if(rp.git_blob===p.git_blob){need(returned.length===b.length&&returned.every((x,i)=>x===b[i]),"direct fold bytes "+k);}
  else {
   const archived=recovered["replay/outputs/"+name];need(archived&&archived.length===b.length&&archived.every((v,i)=>v===b[i]),"original lossless recovery exactly equals independently derived OOF slice");
   const chars=[...utf8(returned)],forward=new Map(),reverse=new Map();need(chars.length===b.length,"one Unicode point per original byte");
   for(let i=0;i<b.length;i++){const c=chars[i].codePointAt(0),v=b[i];if(forward.has(v))need(forward.get(v)===c,"consistent byte recoding");else forward.set(v,c);if(reverse.has(c))need(reverse.get(c)===v,"injective observed recoding");else reverse.set(c,v);}
   const restored=Uint8Array.from(chars,c=>reverse.get(c.codePointAt(0)));need(bytepin(restored).git_blob===p.git_blob&&bytepin(restored).sha256===p.sha256,"lossless original-pin restored response");
   recoding={returned_bytes:returned.length,returned_sha256:rp.sha256,observed_byte_values:forward.size,scope:"Character-recoded connector response; exact OOF slice independently matches original fixed-tree and manifest pins. No claim direct base64 decoded to original bytes."};
  }
  binary.push({path:name,...p,connector_direct_bytes:recoding===null,recoding});byFold.push({fold:k,...auc(ids)});
 }
 const pooled=auc(Array.from({length:3333},(_,i)=>i)),cv=byFold.reduce((a,r)=>a+r.auc,0)/5;
 const actual=json("fc0496bf498e8757eb97ee6cf95d36fb78adb25b"),author=JSON.parse(utf8(members["inputs/fixture/summary.json"].raw));
 need(actual.cv_auc===cv&&actual.pooled_auc===pooled.auc&&actual.fold_auc.every((v,i)=>v===byFold[i].auc),"all six actual AUCs and mean independently reproduced");
 need(author.cv_auc===cv&&author.pooled_auc===pooled.auc&&author.fold_auc.every((v,i)=>v===byFold[i].auc),"saved author summary equality; no original author logits available");
 const layout=json("b925d49996d20153b52299a42fb6c3f59db81df0");
 need(layout.n_rows===3333&&layout.labels_previously_exposed===true&&layout.formal_test_rows===0,"development-only scope");
 for(const row of byFold){const f=layout.folds[row.fold];need(f.fold===row.fold&&f.rows===row.rows&&f.positive===row.positive,"actual fold layout");}
 const summary=json("191dee6f5de554a4143778911719c2724d77863f"),result=json("10cb80db0424ff83b5dfa7dd4aaa55c39736a154"),bootstrap=json("39ba2fdaee65bf7e03cb819442845b34d9242e04");
 need(canonical(summary.metrics)===canonical(actual)&&summary.scientific_status==="PASS"&&result.passed===true&&result.error===null,"actual metrics/result/summary agreement");
 need(canonical(protocol.expected_success_counts)===canonical(result.counts)&&canonical(result.counts)===canonical(summary.counts),"complete counters equal frozen counts");
 need(bootstrap.same_process_exec===true&&bootstrap.staged_files===19&&bootstrap.staged_bytes===Object.values(members).reduce((n,m)=>n+m.raw.length,0),"bootstrap entire staging sum");
 need(bootstrap.payload_sha256===d.payload_sha256&&bootstrap.protocol_sha256===members["PROTOCOL.json"].pin.sha256&&bootstrap.source_sha256===protocol.source_sha256&&bootstrap.input_manifest_sha256===protocol.input_manifest_sha256,"bootstrap source/data bindings");
 need(bootstrap.construct_calls===0&&bootstrap.forward_calls===0&&bootstrap.installs===0,"bootstrap before science scope");
 const ledger=read("e91236027d1e34b2558203cc92e30359b5aae7b6").trim().split("\n").map(JSON.parse);
 const expected=[{kind:"evaluate_pre_call",entrypoint:protocol.entrypoint,full:true}];
 for(let k=0;k<6;k++){
  const n=k===5?3333:3333-byFold[k].rows;
  expected.push({kind:"build_enter",ordinal:k,rows:n},{kind:"build_return",ordinal:k,rows:n});
  if(k<5)expected.push({kind:"forward_pre_call",ordinal:k,rows:byFold[k].rows},{kind:"forward_return",ordinal:k,rows:byFold[k].rows});
 }
 expected.push({kind:"evaluate_return"});need(ledger.length===expected.length,"complete saved call ledger");
 for(let i=0;i<expected.length;i++)for(const [k,v]of Object.entries(expected[i]))need(ledger[i][k]===v,"ordered actual ledger field "+i+" "+k);
 need(ledger.filter(e=>e.kind==="build_enter").reduce((n,e)=>n+e.rows,0)===16665&&ledger.filter(e=>e.kind==="forward_pre_call").reduce((n,e)=>n+e.rows,0)===3333,"observed build/forward row sums");
 const before=json("c7ce69264a091ad94973cc64f6c70807fd7798d2"),numeric=json("044719cebdd18e58d2c025e045e85ff03a81d0a3");
 for(const profile of [before,numeric]){
  need(profile.python_version===protocol.numeric_profile.python_version&&profile.machine===protocol.numeric_profile.machine&&profile.byteorder==="little"&&profile.python_isolated_flag===1&&profile.python_dont_write_bytecode===true,"observed interpreter contract");
  need(canonical(profile.packages)===canonical(protocol.numeric_profile.package_records)&&canonical(profile.thread_environment)===canonical(protocol.thread_environment),"observed package and thread pins");
 }
 need(numeric.pyarrow_cpu_count===1&&numeric.pyarrow_io_thread_count===1,"observed Arrow thread limits");
 const statusRaw=read("99d5080c33e6ab9b820b8ce92a91f562a94b830d"),status=JSON.parse(statusRaw),manifestRaw=read("9413fd248433ee8711a38bf11a349e75276c6997"),manifest=JSON.parse(manifestRaw);
 need(canonical(status)===statusRaw&&canonical(manifest)===manifestRaw,"retained canonical receipt strings");
 for(const key of ["job_id","payload_sha256","endpoint","kernel_id","session_id"])need(status[key]===manifest[key],"same actual terminal/manifest identity");
 need(status.job_id===summary.formal_cloud_job_id&&status.state==="succeeded"&&status.exit_code===0&&status.cloud_execution_stopped===true&&status.cloud_process_group_alive===false,"actual durable exit0 and stopped group");
 need(status.artifact_manifest_size===I.pinText(manifestRaw).bytes&&status.artifact_manifest_sha256===I.pinText(manifestRaw).sha256,"entire original manifest pinned by terminal");
 need(status.cloud_pid===bootstrap.PID&&status.cloud_process_group===bootstrap.PID,"same PID exec receipt");
 const recovery=json("f2894312cb65a2270091b88750f4961f92ea4a51");
 for(const [name,sha]of Object.entries({"ORIGINAL_REMOTE_STATUS.json":"99d5080c33e6ab9b820b8ce92a91f562a94b830d","ORIGINAL_ARTIFACT_MANIFEST.json":"9413fd248433ee8711a38bf11a349e75276c6997","ORIGINAL_PROFILE.json":"2fdee662c1942167f95158357b5a9e4a8b5cff43"})){
  const p=I.pinText(read(sha)),f=recovery.files[name];need(p.bytes===f.bytes&&p.sha256===f.sha256,"original recovery copied pin "+name);
 }
 need(recovery.submit_attempts===1&&recovery.exit_code===0&&recovery.stopped===true&&recovery.new_cloud_calls===0&&recovery.new_scientific_calls===0&&recovery.ledger_writes===0,"read-only original receipt recovery scope");
 need(recovery.request_sha256_recomputed_and_matched===status.payload_sha256&&status.finished_at-status.started_at===recovery.wall_record_interval_seconds&&recovery.wall_record_interval_seconds===summary.runner_wall_clock_interval_seconds&&recovery.wall_record_interval_seconds<=30,"original request and wall receipt agreement");
 const outSum=Object.values(om).reduce((n,f)=>n+f.bytes,0);need(outSum===outputs.bytes_before_manifest&&outSum+I.pinText(read("74a3033189d8c711082147f10964f0c19013d3ab")).bytes===summary.raw_output_bytes&&Object.keys(om).length+1===summary.raw_output_files,"entire manifest size arithmetic");
 need(manifest.errors.length===0&&manifest.entries["CORETAB_REPLAY_OUTPUTS.zip"].size===summary.raw_transport_zip_bytes&&manifest.entries["CORETAB_REPLAY_OUTPUTS.zip"].sha256===summary.raw_transport_zip_sha256,"original archive receipt agreement; archive not decoded in this checker");
 const meta=json("83122e430f779739f6c99751edd774b44838d279"),comparison=json("32de9aa810419c54b077a21180ce3920d48b69ff"),binding=json("61a056c5755245a5ab88ca28b36692b6677cc96b"),staticCheck=json("451e21d48b4016bc3a69bd0d6284e30942326911");
 need(meta.chosen_science_mode_before_build===protocol.reference_mode&&meta.scientific_started===false&&meta.builds===0&&meta.forwards===0&&meta.installs===0&&meta.original_author_version_lock_matched===false,"original metadata preselection distinct from science");
 need(binding.manifest_sha256===protocol.input_manifest_sha256&&binding.files===16&&binding.bytes===148056,"actual input binding");
 need(staticCheck.errors.length===0&&staticCheck.is_complete_no_fitting_proof===false,"static check is not a no-fitting proof");
 need(comparison.mode_chosen_before_execution===protocol.reference_mode&&comparison.saved_author_oof_logits_available===false&&comparison.new_agent_discovery_or_full_paper_replication_claim===false,"comparison scope");
 need(summary.original_version_lock_matched===false&&summary.new_test_rows===0&&summary.train_development_rows_previously_exposed===3333&&summary.full_paper_or_Hepta_checkpoint_quality_replication===false&&protocol.scope.all_3333_dev_rows_exposed_to_original_program_selection===true,"no fresh holdout or full-paper quality inference");
 const recordNames={
 "ACTUAL_INPUT_LAYOUT.json":"b925d49996d20153b52299a42fb6c3f59db81df0",
 "BOOTSTRAP_RECEIPT.json":"39ba2fdaee65bf7e03cb819442845b34d9242e04",
 "CALL_LEDGER.jsonl":"e91236027d1e34b2558203cc92e30359b5aae7b6",
 "INPUT_BINDING.json":"61a056c5755245a5ab88ca28b36692b6677cc96b",
 "NUMERIC_PROFILE.json":"044719cebdd18e58d2c025e045e85ff03a81d0a3",
 "OFFICIAL_EVALUATE_RESULT.json":"fc0496bf498e8757eb97ee6cf95d36fb78adb25b",
 "PROFILE_BEFORE_IMPORT.json":"c7ce69264a091ad94973cc64f6c70807fd7798d2",
 "REFERENCE_COMPARISON.json":"32de9aa810419c54b077a21180ce3920d48b69ff",
 "RESULT.json":"10cb80db0424ff83b5dfa7dd4aaa55c39736a154",
 "UPSTREAM_STATIC_CHECK.json":"451e21d48b4016bc3a69bd0d6284e30942326911"};
 for(const [name,sha]of Object.entries(recordNames)){const p=I.pinText(read(sha));need(p.bytes===om[name].bytes&&p.sha256===om[name].sha256,"whole original text manifest "+name);}
 need(members["PROTOCOL.json"].pin.bytes===om["PROTOCOL_USED.json"].bytes&&members["PROTOCOL.json"].pin.sha256===om["PROTOCOL_USED.json"].sha256,"executed protocol original");
 read("3b964df55c59de62c5cf49382b180c28caa15b8d");
 return {schema:"hepta.coretab.saved-fixture-independent-check.v1",checks,input_commit:transport.commit,
 decoded:{compressed_bytes:d.compressed.length,payload_bytes:d.raw.length,blocks:d.blocks,adler32:d.adler32,members:payload.files.length,staged_bytes:bootstrap.staged_bytes},
 auc:{method:"Independent exact integer positive-negative pair counts and independent average ranks over saved IEEE754 binary64 scores; ties count one half; no model calls",folds:byFold,pooled,cv_auc:cv},
 binary:{oof:{path:got.path,...op,connector_direct_bytes:true},folds:binary,original_lossless_transport_supplement_members_verified:13},
 original_receipts:{job_id:status.job_id,terminal:status.state,exit_code:status.exit_code,stopped:status.cloud_execution_stopped,submit_attempts:recovery.submit_attempts,wall_record_interval_seconds:recovery.wall_record_interval_seconds,builds:6,forwards:5,build_rows:16665,forward_rows:3333},
 scope:{new_model_calls:0,new_optimizer_steps:0,new_native_processes:0,original_author_oof_logits_available:false,original_network_npz_not_independently_reexecuted:true,original_archive_zip_not_redecoded:true,no_new_generalization_or_global_ndu_result:true,observed_package_versions_not_author_version_lock:true,all3333_development_rows_previously_exposed:true}};
}
