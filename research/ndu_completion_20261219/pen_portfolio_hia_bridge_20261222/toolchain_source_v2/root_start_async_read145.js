async function(key,operation){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 const request={idempotency_key:"ndu-282018-read-"+key,operation};
 const old=load(key+"_request");if(old&&JSON.stringify(old)!==JSON.stringify(request))throw Error("immutable read operation request");
 if(!load(key+"_ack")){store(key+"_request",request);store(key+"_pending",true);const raw=await tools.mcp__codex_apps__h_operation_start(request);store(key+"_ack_raw",raw);store(key+"_ack",u(raw));}
 return load(key+"_ack");
}
