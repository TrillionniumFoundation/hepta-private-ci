function buildEncoderEnvironmentObservation(source,I){
"use strict";
const SOURCE={"bytes":14891,"sha256":"bf8aef59c7bc947c11c64da75e7bb7e42a4c8156468768bcf16dcf8860d974ad","git_blob":"9b9755d1c1986bee6cb34cf66dd1982b2aa631e2"};
if(JSON.stringify(I.pinText(source))!==JSON.stringify(SOURCE))throw Error("whole observation source");
const root="/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-colab-environment-observation-v1";
const task="ndu-encoder-colab-environment-v1";
const canonical=x=>JSON.stringify(x)+"\n";
const request=canonical({schema:"hepta.encoder.environment-observation-request.v1",task_id:task,account:"qiqian",source_sha256:SOURCE.sha256});
const input=I.pinText(request);
const manifest=canonical({schema:"hepta-private-input-manifest-v1",owning_task:task,is_private:true,license_name:"Proprietary",total_bytes:input.bytes,files:[{name:"ENVIRONMENT_REQUEST.json",path:root+"/ENVIRONMENT_REQUEST.json",bytes:input.bytes,sha256:input.sha256}]});
return {schema:"hepta.encoder.normal-environment-observation-packet.v1",root,task_id:task,
 actual_staged:false,source:{path:root+"/observe_environment.py",...SOURCE},
 request:{path:root+"/ENVIRONMENT_REQUEST.json",text:request,...input},
 manifest:{path:root+"/PRIVATE_INPUTS.json",text:manifest,...I.pinText(manifest)},
 create_only_files:[{name:"observe_environment.py",text:source,...SOURCE},{name:"ENVIRONMENT_REQUEST.json",text:request,...input},{name:"PRIVATE_INPUTS.json",text:manifest,...I.pinText(manifest)}],
 mode_decimal:384,
 plan_argv:["hepta-compute","plan","--provider","colab","--account","qiqian","--accelerator","cpu","--timeout","60","--request-id",task,"--source",root+"/observe_environment.py","--private-input-manifest",root+"/PRIVATE_INPUTS.json","--colab-private-inputs-v1","--artifact","ENCODER_ENVIRONMENT.json"],
 execute_argv:["hepta-compute","execute","--request-id",task],
 inspect_argv:["hepta-compute","inspect","--request-id",task],
 collect_argv:["hepta-compute","collect","--request-id",task,"--max-bytes","1048576"],
 old_protocol_sha256:"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
 declared_artifacts_after_normal_injection:["ENCODER_ENVIRONMENT.json","hepta-input-attestation.json","hepta-process-resources.json"],
 no_model_or_encoder_or_install:true,no_H_or_request_dispatch:true,
 interpretation:"Only actual kernel/environment observation. No provider assets, private600 installation, allocation guarantee, gradient, or same-environment persistence after collection is inferred."
};}