function qualifyCloudEnvironmentActual(v,I) {
"use strict";
let checks=0;const need=(c,m)=>{checks++;if(!c)throw Error(m);};
const parse=k=>JSON.parse(v[k]);const p=parse("plan"),e=parse("execute"),c=parse("collect"),a=parse("attestation"),r=parse("resources"),o=parse("environment");
need(p.ok===true&&e.ok===true&&c.ok===true,"normal wrapper success");
const P=p.result,E=e.result,C=c.result;
need(P.state==="PLANNED"&&E.state==="REMOTE_TERMINAL"&&C.state==="COLLECTED","same normal lifecycle");
need(P.request_id==="ndu-encoder-colab-environment-v1"&&P.request_id===E.request_id&&P.request_id===C.request_id,"exact original request");
need(P.provider==="colab"&&E.provider==="colab"&&C.provider==="colab"&&C.account==="qiqian","selected provider account");
need(P.digest===E.digest&&P.digest===C.digest&&JSON.stringify(P.intent)===JSON.stringify(E.intent)&&JSON.stringify(P.intent)===JSON.stringify(C.intent),"immutable full intent");
need(E.outcome.compute_succeeded===true&&E.receipts.observation.cloud_execution_stopped===true,"actual remote scientific child terminal");
need(C.effects.release.status==="confirmed"&&C.receipts.release.phase==="released"&&C.receipts.release.runtime_submit_attempts===1&&C.receipts.release.release_submit_attempts===1,"normal owned release confirmed");
need(C.outputs.missing_expected_artifacts.length===0,"all original expected files collected");
const identity=E.private_input_execution;
for(const k of ["endpoint","job_id","kernel_id","session_id","payload_sha256"]){need(o.actual_normal_identity[k]===identity[k]&&r.identity[k]===identity[k]&&a[k]===identity[k],"full cloud identity "+k);}
need(a.all_file_bytes_verified_before_child===true&&a.all_file_bytes_unchanged_after_child===true,"private complete before and after bytes");
need(a.total_bytes===209&&a.files.length===1&&a.files[0].name==="ENVIRONMENT_REQUEST.json"&&a.files[0].bytes===209&&a.files[0].sha256===o.request.sha256,"exact only input");
need(a.manifest_sha256===C.intent.private_input_manifest_sha256&&a.router_binding.task_id===C.request_id&&a.router_binding.intent_sha256===C.digest&&a.router_binding.account_identity_sha256===C.account_identity_sha256,"exact input router binding");
need(JSON.stringify(r.actual_rlimits)===JSON.stringify(o.actual_limits)&&r.actual_rlimits.CPU.join(",")==="45,46"&&r.actual_rlimits.AS.join(",")==="1073741824,1073741824"&&r.actual_rlimits.FSIZE.join(",")==="4194304,4194304","actual unchanged private60 limits");
need(r.code_sha256===C.intent.source_sha256&&r.code_sha256===o.source.sha256&&r.source_imports_before_limits===false,"actual source and limit ordering");
need(o.observation_completed===true&&o.foundation_forward_calls===0&&o.foundation_VJP_calls===0&&o.installation_attempts===0&&o.network_calls===0&&o.model_assets_read===0,"read-only completed observation");
need(o.before_child_attestation_JS_canonical_primitive_domain===true,"observed before-child primitive domain");
for(const [name,key] of [["ENCODER_ENVIRONMENT.json","environment"],["hepta-input-attestation.json","attestation"],["hepta-process-resources.json","resources"]]){const x=C.outputs.files.find(x=>x.name===name),q=I.pinText(v[key]);need(x&&x.bytes===q.bytes&&x.sha256===q.sha256&&E.artifact_manifest[name].sha256===q.sha256,"entire actual "+name);}
need(o.historical_environment_version_and_sources_match===false&&o.private600_registered_or_ready===false,"reported environment difference retained");
need(o.package_mismatches.length===26&&o.missing_packages.join(",")==="av"&&o.transformers_source_observations.filter(x=>!x.matches).length===9,"complete actual dependency differences");
return {schema:"hepta.r27.actual-normal-colab-environment-qualification.v1",passed:true,checks,input_pins:Object.fromEntries(Object.entries(v).map(([k,s])=>[k,I.pinText(s)])),normal_state:C.state,normal_owned_runtime_released:true,python:o.python,package_versions_compared:Object.keys(o.actual_package_versions).length,package_mismatches:o.package_mismatches.length,missing_packages:o.missing_packages,source_files_compared:o.transformers_source_observations.length,source_file_mismatches:o.transformers_source_observations.filter(x=>!x.matches).length,observed_memory:o.observed_memory,available_work_bytes:o.work_available_bytes,historical_environment_match:false,provider_environment_ready_for_frozen_encoder:false,model_forward_calls:0,model_VJP_calls:0,scope:"Actual normal plan/execute/collect and complete original environment evidence; subsequent tasks require their own owned runtime and measured preparation."};
}