function buildR3PointBundle(initialBase64,initialQualificationText,expansionBase64,expansionQualificationText,expansionInnerText,I,B,gzipSource){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const canon=v=>JSON.stringify(sort(v))+"\n";
function sort(v){return Array.isArray(v)?v.map(sort):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;}
const same=(a,b)=>canon(a)===canon(b),initial=JSON.parse(initialQualificationText),
 expansion=JSON.parse(expansionQualificationText),inner=JSON.parse(expansionInnerText);
const INITIAL="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2",
 EXPANSION="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",
 families=["adaptive_vertex","simultaneous_dyadic16"],family=initial.allocation_family;
need(families.includes(family)&&initial.schema==="hepta.r1.completed-baseline-independent.v1"&&
 initial.passed&&initial.logical_eligible&&initial.all_output_bytes_received_and_verified,
 "whole actually eligible original family comparator");
need(I.pinText(initialQualificationText).git_blob===(family===families[0]?
 "f6369df72af75df37b546231dcde1adfcc1a4321":"77f39984ec94b6e13a96f557f85467ea1f2fc880"),
 "the two original frozen initializer qualifications");
need(expansion.schema==="hepta.r2.completed-probe-independent.v1"&&expansion.passed&&
 expansion.all_output_bytes_received_and_verified&&expansion.candidate_assessment_completed&&
 expansion.allocation_family===family&&expansion.probe_id===0&&same(expansion.scale,["1","1"])&&
 same(expansion.candidate_beta,["1","64"])&&expansion.candidate_sphere.inside&&
 expansion.prices.length===3&&expansion.prices.every(x=>x.domain_failure_count===0)&&
 same(expansion.inner,I.pinText(expansionInnerText)),"complete actual same-point R2 expansion");
need(expansion.source_scope.core==="abb487def11865ce85d0bab604ab6531e1163ffd"&&
 expansion.source_scope.caller==="ce7992290f53bfea2b3d0e01306784b68de2a9ed"&&
 expansion.source_scope.outer==="33c5eecace8403a02e7833c093b70a10f8895e25"&&
 expansion.source_scope.registration==="1365d762e94c2320556405cad1b18b24b7ad926f",
 "unchanged actual R2 source family");
const phase=family===families[0]?"probe_train":"pool_train";
need(expansion.phase===phase&&inner.phase===phase&&inner.probe_id===0&&inner.science_completed&&inner.exit_code===0&&
 inner.allocation_family===family&&inner.status===expansion.scientific_status,"whole actual phase report");
if(phase==="probe_train")need(expansion.current.sha256===INITIAL&&expansion.candidate.sha256===EXPANSION&&
 expansion.verified_shared_parameter_subspace.all_other_parameter_bytes_frozen&&
 expansion.arm==="mean"&&inner.candidate_checkpoint_sha256===EXPANSION&&
 expansion.scientific_status==="HOLD","specific original rejected mean probe, never promoted to incumbent");
else need(expansion.current.sha256===EXPANSION&&expansion.candidate===null&&expansion.arm===null&&
 expansion.scientific_status==="POOL_COMPLETE"&&inner.current_checkpoint_sha256===EXPANSION&&
 inner.same_theta_pool_origin.probe_id===0&&inner.same_theta_pool_origin.family===families[0]&&
 inner.same_theta_pool_origin.candidate_checkpoint_sha256===EXPANSION,
 "actual same shared checkpoint under the counterfamily");
need(I.pinText(gzipSource).git_blob==="38b13cb405c5ef89e08c58ea056c236280edb3ea","unchanged bounded original gzip reader");
const unzip=eval("("+gzipSource+")"),decoded=[];
for(const [encoded,q] of [[initialBase64,initial],[expansionBase64,expansion]]){
 need(typeof encoded==="string"&&encoded.length===4*Math.ceil(q.cohort_gzip.bytes/3)&&q.cohort_gzip.bytes<=262144,
  "whole bounded canonical gzip encoding");
 const bytes=B.b64decode(encoded);need(B.b64encode(bytes)===encoded&&same(B.pinBytes(bytes),q.cohort_gzip),"original gzip exact bytes");
 const data=unzip(encoded,4194304,I),text=B.utf8decode(data.raw);
 need(same(I.pinText(text),q.cohort_decoded),"complete original CRC/ISIZE and decoded cohort identity");
 decoded.push(JSON.parse(text));
}
need(decoded[0].schema==="hepta.r1.seven-leaf-baseline.v1"&&decoded[1].schema===decoded[0].schema&&
 decoded.every(x=>x.family===family)&&decoded[0].checkpoint_sha256===INITIAL&&decoded[1].checkpoint_sha256===EXPANSION&&
 same(decoded[0].beta,["0","1"])&&same(decoded[1].beta,["1","64"])&&
 same(decoded[0].context_ids,decoded[1].context_ids),"distinct comparator and expansion, same original context inventory");
const wrapper={schema:"hepta.r3.paired-point-originals.v1",initial_gzip_base64:initialBase64,expansion_gzip_base64:expansionBase64},
 text=canon(wrapper),pin=I.pinText(text);
need(pin.bytes<=131072,"unchanged16-file envelope through one bounded paired-point file");
const sourceDescriptor={bytes:expansion.cohort_gzip.bytes,sha256:expansion.cohort_gzip.sha256,
 actual_receipt_sha256:I.pinText(expansionQualificationText).sha256,report_sha256:I.pinText(expansionInnerText).sha256,
 source_phase:phase,source_probe_id:0,source_allocation_family:family,source_checkpoint_sha256:EXPANSION,actual_complete:true};
return{schema:"hepta.r3.point-bundle-builder.v1",passed:true,checks,family,points_text:text,points_pin:pin,
 points_descriptor:{bytes:pin.bytes,sha256:pin.sha256},expansion_source:sourceDescriptor,
 inputs:{initial_gzip:initial.cohort_gzip,initial_qualification:I.pinText(initialQualificationText),
 expansion_gzip:expansion.cohort_gzip,expansion_qualification:I.pinText(expansionQualificationText),
 expansion_inner:I.pinText(expansionInnerText),gzip_reader:I.pinText(gzipSource)},
 no_model_or_native_execution:true,source_receipt_authentication_scope:"ROOT authenticates complete original H/source receipts; this builder verifies complete content and whole original gzip/decoded byte identities."};
}