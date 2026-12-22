function(I,C){
"use strict";
function run(inputs){
 const checks=[];function need(v,label){checks.push(label);if(!v)throw Error(label);}
 function equal(a,b,label){need(JSON.stringify(a)===JSON.stringify(b),label);}
 function source(name){need(typeof inputs[name]==="string","whole input "+name);return inputs[name];}
 const builderText=source("request_builder"),builder=eval("("+builderText+")")(I,C);
 const original={};for(const[name,sha]of Object.entries(builder.PINS)){original[name]=source(name);need(I.pinText(original[name]).git_blob===sha,"fixed builder input "+name);}
 const built=builder.build(original);
 need(built.input_text===source("native_input"),"entire INPUT reproduced");
 need(built.request_text===source("native_request"),"entire REQUEST reproduced");
 need(built.head_cases_text===source("head_cases"),"entire four-case payload reproduced");
 const request=JSON.parse(inputs.native_request),cfg=JSON.parse(inputs.native_input),worker=original.worker,carrier=original.carrier,manifest=JSON.parse(original.bundle);
 need(request.stdin===inputs.native_input,"REQUEST.stdin whole-byte identity");
 need(!Object.hasOwn(request,"env"),"no H environment replacement or owner override");
 equal(request.args.slice(0,4),["-I","-S","-B","-c"],"isolated no-site source-only parent");
 need(request.args[4]===carrier&&request.args[5]===I.pinText(inputs.native_input).sha256,"actual carrier and input CLI binding");
 equal([request.cpu_quota_percent,request.memory_max_bytes,request.nice,request.timeout_seconds],[100,536870912,15,210],"unchanged actual H resource budget");
 need(I.pinText(inputs.native_input).bytes<=1048576,"whole H stdin fits 1MiB");
 equal([cfg.limits.work_seconds,cfg.limits.publication_seconds,cfg.limits.native_worker_wall_seconds,cfg.limits.native_worker_cpu_seconds,cfg.limits.child_cpu_soft,cfg.limits.child_cpu_hard],[180,200,140,55,60,61],"bounded shared wall and explicit own-CPU limits");
 need(request.idempotency_key==="ndu-hia-reference-head-native-v1-"+I.pinText(inputs.native_input).sha256.slice(0,20),"fixed unique idempotency key");
 const root='/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1';
 need(carrier.includes('ROOT = Path("'+root+'")')&&worker.includes('ROOT = Path("'+root+'")')&&cfg.root===root,"all three exact ROOT values agree");
 const scope="tools/research/hia_reference_head_rne_v1";
 need(carrier.includes('SCOPE = "'+scope+'"')&&worker.includes('SCOPE = "'+scope+'"'),"exact shared canonical scope");
 const helperNames=["need","pin","expected","canonical","remaining","file_pin","read_regular","verify","write_new","tool_state","child_limits","capture","git","changed_paths","decode_payload","source_state","preserve_zip"];
 function definition(text,name){
  const start=text.indexOf("\ndef "+name+"(");need(start>=0,"definition "+name);
  const rest=text.slice(start+1),a=rest.indexOf("\ndef ",1),b=rest.indexOf("\nos.umask",1);
  let stop=rest.length;if(a>=0)stop=Math.min(stop,a);if(b>=0)stop=Math.min(stop,b);
  return rest.slice(0,stop).trimEnd()+"\n";
 }
 const helperPins=[];
 for(const name of helperNames){const before=definition(source("carrier_before"),name),after=definition(carrier,name);need(before===after,"exact qualified helper "+name);helperPins.push({name,...I.pinText(after)});}
 for(const text of [carrier,worker]){
  need(text.includes('key.startswith("HEPTA_HIA_")')&&text.includes('need(not keys,'),"present selector keys, including empty, refused");
  need(!/environ\.(?:pop|update)\([^)]*HEPTA_HIA_/s.test(text),"no selector clear or replacement");
  need(text.includes('raise SystemExit(exit_code)'),"true process exit retained");
  need(text.includes('flush=True')&&text.indexOf('flush=True')<text.lastIndexOf('raise SystemExit(exit_code)'),"post-flush exit path retained");
 }
 need(worker.includes("parent_death_guard=True")&&worker.includes("timeout_seconds=min(90.0, DEADLINE - time.monotonic())"),"official explicit linkage death guard and residual deadline");
 need(!worker.includes("build_program_machine("),"no unbounded convenience build call");
 need(worker.includes("program = verify_program(submitted)")&&worker.includes("image = emit_program_machine(")&&worker.includes("receipt = compile_program_machine("),"genuine official verification emission compilation calls");
 need(worker.includes("record[\"verify_succeeded\"] = True")&&worker.includes('record["native_calls_succeeded"] = True'),"stage qualification recorded separately");
 need(worker.includes('hia_default_native.capture_default_bundle() is None')&&worker.includes('hia_default_native_pin.RELEASE_PIN is None'),"actual official portable-default gate retained");
 need(worker.includes('loaded_source_identity(name, ())')&&worker.includes('type(module.__loader__).__name__ == "SourceFileLoader"'),"actual executed guard-source and loaded-origin checks");
 need(carrier.includes('need(rc == 0, "actual HIA verifier/compiler/native worker exit")'),"outer real terminal exit required");
 need(carrier.includes('"required_fmt"')&&carrier.indexOf('"required_fmt"')>carrier.indexOf('"actual_hia_build_and_calls"'),"actual tests precede formatter");
 need(carrier.indexOf('"required_fmt"')>carrier.lastIndexOf('"actual_hia_build_and_calls"'),"no second test invocation after fmt");
 need(carrier.includes('result["formatted_sources_qualified"] = False')&&carrier.includes("CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING"),"postimage qualification not silently inferred");
 need(carrier.includes('result["compiler_source_after_fmt"] == result["compiler_source_before"]'),"official source untouched by formatting");
 need(carrier.includes('time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication flush"'),"outer final flush budget");
 need(worker.includes('time.monotonic() < DEADLINE, "shared native deadline after final result flush"'),"worker final flush budget");
 equal(cfg.official_foreign_buffer_exports,[["reference_head_rne",208896],["reference_primitive_rne",12]],"actual foreign export tuple");
 equal(cfg.expected_calls,{native_calls:3184,primitive_rows:2580,activation_rows:583,arithmetic_error_rows:711,head_cases:4,core_error_cases:13,abi_cases:4},"fixed actual-method call counts");
 need(cfg.expected_methods.length===5,"exactly five planned methods");
 need(cfg.files.length===7&&cfg.support.length===5,"seven head inputs and five unchanged supports");
 const prior=JSON.parse(original.prior_input);equal(cfg.fixed_tools,prior.fixed_tools,"qualified actual tools unchanged");equal(cfg.support,prior.support,"formatter support byte-identical");
 for(const row of cfg.files){const raw=row.encoding==="utf-8"?I.utf8(row.content):C.decode(row.content);equal(C.pin(raw,I),{bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob},"full payload "+row.path);}
 need(cfg.files[0].git_blob==="0b05c7c2eb272111f51ee3f93513be530f6726ec"&&cfg.files[1].git_blob==="af6875dea600be1a919c562677b92c1bc4840369","unchanged functional Core and sealed caller");
 const all={};const stage=[];
 for(let i=0;i<6;i++){
  const text=source("pack_"+i),value=JSON.parse(text),row=manifest.packs[i],p=I.pinText(text);
  equal(p,{bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob},"whole source pack "+i);
  need(value.part_index===i&&value.part_count===6&&value.files.length===row.file_count,"part ordinal/count "+i);
  for(const f of value.files){need(!Object.hasOwn(all,f.path),"no duplicate compiler source "+f.path);all[f.path]=f.content;need(I.pinText(f.content).git_blob===f.git_blob,"source file complete identity "+f.path);}
  const write=builder.staging(i,text,original.bundle),roundtrip=C.decode(write.data_base64);
  need(write.host==="rog"&&write.path==="/home/qian-qi/HeptaRuntimeTasks/"+row.name&&write.expected_version==="absent","source-only create-only stage "+i);
  equal(C.pin(roundtrip,I),p,"staging base64 all-byte roundtrip "+i);
  stage.push({path:write.path,decoded:p,expected_version:"absent"});
 }
 const sourceBuilder=eval("("+source("source_builder")+")")(I);
 const rebuilt=sourceBuilder.build(source("root_tree"),source("package_tree"),source("docs_tree"),all);
 need(rebuilt.source_files===298&&rebuilt.source_bytes===4543566&&rebuilt.tree_objects_reconstructed===3,"full exact immutable Git-source closure");
 equal(rebuilt.files,manifest.files,"complete source manifest row order/bytes");
 for(let i=0;i<6;i++)need(rebuilt.packs[i].text===inputs["pack_"+i],"whole source pack rebuilt "+i);
 need(all["hepta/hia_default_native_pin.py"]==='"""Build-derived native default pin; None is the portable source profile."""\n\nRELEASE_PIN = None\n',"unchanged official None pin, not fabricated owner");
 for(const name of ["full_model_calls","training_calls","package_installs"])need(cfg.science_scope[name]===0,"no scientific execution scope "+name);
 for(const name of ["old_MKL_uniform_bridge_closed","installed_MCP_owner_qualified","official_VM_step_quota_qualification","backend_refinement_proved","shared_theta_quality_or_NDU_training_claim"])need(cfg.science_scope[name]===false,"open boundary "+name);
 return{schema:"hepta.hia.reference-head.native-static.v1",checks:checks.length,all_passed:true,check_labels:checks,
 inputs:Object.fromEntries(Object.entries(inputs).sort(([a],[b])=>a<b?-1:a>b?1:0).map(([k,v])=>[k,I.pinText(v)])),
 qualified_helpers:helperPins,source_files:298,source_bytes:4543566,source_tree_objects:3,source_staging:stage,
 input_pin:I.pinText(inputs.native_input),request_pin:I.pinText(inputs.native_request),idempotency_key:request.idempotency_key,
 methods:5,planned_calls:cfg.expected_calls,exact_responses:4,
 claims:{javascript_only:true,python_compile_or_run:false,official_HIA_verification_or_build:false,native_execution:false,H_calls:false,refs_changed:false},
 scope:"Source/request reconstruction and inherited-helper binding. Full-byte source collection is not whole-package semantic review. Actual compiler/ELF/calls/limits/formatter remain for ROOT's unique native execution and whole acceptance."};
}
return{run};
}