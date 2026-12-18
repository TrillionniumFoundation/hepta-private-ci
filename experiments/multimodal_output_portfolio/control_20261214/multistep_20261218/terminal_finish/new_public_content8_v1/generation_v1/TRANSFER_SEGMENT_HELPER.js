async function(start,length){
 const m=load("new8_generation_segment_manifest");let blobs=load("new8_generation_segment_transfer_blobs")||{},attempts=load("new8_generation_segment_attempts")||[];
 for(let i=start;i<Math.min(start+length,m.segments.length);i++){
  if(load("new8_generation_segment_chunk_"+i)){text({i,already_saved:true});continue}
  const s=m.segments[i],attempt=attempts.filter(x=>x.index===i).length+1;if(attempt>2){text({i,retry_cap:true});break}
  const request={host:"desktop",path:m.segment_root+"/"+s.name,offset:0,limit:65535,expected_version:s.version};
  const t0=Date.now();const r=await tools.mcp__codex_apps__h_binary_read(request);const t1=Date.now();
  const raw=r.content?.filter(x=>x.type==="text").map(x=>x.text).join("\n")??"";
  const b=await tools.mcp__codex_apps__github_create_blob({repository_full_name:"TrillionniumFoundation/hepta-private-ci",content:raw,encoding:"utf-8"});const t2=Date.now();
  blobs["segment_"+String(i).padStart(3,"0")+"_attempt"+attempt+".native.original.json"]=b.structuredContent.sha;
  attempts.push({index:i,attempt,request,response:r,read_elapsed_ms:t1-t0,git_persist_elapsed_ms:t2-t1});store("new8_generation_segment_transfer_blobs",blobs);store("new8_generation_segment_attempts",attempts);
  let p;try{p=JSON.parse(raw)}catch{}
  if(!p?.data_base64||p.offset!==0||p.next_offset!==s.bytes||p.size!==s.bytes||p.version!==s.version||!p.eof||p.chunk_sha256!==s.sha256){text({i,attempt,blob:b.structuredContent.sha,valid:false,original:raw});break}
  store("new8_generation_segment_chunk_"+i,r);text({i,attempt,blob:b.structuredContent.sha,valid:true,read_ms:t1-t0,git_ms:t2-t1});
 }
}
