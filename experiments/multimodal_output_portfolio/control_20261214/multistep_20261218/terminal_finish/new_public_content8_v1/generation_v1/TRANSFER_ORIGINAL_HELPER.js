async function (start, length) {
 const info=load("new8_generation_archive_info"),count=load("new8_generation_archive_chunk_count");
 let blobs=load("new8_generation_archive_transfer_blobs")||{},attempts=load("new8_generation_archive_attempts")||[];
 for(let i=start;i<Math.min(start+length,count);i++){
  if(load("new8_generation_archive_chunk_"+i)){text({i,already_saved:true});continue}
  const attempt=attempts.filter(x=>x.index===i).length+1;
  if(attempt>2){text({i,bounded_read_retry_exhausted:true});break}
  const request={host:"desktop",path:info.path,offset:i*65535,limit:65535,expected_version:info.version};
  const r=await tools.mcp__codex_apps__h_binary_read(request);
  const raw=r.content?.filter(x=>x.type==="text").map(x=>x.text).join("\n")??"";
  const b=await tools.mcp__codex_apps__github_create_blob({repository_full_name:"TrillionniumFoundation/hepta-private-ci",content:raw,encoding:"utf-8"});
  const name="chunk_"+String(i).padStart(3,"0")+"_attempt"+attempt+".native.original.json";
  blobs[name]=b.structuredContent.sha;attempts.push({index:i,attempt,request,response:r});
  store("new8_generation_archive_transfer_blobs",blobs);store("new8_generation_archive_attempts",attempts);
  let p;try{p=JSON.parse(raw)}catch{}
  if(!p?.data_base64||p.offset!==request.offset||p.next_offset!==Math.min(info.size,(i+1)*65535)||p.size!==info.size||p.version!==info.version||p.eof!==(i===count-1)){
   text({i,attempt,blob:b.structuredContent.sha,valid:false,original:raw});break
  }
  store("new8_generation_archive_chunk_"+i,r);text({i,attempt,blob:b.structuredContent.sha,valid:true});
 }
}
