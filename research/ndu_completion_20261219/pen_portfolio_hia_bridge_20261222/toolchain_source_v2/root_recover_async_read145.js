async function(key){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 const ack=load(key+"_ack");if(!ack?.operation_id)throw Error("read operation not admitted");
 if(load(key+"_verified"))return{complete:true,value:load(key+"_value"),pin:load(key+"_pin")};
 const pages=load(key+"_pages")||[];let offset=pages.at(-1)?.next_offset||0;
 while(!pages.at(-1)?.eof){
  if(pages.length>=64||offset>1048576)throw Error("read original payload limit");
  const raw=await tools.mcp__codex_apps__h_operation_result({operation_id:ack.operation_id,offset,limit:16384});store(key+"_last_raw",raw);const r=u(raw);
  if(!r.data_base64){store(key+"_state",r);return{complete:false,state:r};}
  const b=c.unb64(r.data_base64);
  if(r.operation_id!==ack.operation_id||r.offset!==offset||r.next_offset!==offset+b.length||r.total_bytes>1048576||r.next_offset>r.total_bytes||!r.immutable_snapshot||r.eof!==(r.next_offset===r.total_bytes))throw Error("exact async payload page");
  if(pages.length&&(r.total_bytes!==pages[0].total_bytes||r.result_sha256!==pages[0].result_sha256))throw Error("immutable payload identity");
  pages.push(r);store(key+"_pages",pages);offset=r.next_offset;
 }
 const full=new Uint8Array(offset);let at=0;for(const r of pages){const b=c.unb64(r.data_base64);full.set(b,at);at+=b.length;}
 if(c.sha(full)!==pages[0].result_sha256||offset!==pages[0].total_bytes)throw Error("full original payload hash");
 const s=c.dec(full);store(key+"_original_text",s);store(key+"_pin",{bytes:full.length,sha256:c.sha(full)});
 const original=c.parse(s);store(key+"_original",original);
 if(pages[0].payload_kind!=="native_result")throw Error("original read RPC error retained");
 const value=u(original);store(key+"_value",value);store(key+"_verified",true);
 return{complete:true,value,pin:load(key+"_pin")};
}
