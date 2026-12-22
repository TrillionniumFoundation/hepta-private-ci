function freezeR25Fmt602(input,I) {
"use strict";
const need=(v,m)=>{if(!v)throw Error("602 format packet: "+m);};
const pin=s=>I.pinText(s),p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const base="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/";
const fixed={sourceList:"f2d823459d3db51bc887e96127cb5c56dafdee1e",addendum:"996373cef19ef584456e1af48bb686e1e937bbc3",carrier:"86a08a80bfc7ce872256da4db00d8616c6ef2a50",builder:"1c016fe6cb735aa45813bd2d046b396513b6d580",receiver:"5b80fb36f2310eb5dded97074e579131cdd139b0",genericChecker:"0c7bb56078d9a38e177ed8eff3d04affea1a3ad7",templateRequest:"bf32d31258c6a5e087a745f1e99d70d4d5fc5cca",actualSourceBinding:"b9eb5956b5b9b5a997404c86f7c9010f0e94e423"};
for(const[k,h]of Object.entries(fixed))need(typeof input[k]==="string"&&pin(input[k]).git_blob===h,"complete immutable dependency "+k);
const original=JSON.parse(input.sourceList),extra=JSON.parse(input.addendum),own=[["check_context.js","contextChecker"],["build_packet.js","packetBuilder"],["check_packet.js","staticChecker"]];
for(const[name,key]of own)need(typeof input[key]==="string"&&pin(input[key]).bytes>0&&pin(input[key]).bytes<=65536,"complete preparation source "+name);
const files=original.sources.map(r=>({...r,role:"Original ROOT 22-source publication list"})).concat(extra.sources,own.map(([name,key])=>({path:base+"source_format_602/"+name,...pin(input[key]),role:"This formatting preparation or verification source; self-listed without a frozen-list cycle"})));
const list={schema:"hepta.R24.source-format-input-list.v1",repository:"TrillionniumFoundation/hepta-private-ci",publication_parent:original.base_commit,
 original_ROOT_list:pin(input.sourceList),addendum:pin(input.addendum),files,count:files.length,total_bytes:files.reduce((n,r)=>n+r.bytes,0),
 scope:"Exact ROOT 22 plus five explicit JS plus seven HIA source-graph files plus three preparation sources. All are new publication paths at fixed 602; original HIA tested sources and six external compiler packs remain separately preserved. Default selector excludes these JS/research Python paths. No semantic or model execution."};
need(list.count===37,"frozen complete extended count");
const sourceList=JSON.stringify(list,null,2)+"\n",contents={...input.contents};
for(const[name,key]of own)contents[pin(input[key]).git_blob]=input[key];
const check=new Function(input.contextChecker+";return checkR25SourceFmt602Context;")();
const contextResult=check({...input,contents,publicationList:sourceList},I);
const context={schema:"hepta.R24.supplemental-actual-source-context.v1",publication_parent:original.base_commit,
 source_list:pin(sourceList),original_ROOT_source_list:pin(input.sourceList),addendum:pin(input.addendum),
 complete_actual_commit:{raw:input.commit,pin:pin(input.commit)},
 original_complete_tree_responses:Object.entries(input.trees).map(([name,raw])=>({name,raw,pin:pin(raw)})),
 root_cargo_config:{raw:input.rootCargoConfig,pin:pin(input.rootCargoConfig)},
 formatter_source:{git_blob:"4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb"},
 current_exact_context_checker:pin(input.contextChecker),current_exact_context_result:contextResult,
 excluded_actual_formatted_sources:extra.excluded_actual_formatted_sources,actual_source_binding:pin(input.actualSourceBinding),
 existing_reference_dependencies:extra.existing_reference_dependencies,external_compiler_archive:extra.external_compiler_archive,
 source_semantics_claim:"Complete current shallow Git trees establish precise membership/absence only. Old 6b assertions are not inherited; reference_head_rne and native_review_supplement are now present. No new semantic or native qualification."};
const contextEvidence=JSON.stringify(context,null,2)+"\n";
const freeze=new Function(input.builder+";return freezeR24SupplementFmt;")();
const packet=freeze({templateRequest:input.templateRequest,carrier:input.carrier,sourceList,contextEvidence,batchId:"r25-602-complete37",partitions:[files.map(r=>r.path)],contents},I);
need(packet.inputs.length===1&&packet.requests.length===1&&packet.receiver_binding.counts[0]===37&&packet.receiver_binding.selected[0]===0,"one complete bounded source-only part");
need(packet.inputs[0].bytes<=1024*1024,"original native stdin remains within one MiB");
return{schema:"hepta.r25.source-format-602-prepared.v1",source_list:{...pin(sourceList),content:sourceList},context_evidence:{...pin(contextEvidence),content:contextEvidence},
 context_result:contextResult,packet,existing_formatted_exclusions:extra.excluded_actual_formatted_sources,
 scope:"Pure JSON/source preparation. ROOT alone may dispatch the one frozen request and verify its full original terminal/files. No H, native/model execution, installation, ref write, semantic coverage addition or after-format retest."};
}
