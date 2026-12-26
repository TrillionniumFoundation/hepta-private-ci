async function(sequence){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 const key="hia146_mutation_"+String(sequence).padStart(2,"0");
 if(load(key+"_pending")||load(key+"_ack"))throw Error("Reconcile original v2 identity, never replay");
 const row=load("hia146_request_templates").requests.find(r=>r.sequence===sequence);
 if(!row||sequence<6||sequence>10||!load("hia146_source_publication"))throw Error("unpublished fixed v2 sequence");
 if(sequence>6&&!load("hia146_semantic_gate_"+(sequence-1)))throw Error("previous complete semantic gate required");
 const bindings=load("hia146_bindings");
 function resolve(v){if(Array.isArray(v))return v.map(resolve);if(v&&typeof v==="object"){if(Object.keys(v).length===1&&v.$bind){if(!bindings[v.$bind])throw Error("missing original alias "+v.$bind);return JSON.parse(JSON.stringify(bindings[v.$bind]));}return Object.fromEntries(Object.entries(v).map(([k,z])=>[k,resolve(z)]));}return v;}
 const request={sequence,tool:row.tool,bind_response_as:row.bind_response_as,args:resolve(row.args_template),source_publication:load("hia146_source_publication").commit,original_retention_publication:"ab190cee0c95786a977a15b23a99777ebe32984a",origin_guard_publication:load("hia144_origin_guard_publication").commit,previous_expired_context_failure:load("hia144_mutation_08_rejection_publication").commit,prior_v2_completion_publication:load("hia146_latest_completion_publication")?.commit||null};
 store(key+"_request",request);
 const path="research/ndu_completion_20261219/pen_portfolio_hia_bridge_20261222/toolchain_actual_v2/intent_"+String(sequence).padStart(2,"0")+".json";
 const pub=await eval("("+load("root_publish_new85")+")")([{path,content:JSON.stringify(request)+"\n"}],"HIA_INTENT146_"+sequence,"Freeze exact HIA v2 operation "+sequence);
 store(key+"_intent_publication",pub);store(key+"_pending",true);
 const raw=await tools["mcp__codex_apps__"+row.tool](request.args);store(key+"_ack_raw",raw);const ack=u(raw);store(key+"_ack",ack);
 return{sequence,publication:pub,status:ack.status,operation:ack.operation,request_id:ack.request_id};
}
