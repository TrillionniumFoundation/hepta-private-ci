function verifyFiniteJointNativePacket(input,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("finite joint native packet: "+m);};
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
const builderInput=JSON.parse(input.builderInputMap),ordered={};
for(const key of builderInput.ordered_keys){
 const source=input["builder_"+key];
 need(typeof source==="string"&&JSON.stringify(I.pinText(source))===JSON.stringify(builderInput.inputs[key]),"complete builder input "+key);
 ordered[key]=source;
}
const build=eval("("+input.builder+")")(ordered,I);
for(const key of["input","request","negative_control","negative_delta"])need(build[key]===input[key],"whole exact packet reconstruction "+key);
const cfg=JSON.parse(input.input),request=JSON.parse(input.request),base=JSON.parse(ordered.baseInput),oldRequest=JSON.parse(ordered.baseRequest);
const delta=JSON.parse(input.sourceDelta);
function replay(before,edits){
 let out=before;
 for(const e of edits){need(out.split(e.before).length-1===e.count,"unique actual delta before count");out=out.split(e.before).join(e.after);}
 return out;
}
function reverse(after,edits){
 let out=after;
 for(const e of edits.slice().reverse()){need(out.split(e.after).length-1===e.count,"unique actual delta after count");out=out.split(e.after).join(e.before);}
 return out;
}
need(replay(input.oldCarrier,delta.carrier_edits)===ordered.carrier,"complete carrier delta");
need(reverse(ordered.carrier,delta.carrier_edits)===input.oldCarrier,"complete inverse carrier delta");
need(replay(input.oldWorker,delta.worker_edits)===ordered.worker,"complete worker delta");
need(reverse(ordered.worker,delta.worker_edits)===input.oldWorker,"complete inverse worker delta");
function functions(source){
 const starts=[...source.matchAll(/^def ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\):/gm)],out={};
 for(let j=0;j<starts.length;j++){
  const b=starts[j].index;let e=j+1<starts.length?starts[j+1].index:source.length;
  const main=source.indexOf("\nos.umask(0o077)",b);if(main>=0&&main<e)e=main;
  out[starts[j][1]]=source.slice(b,e).trim();
 }
 return out;
}
const oldF=functions(input.oldCarrier),newF=functions(ordered.carrier),unchanged=[];
need(Object.keys(oldF).join("|")===Object.keys(newF).join("|"),"same original top-level carrier helper inventory");
for(const name of Object.keys(oldF))if(name!=="run_python"){need(oldF[name]===newF[name],"unchanged native capture/resource helper "+name);unchanged.push(name);}
need(unchanged.length===20,"all twenty unchanged source helper bodies");
need(JSON.stringify(cfg.limits)===JSON.stringify(base.limits),"no resource ceiling widened");
for(const k of["host","executable","cwd","env","cpu_quota_percent","memory_max_bytes","nice","timeout_seconds"])
 need(JSON.stringify(request[k])===JSON.stringify(oldRequest[k]),"original native request property "+k);
need(request.stdin===input.input&&request.args.length===5&&request.args.slice(0,3).join("|")==="-I|-B|-c"&&
 request.args[3]===ordered.carrier&&request.args[4]===I.pinText(input.input).sha256,"actual bounded request full stdin/code/identity");
need(I.pinText(request.stdin).bytes<=1048576&&request.idempotency_key===build.request_key,"fresh stable key and original stdin limit");
const root="/home/qian-qi/HeptaRuntimeTasks/ndu-finite-joint-gradient-native-v1";
need(cfg.root===root&&ordered.carrier.includes('ROOT = Path("'+root+'")')&&ordered.worker.includes('ROOT = Path("'+root+'")'),"three independent private roots agree");
need(cfg.source_delivery==="f27d63209c5601b81c92fa93477acf9b13475961","source family fixed");
need(JSON.stringify(cfg.support)===JSON.stringify(base.support),"all actual just-fmt support bytes unchanged");
for(const k of["fixed_tools","formatter_uv","torch_python","runtime_files","runtime_expected","prior_actual_runtime"])
 need(JSON.stringify(cfg[k])===JSON.stringify(base[k]),"existing complete observed runtime/tool property "+k);
