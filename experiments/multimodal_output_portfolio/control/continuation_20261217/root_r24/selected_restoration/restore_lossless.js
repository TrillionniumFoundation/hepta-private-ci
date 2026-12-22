function restoreJ2Lossless(receiptText,chunks,manifestText,outerPin,I,B,decodeSource){
 const need=(x,m)=>{if(!x)throw Error(m);},samePin=(a,b)=>a.bytes===b.bytes&&a.sha256===b.sha256&&a.git_blob===b.git_blob;
 need(I.pinText(decodeSource).git_blob==="83e0a6223765cf593a90637f95c4f2fab8df8768","qualified bounded whole zlib decoder");
 const r=JSON.parse(receiptText),m=JSON.parse(manifestText);
 need(r.schema==="hepta.lossless-j2-reception.v1"&&r.status==="LOSSLESS_TRANSPORT_READY"&&r.all_original_sources_unchanged&&r.native_zlib_roundtrip_equal&&r.scientific_runs===0&&r.source_or_registration_changes===0&&r.git_ref_changes===0,"unchanged original transport");
 need(Number.isInteger(r.route_index)&&r.route_index>=0&&r.route_index<4&&r.chunks.length>0&&r.chunks.length<400,"bounded actual route");
 const seen=new Set(),encoded=r.chunks.map(x=>{need(!seen.has(x.path),"unique chunks");seen.add(x.path);need(typeof chunks[x.path]==="string"&&samePin(I.pinText(chunks[x.path]),x),"whole original encoded chunk");return chunks[x.path];}).join("");
 need(samePin(I.pinText(encoded),r.base64),"whole joined base64");
 const d=eval("("+decodeSource+")")(encoded,16<<20,I),frame=d.raw;
 need(samePin(B.pinBytes(d.compressed),r.zlib)&&samePin(B.pinBytes(frame),r.frame),"whole zlib and uncompressed frame");
 const magic=I.utf8("HEPTA-J2-ORIGINALS-V1\n");need(frame.length>magic.length+8&&magic.every((x,i)=>frame[i]===x),"frame magic");
 const dv=new DataView(frame.buffer,frame.byteOffset,frame.byteLength),headerLength=Number(dv.getBigUint64(magic.length,true)),start=magic.length+8;
 need(Number.isSafeInteger(headerLength)&&headerLength>0&&headerLength<=32768&&start+headerLength<=frame.length,"bounded complete header");
 const head=JSON.parse(B.utf8decode(frame.subarray(start,start+headerLength)));
 need(head.route_index===r.route_index&&head.schema===r.schema,"same route header");
 const expected=new Map(m.files.map(x=>[x.path,x]));need(expected.size===7&&m.files.length===7,"actual complete unique seven-file manifest");
 need(!expected.has("ROG_RESULT.json")&&!expected.has("ROG_MANIFEST.json"),"separate envelope artifacts");
 expected.set("ROG_RESULT.json",outerPin);expected.set("ROG_MANIFEST.json",I.pinText(manifestText));
 need(head.files.length===9&&r.source_files.length===9,"all nine original records");
 let offset=start+headerLength;const files=[];
 for(let index=0;index<head.files.length;index++){
  const row=head.files[index],want=expected.get(row.path),rr=r.source_files[index];
  need(want&&samePin(want,row)&&samePin(row,rr)&&rr.path===row.path,"exact original file record");expected.delete(row.path);
  need(Number.isInteger(row.bytes)&&row.bytes>=0&&row.bytes<=4194304&&offset+row.bytes<=frame.length,"original file frame bound");
  const bytes=frame.slice(offset,offset+row.bytes);offset+=row.bytes;const pin=B.pinBytes(bytes);
  need(samePin(pin,row),"every original full byte identity");
  files.push({path:row.path,pin,...(/\.gz$/.test(row.path)?{base64:B.b64encode(bytes)}:{text:B.utf8decode(bytes)})});
 }
 need(offset===frame.length&&expected.size===0,"one complete frame and exact inventory");
 return {files,receipt:I.pinText(receiptText),original_files:files.length,original_bytes:files.reduce((n,x)=>n+x.pin.bytes,0),compressed_bytes:d.compressed.length,frame_bytes:frame.length,all_original_bytes_verified:true,scientific_executions:0};
}