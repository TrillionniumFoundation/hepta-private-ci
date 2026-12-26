async function(key,request,prerequisites,prefix){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 const publish=eval("("+load("root_publish_new85")+")");
 if(load(key+"_dispatch_pending")&&!load(key+"_H"))throw Error("Unknown previous dispatch: reconcile original identity");
 let intent=load(key+"_intent");
 if(intent&&JSON.stringify(intent.request)!==JSON.stringify(request))throw Error("Immutable request changed");
 if(!intent){intent={schema:"hepta.root.normal-ref-H-intent.v2",user_date:"2026-12-22",request,prerequisites,automatic_replay:false};store(key+"_intent",intent);}
 if(!load(key+"_intent_publication")){
  const pub=await publish([{path:prefix+key+"_INTENT.json",content:JSON.stringify(intent)+"\n"}],key+"_INTENT_PUBLICATION145","Freeze exact bounded host request "+key);
  store(key+"_intent_publication",pub);
 }
 if(!load(key+"_H")){
  store(key+"_dispatch_pending",true);
  const raw=await tools.mcp__codex_apps__h_process_start(request);store(key+"_H_raw",raw);const h=u(raw);store(key+"_H",h);
 }
 const h=load(key+"_H");
 const dispatch={schema:"hepta.root.normal-ref-H-dispatch.v2",intent_publication:load(key+"_intent_publication").commit,request,start_response:h};
 store(key+"_dispatch",dispatch);
 const pub=await publish([{path:prefix+key+"_DISPATCH.json",content:JSON.stringify(dispatch)+"\n"}],key+"_DISPATCH_PUBLICATION145","Retain original bounded host dispatch "+key);
 store(key+"_dispatch_publication",pub);
 return{start:h,publication:pub};
}
