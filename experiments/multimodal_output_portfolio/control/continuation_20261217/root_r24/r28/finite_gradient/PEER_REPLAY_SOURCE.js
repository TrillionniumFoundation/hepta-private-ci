function independentFiniteNDUPeerReplay(mapText, files, algebraSource, I){
"use strict";
const need=(ok,why)=>{if(!ok)throw Error("independent finite NDU replay: "+why);};
const map=JSON.parse(mapText);
need(I.pinText(mapText).git_blob==="a6540e938e3b2a3c46e04be880ccd334b730a820","frozen complete replay map");
need(I.pinText(algebraSource).git_blob==="55ede7e4b1f2be9ba4293ac38292fb178d5e941d","separate exact algebra source");
const identities=new Map();
const add=p=>{if(p?.git_blob)identities.set(p.git_blob,p);};
for(const r of map.replays){add(r.source);add(r.expected);Object.values(r.inputs).forEach(add);}
Object.values(map.proofs).forEach(add);Object.values(map.actual_reference_sources).forEach(add);
add(map.historical_versions.longest_depth_only);add(map.historical_versions.safe_dictionary_intermediate);
need(identities.size===27&&Object.keys(files).length===27,"complete bounded whole-body input set");
for(const [sha,p]of identities){
 need(typeof files[sha]==="string","whole original text "+sha);
 const pin=I.pinText(files[sha]);
 need(pin.git_blob===sha&&pin.bytes===p.bytes&&pin.sha256===p.sha256,"whole input identity "+sha);
}
const rows=[];
for(const r of map.replays){
 const source=files[r.source.git_blob];
 const input=Object.fromEntries(r.ordered_input_keys.map(k=>[k,files[r.inputs[k].git_blob]]));
 const value=r.name==="fixed_control_envelope_and_nonlinear_sample_bias"?
   eval("("+source+")")().verify():eval("("+source+")")(input,I);
 const body=JSON.stringify(value,null,2)+"\n";
 need(value.passed===true&&value.checks===r.expected_checks,"actual complete reference checks "+r.name);
 need(body===files[r.expected.git_blob],"entire result bytes "+r.name);
 rows.push({name:r.name,checks:value.checks,whole_expected_byte_equal:true,result:I.pinText(body)});
}
const algebra=eval("("+algebraSource+")")();
need(algebra.passed&&algebra.checks===12,"separate exact algebra");
const main=JSON.parse(files["9fa961c7bfdec9a4e746fce2b32db15c880bc359"]);
const regression=JSON.parse(files["84621d4e0f942cd21dad1e79f1f07f1665f9bf37"]);
return{
 schema:"hepta.finite-ndu-gradient-independent-complete-replay.v1",
 status:"PASS_SOURCE_THEORY_AND_PURE_JS_REFERENCE",
 fixed_map:I.pinText(mapText),fixed_final_core:I.pinText(files["b65c2081714fc07dc75fe94e8bc55b16b0ed3320"]),
 whole_unique_inputs:27,whole_input_bytes:[...identities.values()].reduce((s,p)=>s+p.bytes,0),
 author_reference_checks:rows.reduce((s,r)=>s+r.checks,0),all_four_whole_results_equal:true,replays:rows,
 independent_algebra_source:I.pinText(algebraSource),independent_algebra:algebra,
 numeric_scope:main.numeric_scope,numeric_summary:main.numeric_summary,
 exact_derivatives:{local:main.exact_local,nested:main.exact_nested.root},
 historical_regressions:{old_depth_129_acceptance:regression.actual_old_counterexample_reproduced,
   complete_every_root_suffix_depth:regression.complete_longest_path_check,
   old1501_preserved:regression.old1501_preserved,
   mathematical_fields_identical:regression.new1501_mathematical_fields_identical,
   own_probability_dictionary_key:regression.own_probability_dictionary_key},
 proof_scope:["Common theta is reused; all terminal-value and normalized-probability paths are accumulated.",
 "External root weights are fixed; no extra recursive NDU root stage is inserted.",
 "Likelihood unbiasedness requires fixed positive support, fixed public partition and exact conditional values; total scores include state dependence.",
 "Critic bias bound additionally requires a uniform cube-valued critic error and a justified total-score norm bound.",
 "Finite max-control envelope requires fixed feasible controls and C1 branch values; ties generally lack a classical gradient.",
 "Reference floating calculations and source binding do not qualify a native encoder, a target-free catalogue, numerical kernels or global neural optimality."],
 native_Python_compilation:false,native_model_calls:0,foundation_encoder_VJPs:0,H_calls:0,ref_changes:0,
 fixed_repository_semantic_coverage_increment:0};
}