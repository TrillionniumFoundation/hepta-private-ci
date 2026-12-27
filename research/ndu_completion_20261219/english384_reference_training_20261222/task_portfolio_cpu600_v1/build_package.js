function buildTaskCpu600(v1, v2, sources, packer, driver, codec) {
  const pin = text => ({bytes:codec.utf8(text).length,sha256:codec.sha256(codec.utf8(text))});
  const json = value => JSON.stringify(value,null,2)+"\n";
  const binding = {
    schema:"hepta.FIT64.task-cpu600-bound-destination.v1",
    task_id:"ndu-colab-ndu272-cpu600-282018-v1",
    provision_key:"hc-e415c418f87d8d41a7eedec32ad823ced12f4d3e",
    account_alias:"qiqian",
    endpoint:"m-s-ase1a2-3htfrcyhd30s6",
    kernel_id:"67f73b41-2cfa-4578-94a3-a89ffad45086",
    session_id:"fd395613-7f9f-4815-ba80-373549ce2b85",
    server_session_id_audit:"0df40df2-90be-4df2-bafb-9b75ff5e49ff",
    client_session_id_audit:"fd395613-7f9f-4815-ba80-373549ce2b85",
    remote_root:"/content/hepta_jobs",
    profile_name:"rog-colab-qiqian-a82024820d0e91f6",
    profile_file:{bytes:830,sha256:"99c8118113dc3bbe605575940a7541369b77ea58c2622c1a806f061328f76a9a"},
    profile_fingerprint:"7b2cff1f79d62a940be74d2d00f1c0e19ec071fd85773720aa646bcfce9c612b",
    resource_profile:"private-ml-cpu600-as16g-art96m-v1",
    resource_contract_sha256:"5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625",
    private_protocol_sha256:"1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9",
    remote_runner_sha256:"80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171",
    binding_evidence_commit:"16076738aac4082b5d09d1cb2a09c82930d4e3b2",
    future_scientific_intent_digest_embedded:false,
    actual_cloud_interpreter_preclaimed:false
  };
  const process_profile = {
    name:"private-cpu-process-600-as16g-v1",wall_seconds:600,
    cpu_soft_seconds:550,cpu_hard_seconds:560,address_space_bytes:16*2**30,
    file_bytes:4*2**20,nofile:64,core_bytes:0,nice:15,affinity_count:1,
    scope:"scientific-child-process",cgroup_enforced:false,
    aggregate_memory_or_CPU_quota_claimed:false
  };
  const fileMap = {};
  const put = (name,content) => {
    if(fileMap[name])throw Error("duplicate cloud file "+name);
    fileMap[name]={name,content,pin:pin(content)};
  };
  const originalNames = [
    "common_clock_reference.py","common_clock_graph.py","common_clock_inputs.py",
    "english_pair_math.py","english_pair_fit.py","english_pair_reference.py",
    "english384_head_export.py"
  ];
  for(const name of originalNames){
    const f=v1.find(x=>x.name==="source/"+name);if(!f)throw Error(name);
    put(name,f.content);
  }
  const scientific_core={};
  for(const name of ["task_rebuild_inputs.py","task_rebuild_structure.py",
                     "task_rebuild_values.py","task_rebuild_run.py"]){
    const f=v2.find(x=>x.name==="source/"+name);if(!f)throw Error(name);
    put(name,f.content);scientific_core[name]=pin(f.content);
  }
  for(const [name,content]of Object.entries(sources))put(name,content);
  for(const name of ["SHARED_TASK_HEAD_SCALED_CANDIDATE.json","SHARED_TASK_HEAD_SCALED_RESULT.json",
                    "PUBLIC_TASK_SUPERVISION.json","SAVED_INPUTS.json"]){
    const f=v1.find(x=>x.name===name);if(!f)throw Error(name);put(name,f.content);
  }
  put("DATA_MIGRATION_INVENTORY.json",v2.find(x=>x.name==="DATA_MIGRATION_INVENTORY.json").content);
  put("CLOUD_BINDING.json",json(binding));
  put("TASK_REBUILD_OBJECTIVE.json",json({
    schema:"hepta.fit64.shared-task-rebuild-objective.v1",
    candidate:fileMap["SHARED_TASK_HEAD_SCALED_CANDIDATE.json"].pin,
    construction_result:fileMap["SHARED_TASK_HEAD_SCALED_RESULT.json"].pin,
    supervision:fileMap["PUBLIC_TASK_SUPERVISION.json"].pin,
    same_original_nominal_law_clock_cost:true,
    scope:"original FIT64 empirical successful-service law; no new distribution or production claim",
    first_comparison:"same legal fixed full-LR program under old and new shared task head",
    second_comparison:"new shared public-key table with exact max-lower selection and same-table recursion",
    risk_budgets:[{numerators:[10,11],denominator:64},{numerators:[0,0],denominator:64}],
    terminal_assessment:"unchanged original labels and nominal cumulative service cost",
    nonlinear_backup:"same held-P Mobius flow after conditional mean; both prefix services included",
    total_shared_flow_cap:4096,planned_max_total_flows:3494,
    new_fits:0,new_Gram_solves:0,new_encoder_forwards:0,new_risk_oracle_calls:0,
    new_native_critic_parameter_claim:false
  }));
  put("TASK_REBUILD_NORMALIZATION.json",json({
    schema:"hepta.fit64.shared-task-rebuild-normalization.v1",
    feature_dimension:384,feature_integer_scale:16777216,
    head:"same original shared task head with query/key zero, value/local equal p/Q24, zero bias",
    typed_exports:2,unique_full_packet_returns:64,unique_prefix_packet_returns:32,
    input_rescaling_performed:false,parameter_refitting_performed:false,
    terminal_bit:"1 if actual original integer task score > 0 else 0",
    prefix_supervision:"same fixed FIT64 offline labels; prefix Bayes ambiguity retained",
    P:"unchanged original public-history fixed P table",
    original_graph_pin:{bytes:6376979,sha256:"2f5501706b13eeb33b79fd33de6ee1b649a4e1fec7cec74093505a87f426df09"},
    original_teacher_pin:{bytes:1062660,sha256:"95460f6789da62476374f84abf796756ca4e3ec90e63bf37e8c173d1d51d53ad"},
    new_native_action_head_supplied:false
  }));
  put("INPUTS.json",json({
    schema:"hepta.FIT64.task-cpu600-inputs.v1",
    original_inventory:fileMap["SAVED_INPUTS.json"].pin,
    migration:fileMap["DATA_MIGRATION_INVENTORY.json"].pin,
    candidate:fileMap["SHARED_TASK_HEAD_SCALED_CANDIDATE.json"].pin,
    construction_result:fileMap["SHARED_TASK_HEAD_SCALED_RESULT.json"].pin,
    supervision:fileMap["PUBLIC_TASK_SUPERVISION.json"].pin,
    objective:fileMap["TASK_REBUILD_OBJECTIVE.json"].pin,
    normalization:fileMap["TASK_REBUILD_NORMALIZATION.json"].pin,
    original_logical_names_and_bytes_unchanged:true,
    physical_input_files:["data.frames","source.frames"],
    logical_data_bytes:10825509,logical_data_members:272
  }));
  const cloud_files=Object.values(fileMap).sort((a,b)=>a.name.localeCompare(b.name,"en"));
  const result = {
    schema:"hepta.FIT64.task-cpu600-build-package.v1",
    source_only:true,scientific_execution_at_authoring:0,
    binding,process_profile,scientific_core,
    cloud_files,packer:{content:packer,pin:pin(packer)},
    driver_template:{content:driver,pin:pin(driver)},
    fixed_codec:"zlib level6 framed records; no alternate encoding or retry",
    physical_input_caps:{files:2,each:4*2**20,total:8*2**20},
    logical_input_caps:{data:12*2**20,source:2*2**20,combined:14*2**20,data_member:8*2**20},
    source_data_or_output_arrays_are_not_new_model_inputs:true
  };
  return {package:result,raw:json(result),cloud_files,scientific_core};
}
