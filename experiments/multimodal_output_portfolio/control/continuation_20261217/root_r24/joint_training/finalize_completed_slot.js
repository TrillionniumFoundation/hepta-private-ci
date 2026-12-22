async function finalizeJ1CompletedSlot(index){
 const I=new Function(load("standard_integrity_helper"))(),B=new Function(load("binary_codec_helper"))(),u=eval("("+load("tool_unwrap_fn")+")"),put=eval("("+load("put_text_fn")+")"),add=eval("("+load("R24_ADD_ENTRY")+")");
 const key="J1_STEP"+index,prefix="joint_training/step"+String(index).padStart(2,"0"),records=load("J1_CLOSED_RECORDS");
 if(records.length!==index)throw Error("chronological original closure");
 const request=load(key+"_REQUEST_TEXT"),made=eval("("+load("J1_FORMATTER_STEP_V2_TEXT")+")")(load("J1_STEP0_REQUEST_TEXT"),records,I);
 if(made.nativeRequestText!==request)throw Error("entire independently derived request");
 const q=JSON.parse(made.scienceText),req=JSON.parse(request),cfg=JSON.parse(req.stdin),hf=JSON.parse(load(key+"_OUTPUT").stdout.text);
 const anchor={current_sha256:q.current_sha256,baseline_bytes:q.baseline.bytes,baseline_sha256:q.baseline.sha256,producer_receipt_sha256:q.baseline.actual_receipt_sha256};
 const restored=eval("("+load("J1_RESTORE_LOSSLESS_FN")+")")(load(key+"_LOSSLESS_RECEIPT_TEXT"),load(key+"_LOSSLESS_CHUNKS"),load(key+"_MANIFEST_TEXT"),hf.result,load("binary_base64_"+q.current_sha256),I,B,load("J1_LOSSLESS_ZLIB_DECODER_FN"));
 store(key+"_FULL_FILES",restored.files);store(key+"_RESTORE_RESULT",{...restored,files:restored.files.map(x=>({path:x.path,pin:x.pin}))});
 const outer=restored.files.find(x=>x.path==="ROG_RESULT.json").text,inner=restored.files.find(x=>x.path==="work/J1_RESULT.json").text;
 const st=load(key+"_STATUS_TEXT"),ot=load(key+"_OUTPUT_TEXT"),lt=load(key+"_LAUNCH_TEXT");
 if([st,ot,lt].some(x=>typeof x!=="string"))throw Error("original full tool records required");
 const launch=JSON.parse(lt),expectedJob=load(key+"_EXPECTED_NATIVE_JOB");
 if(launch.reused&&typeof expectedJob!=="string")throw Error("reused launch needs previously independent original job binding");
 const input={request,status:st,houtput:ot,launch:lt,...(launch.reused?{expectedNativeJob:expectedJob}:{}),outer,manifest:load(key+"_MANIFEST_TEXT"),rawRoots:load("J1_RAW_ROOTS_TEXT"),currentBase64:load("binary_base64_"+q.current_sha256),originBase64:load("binary_base64_677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"),priorBaselineBase64:load("binary_base64_"+q.baseline.sha256),expectedAnchor:anchor,outputs:Object.fromEntries(restored.files.filter(x=>!x.path.startsWith("ROG_")).map(x=>[x.path,"text" in x?{text:x.text}:{base64:x.base64}]))};
 const v=eval("("+load("J1_GENERIC_V2_TEXT")+")")(input,I,load("J1_GENERIC_MATH_TEXT"),load("J1_GZIP_DECODER_FN"));
 store(key+"_VALIDATION",v);const vt=JSON.stringify(v,null,2)+"\n",vp=await put(vt);store(key+"_VALIDATION_TEXT",vt);store(key+"_VALIDATION_PIN",vp);add(prefix+"/ROOT_ACTUAL_REPLAY.json",vp,"independent exact original training outcome");
 for(const f of restored.files){
  if("text" in f){const p=await put(f.text);if(p.git_blob!==f.pin.git_blob)throw Error("whole original text upload");}
  else{const p=u(await tools.mcp__codex_apps__github_create_blob({repository_full_name:"TrillionniumFoundation/hepta-private-ci",encoding:"base64",content:f.base64}));if(p.sha!==f.pin.git_blob)throw Error("whole original binary upload");}
  add(prefix+"/actual/"+f.path,f.pin,"whole original actual scientific artifact");
 }
 const files=Object.fromEntries(restored.files.map(f=>[f.path,f.pin]));
 for(const f of load(key+"_SOURCE_NATIVE_READ").files){
  const relative=f.path.slice(cfg.root.length+1);if(relative==="ROG_MANIFEST.json")continue;
  const t=f.content??f.text,p=I.pinText(t);
  if(relative==="source/ROG_OUTER.py"){if(t!==req.args[3])throw Error("actual whole carrier source");files[relative]=p;}
  if(relative==="inputs/J1_REQUEST.json"){if(t!==made.scienceText)throw Error("actual whole scientific request");files[relative]=p;}
 }
 if(!files["source/ROG_OUTER.py"]||!files["inputs/J1_REQUEST.json"])throw Error("missing actual full source or scientific request");
 files["source/ENVELOPE.json"]=I.pinText(req.stdin);const info=load(key+"_CFG_NATIVE_INFO");
 if(info.size!==files["source/ENVELOPE.json"].bytes||info.sha256!==files["source/ENVELOPE.json"].sha256||info.mode!==384||info.metadata.link_count!==1)throw Error("whole native private envelope");
 const receipt={schema:"hepta.j1.root-full-original-reception.v2",slot_index:index,H_job:v.native_job,passed:true,scientific_status:v.scientific_status,training_accepted:v.accepted,all_original_outputs_received:true,original_output_files:restored.original_files,original_output_bytes:restored.original_bytes,lossless_receipt:I.pinText(load(key+"_LOSSLESS_RECEIPT_TEXT")),lossless_H_job:load(key+"_LOSSLESS_LAUNCH").job.id,transport_source:I.pinText(load("R24_LOSSLESS_PACK_SOURCE_TEXT")),restoration_source:I.pinText(load("J1_RESTORE_LOSSLESS_FN")),decoder_source:I.pinText(load("J1_LOSSLESS_ZLIB_DECODER_FN")),actual_native_evidence:{launch:I.pinText(lt),status:I.pinText(st),output:I.pinText(ot),launch_kind:v.launch_evidence.kind},native_envelope_info:info,independent_actual_validation:vp,files,next_anchor:v.next_anchor,scope:"Complete reversibly transported original bytes, independent exact sphere/three-price assessment/acceptance. No new encoder or independent gradient/cold full-media execution."};
 const rt=JSON.stringify(receipt,null,2)+"\n",rp=await put(rt);store(key+"_ROOT_RECEPTION_TEXT",rt);store(key+"_ROOT_RECEPTION_PIN",rp);add(prefix+"/ROOT_FULL_RECEPTION.json",rp,"complete actual original reception");
 const closure=eval("("+load("J1_FORMATTER_CLOSURE_TEXT")+")")(index,request,st,ot,rp,files,null,I),cp=await put(closure.content);store(key+"_CLOSURE_PIN",cp);add(prefix+"/"+closure.name,cp,"chronological actual closure");
 records.push({closure,nativeRequest:request,outer,inner});store("J1_CLOSED_RECORDS",records);
 if(v.accepted)for(const name of ["work/J1_CANDIDATE.f32","work/J1_BASELINE.json.gz"]){const f=restored.files.find(x=>x.path===name);store("binary_base64_"+f.pin.sha256,f.base64);}
 store(key+"_FULL_FILES",null);store(key+"_LOSSLESS_CHUNKS",null);
 let next=null,nextPin=null;
 if(records.length<24){next=eval("("+load("J1_FORMATTER_STEP_V2_TEXT")+")")(load("J1_STEP0_REQUEST_TEXT"),records,I);store("J1_STEP"+(index+1)+"_REQUEST_TEXT",next.nativeRequestText);store("J1_STEP"+(index+1)+"_CFG_TEXT",next.envelopeText);nextPin=await put(next.nativeRequestText);add("joint_training/step"+String(index+1).padStart(2,"0")+"/H_REQUEST.json",nextPin,"independently derived unchanged next protocol slot");}
 return {index,validation:vp,closure:cp,receipt:rp,accepted:v.accepted,status:v.scientific_status,reasons:v.scientific_rejection_reasons,gains:v.objective_improvement_lower_both_profiles,prices:v.prices.map(x=>({scale:x.scale,quality:x.quality_passed,eligible:x.eligible})),checks:v.full_exact_checks,resources:v.actual_resources,next_slot:next?.slot??null,next_request:nextPin};
}