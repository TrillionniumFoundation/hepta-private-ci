function verifyProcess(oldText,newText,inputText) {
 const old=JSON.parse(oldText), now=JSON.parse(newText), input=JSON.parse(inputText);
 const unchanged=["systemd_properties","unset_environment","set_before_torch_import","provider_contract","cloud_gate"];
 for(const key of unchanged) if(JSON.stringify(old[key])!==JSON.stringify(now[key])) throw Error("changed control field "+key);
 if(now.input.git_blob!=="7ac4e79a850053cfec9774ebfc7f9cdc5b5d16db"||now.input.bytes!==21421||now.input.sha256!=="15c2cb9cd1ad25784e2b53ca6d16bb8e62e8bd77a21b3e9f022d08796985821c") throw Error("INPUT pin");
 if(JSON.stringify(now.driver)!==JSON.stringify(input.sources["run_signed_kappa_restoration.py"])) throw Error("driver pin");
 if(now.scientific_command.executable!==input.runtime.python_executable.path) throw Error("runtime path");
 if(now.scientific_command.cwd!==input.task_root||now.task_root!==input.task_root||now.scientific_command.stdin!=="")throw Error("cwd/stdin");
 const args=["-I","-B","-u",now.driver.path,"--input",now.input.path,"--input-sha256",now.input.sha256];
 if(JSON.stringify(args)!==JSON.stringify(now.scientific_command.args))throw Error("actual argv");
 const normalizedOld=old.scientific_command.args.map(x=>typeof x==="string"?x.replaceAll(old.task_root,now.task_root).replaceAll(old.input.sha256,now.input.sha256):x);
 if(JSON.stringify(normalizedOld)!==JSON.stringify(now.scientific_command.args))throw Error("non-identity argv change");
 if(now.input.path!==now.task_root+"/INPUT.json")throw Error("input location");
 if(JSON.stringify(now.implementation)!==JSON.stringify(input.implementation))throw Error("implementation");
 if(now.stage.preferred_metadata_transport.embedded_new_source_bytes!==121118||now.stage.preferred_metadata_transport.embedded_exact_content_bytes_excluding_envelope!==144824)throw Error("embedded sizes");
 if(input.sources["signed_kappa_restoration.py"].bytes+now.driver.bytes!==121118||121118+now.input.bytes+input.native_reuse_binding.bytes!==144824)throw Error("byte sum");
 for(const key of ["HOME","home","CODEX_HOME"])if(Object.hasOwn(now.set_before_torch_import,key))throw Error("forbidden env override");
 const differences=[];
 function walk(a,b,p){
  if(JSON.stringify(a)===JSON.stringify(b))return;
  if(a!==null&&b!==null&&typeof a==="object"&&typeof b==="object"&&!Array.isArray(a)&&!Array.isArray(b)){
   for(const k of [...new Set([...Object.keys(a),...Object.keys(b)])].sort())walk(a[k],b[k],p?p+"."+k:k);
  }else differences.push({path:p,old:a===undefined?null:a,new:b===undefined?null:b,old_present:a!==undefined,new_present:b!==undefined});
 }
 walk(old,now,"");
 return {normal:true,scope:"immutable JSON contract metadata only",unchanged_control_fields:unchanged,
  exact_new_INPUT_and_driver_bound:true,scientific_argv_changed_only_in_new_identity_and_input_hash:true,
  implementation_matches_INPUT:true,source_and_input_embed_sizes_match:true,no_HOME_override:true,
  systemd_runtime_seconds:255,input_resource_budget:input.budget,
  requires_ROOT_actual_H_schema_and_stage:true,actual_H_request_reviewed:false,
  preserved_static_peer_pending_fields:"historical author preparation; completed independent append is separate",
  full_differences:differences,source_imports:0,science:0,H:0,ref_writes:0};
}
