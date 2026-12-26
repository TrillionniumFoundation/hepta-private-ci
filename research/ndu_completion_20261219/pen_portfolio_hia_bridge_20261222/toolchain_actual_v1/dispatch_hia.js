async function(sequence){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 const key="hia144_mutation_"+String(sequence).padStart(2,"0");
 if(load(key+"_pending")||load(key+"_ack"))throw Error("Reconcile existing HIA identity, never replace");
 if(!load("hia144_origin_guard_publication"))throw Error("missing published origin guard");
 const t=c.parse(load("hia142_prerequisite_payloads")["HIA_REQUEST_TEMPLATES.json"].content).requests.find(r=>r.sequence===sequence);
 if(!t||sequence<6||sequence>10)throw Error("fixed sequence");
 if(sequence>6&&!load("hia144_semantic_gate_"+(sequence-1)))throw Error("previous semantic gate not closed");
 const bindings=load("hia144_bindings");
 function resolve(v){if(Array.isArray(v))return v.map(resolve);if(v&&typeof v==="object"){if(Object.keys(v).length===1&&v.$bind){const r=bindings[v.$bind];if(!r)throw Error("missing original binding "+v.$bind);return JSON.parse(JSON.stringify(r));}return Object.fromEntries(Object.entries(v).map(([k,z])=>[k,resolve(z)]));}return v;}
 const request={sequence,tool:t.tool,bind_response_as:t.bind_response_as,args:resolve(t.args_template),source_publication:load("hia144_source_publication").commit,origin_guard_publication:load("hia144_origin_guard_publication").commit,prior_completions_publication:load("hia144_latest_completion_publication").commit};
 store(key+"_request",request);
 const path="research/ndu_completion_20261219/pen_portfolio_hia_bridge_20261222/toolchain_actual_v1/intent_"+String(sequence).padStart(2,"0")+".json";
 const pub=await eval("("+load("root_publish_new85")+")")([{path,content:JSON.stringify(request)+"\n"}],"HIA_INTENT144_"+sequence,"Freeze exact HIA portfolio operation "+sequence);
 store(key+"_intent_publication",pub);store(key+"_pending",true);
 const raw=await tools["mcp__codex_apps__"+t.tool](request.args);store(key+"_ack_raw",raw);const ack=u(raw);store(key+"_ack",ack);
 return{sequence,publication:pub,status:ack.status,operation:ack.operation,request_id:ack.request_id};
}