need(cfg.baseline_sources.length===5&&cfg.payloads.length===2&&cfg.runtime_files.length===12,"full original five-module and actual runtime closure");
for(const r of[...cfg.baseline_sources,...cfg.payloads,...cfg.support,cfg.negative_control]){
 need(JSON.stringify({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob})===JSON.stringify(I.pinText(r.content)),"complete staged source bytes "+r.path);
 need(!r.path.startsWith("/")&&!r.path.includes("\\")&&!r.path.split("/").includes(".."),"ordinary private source path");
}
for(const arm of["control","after"]){
 need(cfg.expected_sources[arm].length===7,"seven compiled/imported source modules");
 const rows=[...cfg.baseline_sources,...(arm==="control"?[cfg.negative_control,cfg.payloads[1]]:cfg.payloads)];
 need(JSON.stringify(cfg.expected_sources[arm])===JSON.stringify(rows.map(r=>({path:r.path,...I.pinText(r.content)}))),"complete per-arm postimages");
}
need(Object.keys(cfg.python_modules).join("|")==="neural_media_codecs|neural_media_model|actual_ndu_assessment|joint_core|allocation_interface|actual_joint_catalogue_adapter|test_finite_joint_gradient","dependency-first real module imports");
const methods=[...ordered.tests.matchAll(/^    def (test_[A-Za-z_0-9]+)\(self\):/gm)].map(m=>"test_finite_joint_gradient.CompleteFiniteNDUOperatorTests."+m[1]);
need(methods.length===5&&JSON.stringify(methods.slice().sort())===JSON.stringify(cfg.python_all_ids),"all five actual test methods collected");
need(JSON.stringify(cfg.python_plans.old_positive.tests)===JSON.stringify(methods.slice(0,2))&&
 JSON.stringify(cfg.python_plans.old_negative.tests)===JSON.stringify(methods.slice(2))&&
 JSON.stringify(cfg.python_plans.after.tests)===JSON.stringify(methods),"exact 2-positive/3-negative/5-after plan");
const nd=JSON.parse(input.negative_delta);
need(nd.kind==="synthetic_isolated_negative_control_not_historical_product"&&nd.edits.length===1,"new-API synthetic control only");
need(replay(ordered.adapter,nd.edits.map(e=>({...e,count:1})))===input.negative_control&&
 reverse(input.negative_control,nd.edits.map(e=>({...e,count:1})))===ordered.adapter,"complete one-line probability-detach control");
const witness = 'test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")';
need(ordered.tests.split(witness).length===2&&ordered.carrier.includes("'"+witness+"' in event[\"traceback\"]"),"traceback source witness exactly matches actual helper");
need(!ordered.carrier.includes("'self.fail(\"TOTAL_PROBABILITY_GRAPH_DETACHED\")'"),"old nonexistent method-self witness rejected");
need(ordered.tests.includes('test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")')&&
 ordered.carrier.includes('event["exception_message"] == "TOTAL_PROBABILITY_GRAPH_DETACHED"')&&
 ordered.carrier.includes('report["failures"] == 3 and report["errors"] == 0'),"specific semantic failures only; no compile/runtime error substitution");
