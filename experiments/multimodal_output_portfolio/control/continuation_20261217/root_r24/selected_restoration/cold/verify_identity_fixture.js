function checkJ2ColdMediaFixture(input,I,gzipSource,codecSource,mediaSource){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);},decode=eval("("+gzipSource+")"),C=eval("("+codecSource+")")(I),verify=eval("("+mediaSource+")");
need(I.pinText(gzipSource).git_blob==="12e222b5b90ed8907c64b1f09ef0d65212f96904"&&
 I.pinText(codecSource).git_blob==="a32dc71ad69281bf498c947013541253c5dc2da1"&&
 I.pinText(mediaSource).git_blob==="7a0a736fd663de215cc1d3d0163e5cab044bd6a7","whole fixed fixture checker components");
const b=decode(input.bankBase64,3145728,I),c=decode(input.cohortBase64,4194304,I),a=decode(input.auditBase64,16777216,I);
need(C.pinBytes(b.compressed).git_blob==="a169781ac3cfdd59063f2f9428c26fea51e96c16"&&
 C.pinBytes(c.compressed).git_blob==="5d290d246a577dc6b0f641e13b23afc344be54da"&&
 C.pinBytes(a.compressed).git_blob==="7c82a84518781e48bd8ac7a9b9ccb1dffaca819c","actual complete warm identity and original bank evidence");
function text(bytes){let s="";for(let j=0;j<bytes.length;j+=8192)s+=String.fromCharCode(...bytes.subarray(j,j+8192));return s;}
const bundle=JSON.parse(text(c.raw)),audit=JSON.parse(text(a.raw)),{bank,files}=C.parseTar(b.raw),magic=I.utf8("HEPTAJ2COLDv1\0\0\0"),shards=[];
for(let s=0;s<2;s++){
 const chunks=[magic];
 for(let ci=s*4;ci<s*4+4;ci++){
  const packet=bank.packets.find(x=>x.video_id===bundle.context_ids[ci]);
  for(let mode=0;mode<4;mode++){
   const raw=files[packet.inputs[mode].name],header=new Uint8Array(8),view=new DataView(header.buffer);
   header[0]=ci;header[1]=mode;view.setUint16(2,mode,true);view.setUint32(4,raw.length,true);chunks.push(header,raw);
  }
 }
 const bytes=new Uint8Array(chunks.reduce((n,x)=>n+x.length,0));let at=0;for(const chunk of chunks){bytes.set(chunk,at);at+=chunk.length;}shards.push(bytes);
}
const contexts=audit.contexts.map((tr,ci)=>({video_id:tr.video_id,context:ci,payload_count:4,
 payload_raw_bytes:tr.payloads.reduce((n,x)=>n+x.bytes,0),payload_descriptors_equal:4,leaf_quality_rows_equal:73,
 actual_root_state_f32_hex:tr.nodes[0].state_f32_hex,actual_root_public_sha256:tr.root_public_sha256,
 actual_child_public_sha256:tr.child_public_sha256,actual_public_histories_equal:true,complete_native_audit_equal:true}));
const args={route:"identity",audit,bundle,contexts,shards,bankBase64:input.bankBase64},
 positive=verify(args,I,gzipSource,codecSource);
need(positive.report.all_media_quality_history_equal&&positive.report.public_grouping.child_classes===32&&
 positive.report.exact_modal_quality_values_compared===2336,"complete literal root-identity framing and media equations");
const trials=[];
function negative(name,change){
 const next={...args,contexts:JSON.parse(JSON.stringify(contexts)),shards:shards.map(x=>x.slice())};change(next);
 let error=null;try{verify(next,I,gzipSource,codecSource);}catch(e){error=String(e.message??e);}
 need(error!==null,"synthetic rejection "+name);trials.push({name,rejected:true,error});
}
negative("truncated final raw media record",x=>x.shards[1]=x.shards[1].slice(0,-1));
negative("trailing byte after complete final record",x=>{const b=new Uint8Array(x.shards[1].length+1);b.set(x.shards[1]);x.shards[1]=b;});
negative("wrong first context index",x=>x.shards[0][16]=1);
negative("wrong actual public root state",x=>{const s=x.contexts[0].actual_root_state_f32_hex;x.contexts[0].actual_root_state_f32_hex=(s[0]==="0"?"1":"0")+s.slice(1);});
negative("wrong complete quality-row comparison",x=>x.contexts[0].leaf_quality_rows_equal=72);
return{schema:"hepta.j2.cold-media-existing-identity-fixture-check.v1",passed:true,
 actual_original_bank:C.pinBytes(b.compressed),actual_warm_cohort:C.pinBytes(c.compressed),actual_warm_audit:C.pinBytes(a.compressed),
 qualification_native_call_performed:false,fixture_is_actual_cold_result:false,
 fixture_construction:"Literal existing TRAIN8 raw root payloads, framed under the registered identity route. The complete_native_audit_equal field is an explicit fixture hypothesis, not a new native observation.",
 positive_media_semantics:positive.report,synthetic_negative_cases:trials,
 source_scope:{gzip:I.pinText(gzipSource),codec:I.pinText(codecSource),media:I.pinText(mediaSource)},
 new_native_calls:0,new_model_calls:0,H_calls:0,refs_changed:0};
}
