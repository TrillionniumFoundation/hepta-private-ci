function restoreR3PhaseLossless(receiptText,chunks,manifestText,outerPin,base64,I,B,decodeSource){
 const need=(x,m)=>{if(!x)throw Error(m);},samePin=(a,b)=>a.bytes===b.bytes&&a.sha256===b.sha256&&a.git_blob===b.git_blob;
 const r=JSON.parse(receiptText),m=JSON.parse(manifestText);
 need(r.schema==="hepta.lossless-r3-phase-reception.v1"&&r.status==="LOSSLESS_TRANSPORT_READY"&&r.all_original_sources_unchanged&&r.native_zlib_roundtrip_equal&&r.scientific_runs===0&&r.source_or_registration_changes===0,"unchanged original transport");
 need(Number.isInteger(r.slot_index)&&r.slot_index>=0&&r.slot_index<8&&r.chunks.length>0&&r.chunks.length<400,"bounded actual slot");
 const slot=r.slot_index%4,familyIndex=r.slot_index<4?Math.floor(slot/2):1-Math.floor(slot/2),phase=r.slot_index<4?"probe_train":"pool_train";
 const sourceRoot="/home/qian-qi/HeptaRuntimeTasks/"+(r.slot_index<4?"ndu-r3-probe-v1-":"ndu-r3-pool-v1-")+String(slot).padStart(2,"0");
 need(r.phase===phase&&r.source_root===sourceRoot&&r.git_ref_changes===0&&m.schema==="hepta-r3-rog-phase-output-manifest-v1"&&m.phase===phase&&m.owning_task===sourceRoot.split("/").at(-1)&&m.allocation_family===["adaptive_vertex","simultaneous_dyadic16"][familyIndex]&&samePin(m.result,outerPin),"same exact R3 phase/root/original result");
 need(I.pinText(decodeSource).git_blob==="1f7fd883c99822917f67fd5785273376147ba699","whole fixed linear-base64 decoder");
 const seen=new Set(),encoded=r.chunks.map(x=>{need(!seen.has(x.path),"unique chunks");seen.add(x.path);need(typeof chunks[x.path]==="string"&&samePin(I.pinText(chunks[x.path]),x),"whole original encoded chunk");return chunks[x.path];}).join("");
 need(samePin(I.pinText(encoded),r.base64),"whole joined base64");
 const d=eval("("+decodeSource+")")(encoded,16<<20,I),frame=d.raw;need(samePin(B.pinBytes(d.compressed),r.zlib)&&samePin(B.pinBytes(frame),r.frame),"whole zlib and uncompressed frame");
 const magic=I.utf8("HEPTA-R3-PHASE-ORIGINALS-V1\n");need(magic.every((x,i)=>frame[i]===x),"frame magic");
 const dv=new DataView(frame.buffer,frame.byteOffset,frame.byteLength),headerLength=Number(dv.getBigUint64(magic.length,true)),start=magic.length+8;need(headerLength>0&&headerLength<=32768&&start+headerLength<=frame.length,"bounded complete header");
 const head=JSON.parse(B.utf8decode(frame.subarray(start,start+headerLength))),base=B.b64decode(base64);need(base.length===3308492&&samePin(B.pinBytes(base),r.base)&&samePin(head.base,r.base)&&head.slot_index===r.slot_index&&head.schema===r.schema&&head.phase===phase&&head.source_root===sourceRoot,"same whole original current and R3 phase");
 need(r.slot_index>=4||samePin(r.base,{bytes:3308492,sha256:"ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",git_blob:"183716f6470a63c4e51ca553ea7c915951b894da"}),"probe uses the actual rejected R2 expansion as CURRENT");
 const expected=new Map(m.files.map(x=>[x.path,x]));need(expected.size===m.files.length&&m.files.length<=8,"actual complete unique manifest");expected.set("ROG_RESULT.json",outerPin);expected.set("ROG_MANIFEST.json",I.pinText(manifestText));
 need(head.files.length===expected.size&&r.source_files.length===head.files.length,"all original file records");
 let offset=start+headerLength;const files=[];
 for(let index=0;index<head.files.length;index++){const row=head.files[index],want=expected.get(row.path),rr=r.source_files[index];need(want&&samePin(want,row)&&samePin(row,rr)&&rr.path===row.path&&rr.transform===row.transform,"exact original input and transform");expected.delete(row.path);
  need(Number.isInteger(row.bytes)&&row.bytes>=0&&row.bytes<=4194304&&offset+row.bytes<=frame.length,"original file frame bound");let bytes=frame.slice(offset,offset+row.bytes);offset+=row.bytes;
  if(row.transform==="xor-current-byte-planes"){need(row.path==="work/R3_CANDIDATE.f32"&&bytes.length===base.length&&bytes.length===3308492,"exact full candidate");const out=new Uint8Array(bytes.length),words=bytes.length/4;for(let n=0;n<words;n++)for(let j=0;j<4;j++)out[4*n+j]=base[4*n+j]^bytes[j*words+n];bytes=out;}else need(row.transform==="raw","known raw encoding");
  const pin=B.pinBytes(bytes);need(samePin(pin,row),"every full original restored byte identity");const binary=/\.(f32|gz)$/.test(row.path);files.push({path:row.path,pin,...(binary?{base64:B.b64encode(bytes)}:{text:B.utf8decode(bytes)})});
 }
 need(offset===frame.length&&expected.size===0,"one complete frame and exact inventory");
 return {phase,slot_index:r.slot_index,source_root:sourceRoot,files,receipt:I.pinText(receiptText),original_files:files.length,original_bytes:files.reduce((n,x)=>n+x.pin.bytes,0),compressed_bytes:d.compressed.length,frame_bytes:frame.length,all_original_bytes_verified:true,scientific_executions:0};
}