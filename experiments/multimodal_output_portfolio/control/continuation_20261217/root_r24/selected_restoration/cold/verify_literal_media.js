function verifyJ2ColdMediaEvidence(input,I,gzipSource,codecSource){
"use strict";
if(I.pinText(gzipSource).git_blob!=="12e222b5b90ed8907c64b1f09ef0d65212f96904"||I.pinText(codecSource).git_blob!=="a32dc71ad69281bf498c947013541253c5dc2da1")throw Error("whole fixed independent gzip/codec source");
const C=eval("("+codecSource+")")(I),gunzip=eval("("+gzipSource+")");
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const same=(a,b)=>stable(a)===stable(b),digest=x=>I.sha256(I.utf8(stable(x)+"\n"));
const route=input.route,audit=input.audit,bundle=input.bundle,records=input.contexts,shards=input.shards;
const heads={identity:0,selected_overwrite:72,selected_residual_quarter:72,numeric_identity_text_head:18}[route],payloadCount=4+heads;
need(Number.isInteger(heads)&&audit.contexts.length===8&&bundle.items.length===8&&records.length===8&&shards.length===2,"complete fixed route contexts and two whole media shards");
const bankZip=gunzip(input.bankBase64,3145728,I),bankPin=C.pinBytes(bankZip.compressed);
need(bankPin.git_blob==="a169781ac3cfdd59063f2f9428c26fea51e96c16"&&bankPin.bytes===1197506,"entire original bank archive");
const {bank,files}=C.parseTar(bankZip.raw),train=new Map(bank.packets.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
need(train.size===8&&bundle.context_ids.every(x=>train.has(x)),"same actual TRAIN8 bank targets only for independent scoring");
const payloads=Array.from({length:8},()=>[]),shardRows=[],magic=I.utf8("HEPTAJ2COLDv1\0\0\0");
let retainedBytes=0;
for(let s=0;s<2;s++){
 const data=shards[s];need(data instanceof Uint8Array&&data.length<=3642468&&C.eq(data.slice(0,16),magic),"whole bounded media shard/magic");
 const view=new DataView(data.buffer,data.byteOffset,data.byteLength);let at=16,rawBytes=0,count=0;
 for(let ci=s*4;ci<s*4+4;ci++)for(let pi=0;pi<payloadCount;pi++){
  need(at+8<=data.length,"complete media record header");const c=data[at],mode=data[at+1],id=view.getUint16(at+2,true),size=view.getUint32(at+4,true);at+=8;
  need(c===ci&&id===pi&&Number.isInteger(mode)&&mode>=0&&mode<4&&size<=32768&&(mode===0||size>0)&&at+size<=data.length,"ordered complete actual media instance");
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
const mask=hex("0000803f".repeat(4),16,"fixed actual completion mask"),roots=new Map(),children=new Map(),classSizes=[],contextRows=[],derivedItems=[];
let descriptorMatches=0,qualityMatches=0,historyMatches=0,rootLiteralMatches=0,decodedMedia=0;
for(let ci=0;ci<8;ci++){
 const tr=audit.contexts[ci],item=bundle.items[ci],record=records[ci],id=bundle.context_ids[ci],packet=train.get(id),data=payloads[ci];
 need(tr.video_id===item.video_id&&item.video_id===record.video_id&&record.video_id===id&&record.context===ci,"same ordered complete actual context");
 need(packet&&same(packet.mask,[1,1,1,1])&&data.length===tr.payloads.length&&data.length===record.payload_count&&data.length===payloadCount,"same complete restoration inputs and payload instances");
 const targets=packet.targets.map((x,m)=>C.decode(m,files[x.name],id+" target "+m)),qualities=[],payloadRows=[];
 let matches=0,contextRaw=0;
 for(let pi=0;pi<data.length;pi++){
  const p=data[pi],original=tr.payloads[pi];
  need(p.mode===original.mode,"actual payload modality has same fixed referenced position");
  const decoded=C.decode(p.mode,p.raw,id+" cold payload "+pi),q=C.pair(C.quality(p.mode,decoded,targets[p.mode]).q);decodedMedia++;
  const hash=I.sha256(p.raw),equal=p.raw.length===original.bytes&&hash===original.sha256;
  contextRaw+=p.raw.length;matches+=equal;qualities.push(q);
  payloadRows.push({payload:pi,mode:p.mode,bytes:p.raw.length,sha256:hash,quality:q,warm_descriptor_matches:equal});
  if(pi<4){need(p.mode===pi&&C.eq(p.raw,files[packet.inputs[pi].name]),"literal root raw bytes equal complete original input");rootLiteralMatches++;}
 }
 need(contextRaw===record.payload_raw_bytes&&record.payload_descriptors_equal<=matches,"actual whole media sizes and bounded full-descriptor comparison");
 const leafQuality=[];let rowsEqual=0;
 need(tr.leaves.length===73&&item.leaf_quality.length===73,"all73 physical leaves retained");
 for(let li=0;li<73;li++){
  const ids=tr.leaves[li].payload_ids;
  need(ids.length===4&&ids.every((p,m)=>Number.isInteger(p)&&p>=0&&p<data.length&&data[p].mode===m),"all four actual leaf references");
  const q=ids.map(p=>qualities[p]);leafQuality.push(q);rowsEqual+=same(q,tr.leaves[li].quality)&&same(q,item.leaf_quality[li]);
 }
 need(rowsEqual===record.leaf_quality_rows_equal,"independent complete codec quality rows agree with native comparison count");
 const state=hex(record.actual_root_state_f32_hex,64,"actual cold root F32 state");
 const view=new DataView(state.buffer);for(let j=0;j<16;j++)need(((view.getUint32(4*j,true)>>>23)&255)!==255,"finite actual public root state");
 const rootParts=[state,mask,...data.slice(0,4).map(x=>x.raw)],root=C.publicDigest(rootParts);
 need(root===record.actual_root_public_sha256,"actual literal cold root public-history digest");
 if(!roots.has(root))roots.set(root,roots.size);
 const childDigests=[],childClasses=[];
 for(let n=0;n<8;n++){
  const action=Math.floor(n/2),ids=tr.leaves[1+9*n].payload_ids;
  const digest=C.publicDigest([...rootParts,new Uint8Array([action]),...ids.map(p=>data[p].raw)]);
  need(digest===record.actual_child_public_sha256[n],"actual literal cold child public-history digest");
  if(!children.has(digest)){children.set(digest,children.size);classSizes.push(0);}
  const cl=children.get(digest);classSizes[cl]++;childClasses.push(cl);childDigests.push(digest);
 }
 const historiesSame=root===tr.root_public_sha256&&same(childDigests,tr.child_public_sha256);
 need(historiesSame===record.actual_public_histories_equal,"independent full public-history comparison");
 if(record.complete_native_audit_equal){
  need(matches===payloadCount&&rowsEqual===73&&historiesSame&&record.actual_root_state_f32_hex===tr.nodes[0].state_f32_hex,
       "whole native audit equality includes every independent raw/quality/history result");
 }
 descriptorMatches+=matches;qualityMatches+=rowsEqual;historyMatches+=Number(root===tr.root_public_sha256)+childDigests.filter((x,n)=>x===tr.child_public_sha256[n]).length;
 contextRows.push({video_id:id,payloads:payloadCount,raw_media_bytes:contextRaw,decoded_payloads:payloadCount,
  warm_descriptor_matches:matches,warm_leaf_quality_rows_equal:rowsEqual,all_warm_histories_equal:historiesSame,
  actual_root_class:roots.get(root),actual_child_classes:childClasses,
  actual_root_public_sha256:root,actual_child_public_sha256:childDigests,
  decoded_payload_quality_sha256:digest(payloadRows),decoded_leaf_quality_sha256:digest(leafQuality),
  original_root_payloads_literally_reproduced:4,complete_native_audit_equal:record.complete_native_audit_equal});
 const derived=JSON.parse(JSON.stringify(item));derived.leaf_quality=leafQuality;derived.root_class=roots.get(root);derived.child_classes=childClasses;
 derivedItems.push(derived);
}
const grouping={root_classes:roots.size,child_classes:children.size,physical_child_branches:64,physical_leaves:584,alias_branches_retained:64-children.size,class_sizes:classSizes};
need(grouping.root_classes===8&&grouping.child_classes>=32&&grouping.child_classes<=64&&classSizes.reduce((a,b)=>a+b,0)===64,"complete rebuilt literal public-history partition");
if(route==="identity")need(grouping.child_classes===32&&classSizes.every(x=>x===2),"identity joins both private innovations into same public history");
if(route==="numeric_identity_text_head")need(grouping.child_classes<=40,"only text selected emissions can split public history");
const allEqual=descriptorMatches===8*payloadCount&&qualityMatches===584&&historyMatches===72&&same(grouping,bundle.public_grouping);
return{items:derivedItems,report:{schema:"hepta.j2.cold-literal-media-independent.v1",route,all_media_decoded:true,
 all_cold_bytes_match_historical_warm_descriptors:descriptorMatches===8*payloadCount,
 all_exact_leaf_quality_rows_match_warm:qualityMatches===584,all_literal_public_histories_match_warm:historyMatches===72,
 all_media_quality_history_equal:allEqual,bank_gzip:bankPin,bank_tar_bytes:bankZip.raw.length,
 complete_bank_members:145,media_shards:shardRows,media_total_bytes:retainedBytes,
 payload_instances:8*payloadCount,independent_codec_decodes:decodedMedia,independent_target_codec_decodes:32,
 original_root_literal_byte_matches:rootLiteralMatches,whole_descriptor_matches:descriptorMatches,
 exact_modal_quality_values_compared:2336,complete_leaf_quality_rows_equal:qualityMatches,
 public_history_digests_reconstructed:72,public_history_digests_equal:historyMatches,
 public_grouping:grouping,contexts:contextRows,checks,codec_internal_checks:C.checks(),
 original_warm_generated_byte_arrays_unavailable:true,
 literal_comparison_scope:"Cold actual media against all old complete SHA/size descriptors; only original root media permit literal old byte comparison. No unavailable historical generated bytes are invented.",
 state_scope:"Actual cold root F32 state saved by frozen native forward is included verbatim in each public transcript. Independent neural/F32 kernel execution is not claimed.",
 target_scope:"Original target bytes are used only by this independent evaluator, never by the frozen forward.",
 new_native_calls:0,new_model_calls:0,H_calls:0,refs_changed:0}};
}