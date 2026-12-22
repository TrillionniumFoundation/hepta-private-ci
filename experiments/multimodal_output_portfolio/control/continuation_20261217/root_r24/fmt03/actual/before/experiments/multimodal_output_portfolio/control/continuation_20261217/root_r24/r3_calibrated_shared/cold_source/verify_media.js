function verifyR3ColdMediaEvidence(input,I,gzipSource,codecSource){
"use strict";
if(I.pinText(gzipSource).git_blob!=="38b13cb405c5ef89e08c58ea056c236280edb3ea"||I.pinText(codecSource).git_blob!=="a32dc71ad69281bf498c947013541253c5dc2da1")throw Error("whole fixed independent gzip/codec source");
const C=eval("("+codecSource+")")(I),gunzip=eval("("+gzipSource+")");
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const same=(a,b)=>stable(a)===stable(b),digest=x=>I.sha256(I.utf8(stable(x)+"\n"));
const family=input.allocation_family,audit=input.audit,bundle=input.bundle,records=input.contexts,shards=input.shards,payloadCount=28;
need(["adaptive_vertex","simultaneous_dyadic16"].includes(family)&&audit.contexts.length===8&&bundle.items.length===8&&records.length===8&&shards.length===2&&same(bundle.beta,["1","64"]),"complete positive-gate seven-leaf family and two whole media shards");
const bankZip=gunzip(input.bankBase64,3145728,I),bankPin=C.pinBytes(bankZip.compressed);
need(bankPin.git_blob==="a169781ac3cfdd59063f2f9428c26fea51e96c16"&&bankPin.bytes===1197506,"entire original bank archive");
const {bank,files}=C.parseTar(bankZip.raw),train=new Map(bank.packets.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
need(train.size===8&&bundle.context_ids.every(x=>train.has(x)),"same actual TRAIN8 bank targets only for independent scoring");
const payloads=Array.from({length:8},()=>[]),shardRows=[],magic=I.utf8("HEPTAR3COLDv1\0\0\0");
let retainedBytes=0;
for(let s=0;s<2;s++){
 const data=shards[s];need(data instanceof Uint8Array&&data.length<=3642468&&C.eq(data.slice(0,16),magic),"whole bounded media shard/magic");
 const view=new DataView(data.buffer,data.byteOffset,data.byteLength);let at=16,rawBytes=0,count=0;
 for(let ci=s*4;ci<s*4+4;ci++)for(let pi=0;pi<payloadCount;pi++){
  need(at+8<=data.length,"complete media record header");const c=data[at],mode=data[at+1],id=view.getUint16(at+2,true),size=view.getUint32(at+4,true);at+=8;
  need(c===ci&&id===pi&&Number.isInteger(mode)&&mode===pi%4&&size<=32768&&(mode===0||size>0)&&at+size<=data.length,"ordered complete actual media instance");
  const raw=data.slice(at,at+size);at+=size;rawBytes+=size;count++;payloads[ci].push({mode,raw});
 }
 need(at===data.length,"whole shard without trailing or missing record");retainedBytes+=data.length;
 shardRows.push({shard:s,records:count,raw_media_bytes:rawBytes,...C.pinBytes(data)});
}
need(retainedBytes<=7284936,"same two-file aggregate media bound");
function hex(s,n,label){
 need(typeof s==="string"&&s.length===n*2&&/^[0-9a-f]*$/.test(s),label+" exact hexadecimal bytes");
 return new Uint8Array(Array.from({length:n},(_,i)=>parseInt(s.slice(i*2,i*2+2),16)));
}
function allocationTag(k){
 need(Array.isArray(k)&&k.length===4&&k.every(v=>Number.isInteger(v)&&v>=0&&v<=65536)&&k.reduce((a,b)=>a+b,0)===65536,"actual complete dyadic16 allocation");
 const vertex=k.indexOf(65536);
 if(vertex>=0)return new Uint8Array([vertex]);
 const prefix=I.utf8("allocation-dyadic16-v1\0"),out=new Uint8Array(prefix.length+12);out.set(prefix);
 for(let m=0;m<4;m++){out[prefix.length+3*m]=(k[m]>>>16)&255;out[prefix.length+3*m+1]=(k[m]>>>8)&255;out[prefix.length+3*m+2]=k[m]&255;}
 return out;
}
const parentLeaves=[null,0,1,1,0,4,4];
function inSupport(mode,j){
 if(mode===1){const pixel=Math.floor(j/3),x=pixel%32,y=Math.floor(pixel/32);return x>=8&&x<24&&y>=8&&y<24;}
 if(mode===2)return j>=4000&&j<12000;
 if(mode===3)return j>=3072&&j<9216;
 return false;
}
function residualRows(data,decoded,ledger,expectedCounts,label){
 need(Array.isArray(ledger)&&ledger.length===28,"all warm residual instance rows");
 const out=[];let matches=0,changedTotal=0,squaredTotal=0n;
 const counters={initial:1,policy:3,pre_flow:3,post_flow:6,head:18,emit:0,decode:4,feedback:28};
 for(let i=0;i<28;i++){
  const mode=i%4,leaf=Math.floor(i/4),warm=ledger[i],p=data[i];
  need(warm&&warm.mode===mode&&same(warm.gate,["1","64"]),"warm residual fixed mode and gate");
  const source=leaf===0?null:4*parentLeaves[leaf]+mode;
  let changed=0,squared=0n,reused=false,emits=0,decodes=leaf===0?1:0;
  if(source!==null){
   const prior=data[source],prev=decoded[source],now=decoded[i];
   need(prev.length===now.length,"same complete decoded residual shape");
   for(let j=0;j<now.length;j++)if(now[j]!==prev[j]){
    need(mode>0&&inSupport(mode,j),"literal media unchanged outside known damage support");
    const d=BigInt(now[j]-prev[j]);changed++;squared+=d*d;
   }
   reused=C.eq(p.raw,prior.raw);
   need(reused===(changed===0),"zero integer residual reuses exact original bytes");
   if(mode===0)need(reused,"text bytes preserved exactly in numeric residual protocol");
   if(!reused){emits=1;decodes=1;counters.emit++;counters.decode++;}
  }
  const head=leaf===0||mode===0?0:1;
  need(head===0?warm.head_f32_sha256===null:typeof warm.head_f32_sha256==="string"&&/^[0-9a-f]{64}$/.test(warm.head_f32_sha256),"warm head identity or explicit bypass; no independent head execution claimed");
  const derived={mode,bytes:p.raw.length,sha256:I.sha256(p.raw),source_instance:source,reused_input_bytes:reused,
    changed_integer_coordinates:changed,integer_delta_square_sum:squared.toString(),
    primitive_emit_calls:emits,primitive_decode_calls:decodes,head_calls:head,
    gate:["1","64"],unmodified_outside_known_damage_support:true};
  const ok=warm.bytes===derived.bytes&&warm.sha256===derived.sha256&&warm.source_instance===source&&
    warm.reused_input_bytes===reused&&warm.changed_integer_coordinates===changed&&
    Number.isSafeInteger(warm.integer_delta_square_sum)&&BigInt(warm.integer_delta_square_sum)===squared&&
    warm.primitive_emit_calls===emits&&warm.primitive_decode_calls===decodes&&warm.head_calls===head&&
    warm.unmodified_outside_known_damage_support===true;
  matches+=Number(ok);changedTotal+=changed;squaredTotal+=squared;
  out.push({...derived,warm_integer_and_reuse_fields_equal:ok});
 }
 need(same(counters,expectedCounts),label+" cold actual call counters agree with complete residual branch semantics");
 return{matches,changed_integer_coordinates:changedTotal,integer_delta_square_sum:squaredTotal.toString(),rows:out,counters};
}

const mask=hex("0000803f".repeat(4),16,"fixed actual completion mask"),roots=new Map(),children=new Map(),classSizes=[],contextRows=[],derivedItems=[],rawRoots=[];
let descriptorMatches=0,qualityMatches=0,historyMatches=0,rootLiteralMatches=0,decodedMedia=0,ledgerMatches=0;
for(let ci=0;ci<8;ci++){
 const tr=audit.contexts[ci],item=bundle.items[ci],record=records[ci],id=bundle.context_ids[ci],packet=train.get(id),data=payloads[ci];
 need(tr.video_id===item.video_id&&item.video_id===record.video_id&&record.video_id===id&&record.context===ci,"same ordered complete actual context");
 need(packet&&same(packet.mask,[1,1,1,1])&&data.length===tr.payloads.length&&data.length===record.payload_count&&data.length===payloadCount,"same complete restoration inputs and payload instances");
 const targets=packet.targets.map((x,m)=>C.decode(m,files[x.name],id+" target "+m)),qualities=[],payloadRows=[],decodedPayloads=[];
 let matches=0,contextRaw=0;
 for(let pi=0;pi<data.length;pi++){
  const p=data[pi],original=tr.payloads[pi];
  need(p.mode===original.mode,"actual payload modality has same fixed referenced position");
  const decoded=C.decode(p.mode,p.raw,id+" cold payload "+pi),q=C.pair(C.quality(p.mode,decoded,targets[p.mode]).q);decodedMedia++;
  need(p.mode!==0||(decoded.length>=1&&decoded.length<=63),"structurally complete text, beyond codec-only empty UTF8 validity");decodedPayloads.push(decoded);
  const hash=I.sha256(p.raw),equal=p.raw.length===original.bytes&&hash===original.sha256;
  contextRaw+=p.raw.length;matches+=equal;qualities.push(q);
  payloadRows.push({payload:pi,mode:p.mode,bytes:p.raw.length,sha256:hash,quality:q,warm_descriptor_matches:equal});
  if(pi<4){need(p.mode===pi&&C.eq(p.raw,files[packet.inputs[pi].name]),"literal root raw bytes equal complete original input");rootLiteralMatches++;}
 }
 need(contextRaw===record.payload_raw_bytes&&Number.isInteger(record.payload_descriptors_equal)&&record.payload_descriptors_equal>=0&&record.payload_descriptors_equal<=matches,"actual whole media sizes and bounded full-descriptor comparison");
 need(same(tr.residual_ledger,item.residual_ledger),"same whole warm audit and compact residual ledger");
 const residual=residualRows(data,decodedPayloads,tr.residual_ledger,record.actual_counts,id);
 ledgerMatches+=residual.matches;
 rawRoots.push({split:"train",video_id:id,qualities:qualities.slice(0,4).map(exact=>({exact}))});
 const leafQuality=[];let rowsEqual=0;
 need(tr.leaves.length===7&&item.leaf_quality.length===7,"all seven physical leaves retained");
 for(let li=0;li<7;li++){
  const ids=tr.leaves[li].payload_ids;
  need(ids.length===4&&ids.every((p,m)=>Number.isInteger(p)&&p===4*li+m&&data[p].mode===m),"all four actual leaf references");
  const q=ids.map(p=>qualities[p]);leafQuality.push(q);rowsEqual+=same(q,tr.leaves[li].quality)&&same(q,item.leaf_quality[li]);
 }
 need(rowsEqual===record.leaf_quality_rows_equal,"independent complete codec quality rows agree with native comparison count");
 const state=hex(record.actual_root_state_f32_hex,64,"actual cold root F32 state");
 const view=new DataView(state.buffer);for(let j=0;j<16;j++)need(((view.getUint32(4*j,true)>>>23)&255)!==255,"finite actual public root state");
 const rootParts=[state,mask,...data.slice(0,4).map(x=>x.raw)],root=C.publicDigest(rootParts);
 need(root===record.actual_root_public_sha256,"actual literal cold root public-history digest");
 if(!roots.has(root))roots.set(root,roots.size);
 const childDigests=[],childClasses=[];
 const allocation=record.actual_root_allocation_counts,tag=allocationTag(allocation);
 need(family!=="adaptive_vertex"||allocation.some(x=>x===65536),"actual adaptive-vertex family allocation");
 for(let n=0;n<2;n++){
  const ids=Array.from({length:4},(_,m)=>4*(1+3*n)+m);
  const digest=C.publicDigest([...rootParts,tag,...ids.map(p=>data[p].raw)]);
  need(digest===record.actual_child_public_sha256[n],"actual literal cold child public-history digest");
  if(!children.has(digest)){children.set(digest,children.size);classSizes.push(0);}
  const cl=children.get(digest);classSizes[cl]++;childClasses.push(cl);childDigests.push(digest);
 }
 const historiesSame=root===tr.root_public_sha256&&same(childDigests,tr.child_public_sha256);
 need(historiesSame===record.actual_public_histories_equal,"independent full public-history comparison");
 if(record.complete_native_audit_equal){
  need(matches===payloadCount&&rowsEqual===7&&historiesSame&&residual.matches===28&&
       same(allocation,tr.controls[0].allocation_counts)&&record.actual_root_state_f32_hex===tr.nodes[0].state_f32_hex,
       "whole native audit equality includes every independent raw/quality/history result");
 }
 descriptorMatches+=matches;qualityMatches+=rowsEqual;historyMatches+=Number(root===tr.root_public_sha256)+childDigests.filter((x,n)=>x===tr.child_public_sha256[n]).length;
 contextRows.push({video_id:id,payloads:payloadCount,raw_media_bytes:contextRaw,decoded_payloads:payloadCount,
  warm_descriptor_matches:matches,warm_leaf_quality_rows_equal:rowsEqual,all_warm_histories_equal:historiesSame,
  actual_root_class:roots.get(root),actual_child_classes:childClasses,
  actual_root_public_sha256:root,actual_child_public_sha256:childDigests,actual_root_allocation_counts:allocation,
  residual_rows_equal:residual.matches,residual_derived_sha256:digest(residual.rows),
  changed_integer_coordinates:residual.changed_integer_coordinates,integer_delta_square_sum:residual.integer_delta_square_sum,
  decoded_payload_quality_sha256:digest(payloadRows),decoded_leaf_quality_sha256:digest(leafQuality),
  original_root_payloads_literally_reproduced:4,complete_native_audit_equal:record.complete_native_audit_equal});
 const derived=JSON.parse(JSON.stringify(item));derived.leaf_quality=leafQuality;derived.root_class=roots.get(root);derived.child_classes=childClasses;
 derivedItems.push(derived);
}
const grouping={root_classes:roots.size,child_classes:children.size,physical_child_branches:16,physical_leaves:56,alias_branches_retained:16-children.size,class_sizes:classSizes};
need(grouping.root_classes===8&&grouping.child_classes>=8&&grouping.child_classes<=16&&classSizes.reduce((a,b)=>a+b,0)===16,"complete rebuilt literal public-history partition");
const allEqual=descriptorMatches===224&&qualityMatches===56&&historyMatches===24&&ledgerMatches===224&&same(grouping,input.warm_public_grouping);
return{items:derivedItems,rawRoots,report:{schema:"hepta.r3.cold-literal-media-independent.v1",allocation_family:family,all_media_decoded:true,
 all_cold_bytes_match_historical_warm_descriptors:descriptorMatches===8*payloadCount,
 all_exact_leaf_quality_rows_match_warm:qualityMatches===56,all_literal_public_histories_match_warm:historyMatches===24,
 all_independently_derived_residual_rows_match_warm:ledgerMatches===224,residual_rows_compared:224,residual_rows_equal:ledgerMatches,
 all_media_quality_history_equal:allEqual,bank_gzip:bankPin,bank_tar_bytes:bankZip.raw.length,
 complete_bank_members:145,media_shards:shardRows,media_total_bytes:retainedBytes,
 payload_instances:8*payloadCount,independent_codec_decodes:decodedMedia,independent_target_codec_decodes:32,
 original_root_literal_byte_matches:rootLiteralMatches,whole_descriptor_matches:descriptorMatches,
 exact_modal_quality_values_compared:224,complete_leaf_quality_rows_equal:qualityMatches,
 public_history_digests_reconstructed:24,public_history_digests_equal:historyMatches,
 public_grouping:grouping,contexts:contextRows,checks,codec_internal_checks:C.checks(),
 original_warm_generated_byte_arrays_unavailable:true,
 literal_comparison_scope:"Cold actual media against all old complete SHA/size descriptors; only original root media permit literal old byte comparison. No unavailable historical generated bytes are invented.",
 state_scope:"Actual cold root F32 state saved by frozen native forward is included verbatim in each public transcript. Independent neural/F32 kernel execution is not claimed. Actual cold root allocation is retained separately and used to reconstruct its transcript; warm allocation is never substituted.",
 residual_scope:"Actual native integers and literal parent references prove support preservation, changed-coordinate count and squared delta. Warm head-word hashes are identity metadata, not independent neural head execution.",
 target_scope:"Original target bytes are used only by this independent evaluator, never by the frozen forward.",
 new_native_calls:0,new_model_calls:0,H_calls:0,refs_changed:0}};
}