const fixtureInput={tests:ordered.tests,codec:ordered.codec,original:ordered.original,adapter:ordered.adapter};
const fi=eval("("+input.fixtureChecker+")")(fixtureInput,I);
need(JSON.stringify(fi,null,2)+"\n"===ordered.fixtureExpected,"whole independent exact fixture reconstruction");
need(JSON.stringify(cfg.fixture_quality)===JSON.stringify(fi.quality)&&JSON.stringify(cfg.fixture_payoff_Q32)===JSON.stringify(fi.payoff_Q32),"exact rational quality and Q32 native gates");
need(JSON.stringify(cfg.functional_call_tallies)===JSON.stringify(fi.call_tallies),"complete registered graph invocation schedule");
need(JSON.stringify(cfg.selected_parameters)===JSON.stringify(fi.selected_parameters),"all827123 shared parameters plus3072 input coordinates");
need(cfg.selected_parameters.reduce((a,p)=>a+p.bytes,0)===(827123+3072)*4,"exact full gradient comparison width");
need(ordered.tests.indexOf("cls.SUPPORT =")<ordered.tests.indexOf("cls.TARGETS =")&&
 ordered.tests.indexOf("public_catalogue_frozen_before_reference_targets")<ordered.tests.indexOf("cls.TARGETS ="),
 "literal public support frozen before identity targets");
need(ordered.tests.includes("grad_outputs=cotangents, allow_unused=False")&&ordered.tests.includes("lam * (B[j] - center) / (W * den)")&&
 ordered.tests.includes("adjoint[id(child)] += lam * factor / den")&&ordered.tests.includes("adjoint[id(value)] = 1 / 8"),
 "independent complete local normalization and risk reverse path");
need(ordered.tests.includes("automatic = torch.autograd.grad(value / 8, selected, retain_graph=True, allow_unused=False)")&&
 ordered.tests.includes('for group in ("adapter", "flow1", "flow2", "policy", "head0", "head1", "head2", "head3", "embedding_input")'),
 "whole real autograd comparison and nonzero actual shared groups");
need(ordered.tests.includes("for epsilon in (1 / 256, 1 / 1024)")&&ordered.tests.includes("self.assertLessEqual(error, 2e-5")&&
 ordered.tests.includes("finally:\n            with torch.no_grad():\n                policy.copy_(saved)"),"fixed FD steps/allowance and restoration");
need(ordered.worker.includes('compile(body, str(path), "exec", dont_inherit=True)')&&
 ordered.worker.includes('tests.configure(ROOT / ("fixture_" + label), check_budget)')&&
 ordered.worker.includes("check_budget()\nraise SystemExit(report[\"worker_exit_code\"])"),"actual selected-Python compilation, owned fixtures and final flush budget");
need(ordered.carrier.includes('len(delta["edits"]) == 1')&&
 ordered.carrier.includes('"fixture_old_positive", "fixture_old_negative", "fixture_after"')&&
 ordered.carrier.includes('"full_gradient_words_copied"] is False'),"full fixture archive and honest native-gradient copy boundary");
need(ordered.carrier.indexOf('run_python("after")')<ordered.carrier.indexOf('capture("required_fmt"')&&
 !ordered.carrier.slice(ordered.carrier.indexOf('capture("required_fmt"')).includes('run_python('),"tests precede actual fmt and no afterfmt tests");
need(cfg.formatter_contract.expected_selected_paths.length===0&&cfg.formatter_contract.owning_python_formatter_claim===false&&
 JSON.stringify(cfg.formatter_contract.expected_excluded_changed_paths)===JSON.stringify(cfg.payloads.map(r=>r.path).sort()),
 "actual default formatter scope is zero selected/two excluded");
return{schema:"hepta.finite-joint-gradient-native-static.v1",passed:true,checks,input_pins:pins,
 builder_input_pins:build.source_pins,packet:{input:I.pinText(input.input),request:I.pinText(input.request),key:request.idempotency_key,root},
 unchanged_carrier_helpers:unchanged,limits:cfg.limits,compiled_source_count:7,prepared_methods:5,prepared_method_invocations:10,
 synthetic_negative_control:true,historical_counterexample:false,foundation_encoder_calls:0,
 full_graph_cases:cfg.full_graph_cases,exact_fixture:{quality:fi.quality,payoff_Q32:fi.payoff_Q32,call_tallies:fi.call_tallies},
 actual_native_or_Python_execution:false,actual_support_bytes_received:false,actual_gradient_values_copied:false,
 same_old_study_or_scientific_gain_claimed:false,H_calls:0,ref_changes:0};
}
