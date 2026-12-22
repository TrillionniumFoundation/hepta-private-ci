function reconstructN7CheckpointFromN6(n6Bytes,n6Edit,n7Selection,n7Edit,n7Layout,n7ManifestEntry,I){
const checks=[];const need=(v,s)=>{if(!v)throw Error(s);checks.push(s);};
const bytesHex=a=>Array.from(a,x=>x.toString(16).padStart(2,"0")).join("");
const word=h=>{need(typeof h==="string"&&/^[0-9a-f]{8}$/.test(h),"finite four-byte word encoding");return new Uint8Array(h.match(/../g).map(x=>parseInt(x,16)));};
need(n6Bytes.length===3308492&&n7ManifestEntry.bytes===n6Bytes.length,"same complete checkpoint length");
need(n6Edit.changed_words===1&&n6Edit.changed_slots.length===1&&n6Edit.changed_slots[0]===818353&&n6Edit.pixel===3518,"one frozen N6 edit");
need(n7Edit.changed_words===207&&n7Selection.selected_count===207&&n7Selection.selected.length===207,"exact N7 event count");
const row=n7Layout.layout.find(x=>x.name==="head3_b");
need(!!row&&row.offset===3259340&&row.bytes===49152&&row.shape.length===1&&row.shape[0]===12288,"frozen video bias layout");
const pixels=n7Selection.selected.map(x=>x.pixel),slots=pixels.map(x=>row.offset/4+x);
need(new Set(pixels).size===207&&pixels.every(x=>Number.isInteger(x)&&x>=0&&x<12288),"unique in-range events");
need(JSON.stringify(slots)===JSON.stringify(n7Edit.changed_slots)&&JSON.stringify(pixels)===JSON.stringify(n7Edit.selected_pixel_indices),"exact ordered changed slot manifest");
const seed=new Uint8Array(n6Bytes),undo=n7Selection.selected.find(x=>x.pixel===3518);
need(!!undo,"old edited pixel present with original before word");
seed.set(word(undo.before_f32_hex),818353*4);
const seedSha=I.sha256(seed);
need(seedSha===n6Edit.common_seed_sha256&&seedSha===n7Edit.common_seed_sha256&&seedSha==="e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1","complete restored same thetaF identity");
const output=new Uint8Array(seed);
for(const event of n7Selection.selected){
 const offset=row.offset+event.pixel*4,before=word(event.before_f32_hex),after=word(event.after_f32_hex);
 need(bytesHex(seed.slice(offset,offset+4))===bytesHex(before),"actual original word "+event.pixel);
 need(bytesHex(before)!==bytesHex(after),"nonzero event "+event.pixel);
 output.set(after,offset);
}
const actualChanges=[];for(let i=0;i<output.length;i+=4)if(bytesHex(output.slice(i,i+4))!==bytesHex(seed.slice(i,i+4)))actualChanges.push(i/4);
need(JSON.stringify(actualChanges)===JSON.stringify(n7Edit.changed_slots),"complete 827123-word traversal exact edit set");
const outputSha=I.sha256(output);need(outputSha===n7ManifestEntry.sha256&&outputSha===n7Layout.sha256,"complete N7 original checkpoint identity");
const header=I.utf8("blob "+output.length+"\0"),object=new Uint8Array(header.length+output.length);object.set(header);object.set(output,header.length);
return {bytes:output,pins:{bytes:output.length,sha256:outputSha,git_blob:I.sha1(object)},checks,restored_thetaF_sha256:seedSha,changed_words:actualChanges.length,method:"lossless reconstruction from fully received N6 checkpoint and actual frozen N7 before/after word records; full original manifest identity verified; no model execution"};
}
