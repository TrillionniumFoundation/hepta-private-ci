function buildFiniteJointGradientNative(input,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error("finite joint native builder: "+m);};
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
const fixed={baseInput:"2aeba5842beb4c87db8381c94b5d7fb70a7662ac",baseRequest:"847d7d93942c9ae77a7b23694a42e4b6c9f3325d",
 carrier:"228e760a8039e23338bdaba0c800ba5e9c399570",worker:"868b95bff11462715ac0aad0d38fafffb09e5c82",
 adapter:"c4573d38cb7f7e73c940270e25d14dcb0a5770ee",tests:"d7477f5fb913950a388e2b7f2fd690c38e71af37",
 codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",original:"281650ab9c84f747bf87d44b771c5837e12ae51b",
 ndu:"496220f29ebef58f818ae9a0331ce38c8f664295",joint:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",
 interface:"b3bc4f487cf3256f1013ea254d7a89b55850b57c",fixtureExpected:"d5629a0bc4733b2f2d951c95a03f1588350c44b4"};
need(Object.keys(input).join("|")===Object.keys(fixed).join("|"),"explicit ordered complete builder inputs");
for(const[k,g]of Object.entries(fixed))need(pins[k].git_blob===g,"whole source "+k);
const old=JSON.parse(input.baseInput),oldRequest=JSON.parse(input.baseRequest),fixture=JSON.parse(input.fixtureExpected);
need(oldRequest.stdin===input.baseInput&&oldRequest.args[3].length===29921,"full original actual packet");
const prefix="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/full_tree_ndu_gradient/";
const row=(path,content)=>({path,...I.pinText(content),content});
const dependencies=[
 ["neural_media_codecs",input.codec],["neural_media_model",input.original],
 ["actual_ndu_assessment",input.ndu],["joint_core",input.joint],["allocation_interface",input.interface]
].map(([name,body])=>({name,...row(prefix+"source_dependencies/"+name+".py",body)}));
const baseline=dependencies.map(({name,...r})=>r);
const payloads=[{...row(prefix+"actual_joint_catalogue_adapter.py",input.adapter),new:true},
 {...row(prefix+"test_finite_joint_gradient.py",input.tests),new:true}];
const before="result = joint.proxy_ce(child_values, edge_weights, arm)";
const after="result = joint.proxy_ce(child_values, [weight.detach() for weight in edge_weights], arm)";
need(input.adapter.split(before).length===2,"unique declared detach mutant");
const mutant=input.adapter.replace(before,after);
need(mutant.replace(after,before)===input.adapter,"complete reversible new-API mutation");
const negative={...row(payloads[0].path,mutant),new:false,before:pins.adapter};
const delta={schema:"hepta.finite-joint-gradient.synthetic-detach-delta.v1",source:pins.adapter,control:I.pinText(mutant),
 kind:"synthetic_isolated_negative_control_not_historical_product",
 edits:[{tag:"detach_all_joint_edge_probabilities",before,after}],
 reverse:"replace the unique after text with before; all original modules and tests are unchanged",
 unchanged_test_source:pins.tests,claims:{frozen_R3_defect:false,historical_failure:false,positive_methods:2,negative_methods:3,after_methods:5}};
const deltaText=JSON.stringify(delta,null,2)+"\n";
const id="test_finite_joint_gradient.CompleteFiniteNDUOperatorTests.";
const names=[
 "test_original_head_innovation_and_actual_operator_dy_dp","test_preregistered_support_and_budget_gates",
 "test_complete_one_step_shared_gradient","test_complete_two_step_shared_gradient","test_shared_policy_finite_difference_both_levels"
],ids=names.map(n=>id+n);
const strip=r=>({path:r.path,bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob});
const cfg={...old,
 schema:"hepta.finite-joint-gradient.native-input.v1",
 root:"/home/qian-qi/HeptaRuntimeTasks/ndu-finite-joint-gradient-native-v1",
 source_delivery:"f27d63209c5601b81c92fa93477acf9b13475961",
 source_peer:"c87dc181fd0d7a9175ee7e70b01eefd19dd9d015",
 function_test_source_peer:"84b49ea4f64359f0ce3a82be7ec3f4d4a14ce237",
 carrier_source:pins.carrier,worker:{...pins.worker,content:input.worker},
 baseline_sources:baseline,payloads,negative_control:negative,negative_control_delta:{...I.pinText(deltaText),content:deltaText},
 expected_sources:{control:[...baseline,negative,payloads[1]].map(strip),after:[...baseline,...payloads].map(strip)},
 python_modules:Object.fromEntries([...dependencies.map(r=>[r.name,r.path]),["actual_joint_catalogue_adapter",payloads[0].path],["test_finite_joint_gradient",payloads[1].path]]),
 python_all_ids:ids.slice().sort(),
 python_plans:{old_positive:{tests:ids.slice(0,2),expected_exit_code:0},old_negative:{tests:ids.slice(2),expected_exit_code:1},after:{tests:ids,expected_exit_code:0}},
 fixture_quality:fixture.quality,fixture_payoff_Q32:fixture.payoff_Q32,
 selected_parameters:fixture.selected_parameters,functional_call_tallies:fixture.call_tallies,
 nonzero_gradient_groups:["adapter","flow1","flow2","policy","head0","head1","head2","head3","embedding_input"],
 full_graph_cases:[[1,"mean"],[1,"implicit_cubic_q8over9"],[2,"mean"],[2,"implicit_cubic_q8over9"]],
 scope:{actual_original_modules:5,model:"explicit sparse analytic NeuralMedia functional fixture",
 media:"8 complete original-codec payloads per phase, constructed before identity-reference targets",
 new_finite_law:true,original_cohort_or_trained_checkpoint:false,theta_ball_study:false,scientific_quality_gain:false,
 synthetic_negative_control:true,historical_product_counterexample:false,foundation_encoder_calls:0,foundation_encoder_parameter_vjps:0,
 R3_runs:0,optimizer_calls:0,dependency_installations:0,model_cli_runs:0,
 full_shared_model_gradient_compared_natively:true,gradient_full_words_native_hashed_not_copied:true,
 embedding_leaf_credit_is_foundation_encoder_credit:false,
 source_peer_scope:"mathematical core/adapter and separate function test source; final carrier peer is a separate admission record"},
 formatter_contract:{order:"tests then actual just fmt; no post-format tests",expected_selected_paths:[],
 expected_excluded_changed_paths:payloads.map(r=>r.path).sort(),owning_python_formatter_claim:false}};
delete cfg.failure_trace_witnesses;delete cfg.subtest_reasons;
const inputText=JSON.stringify(cfg,null,2)+"\n",inputPin=I.pinText(inputText);
need(inputPin.bytes<=1024*1024,"original stdin 1MiB bound");
const request={...oldRequest,args:["-I","-B","-c",input.carrier,inputPin.sha256],stdin:inputText,
 idempotency_key:"ndu-finite-joint-gradient-native-v1-"+pins.carrier.sha256.slice(0,12)+"-"+inputPin.sha256.slice(0,12)};
need(request.host==="rog"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===210,
 "unchanged actually qualified native resource request");
return{input:inputText,request:JSON.stringify(request,null,2)+"\n",negative_control:mutant,negative_delta:deltaText,
 input_pin:inputPin,request_key:request.idempotency_key,source_pins:pins};
}
