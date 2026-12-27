"use strict";

/* Freeze/load only. Root alone may invoke the returned function once after review. */
function makeJoint96Runner(bundle) {
  const need=(ok,m)=>{if(!ok)throw Error(m);};
  const members=new Map(bundle.members.map(m=>[m.path,m]));
  need(members.size===bundle.members.length,"unique frozen member paths");
  const raw=name=>{const m=members.get(name);need(m&&m.encoding==="utf-8","member:"+name);return m.content;};
  const helperRaw=raw("support/VERIFY_TRANSPORT.js");
  const H=Function(helperRaw)();
  need(H.utf8(helperRaw).length===9536&&
    H.sha256(helperRaw)==="045d1f58cb0b0ac239377eee92516b2002f32217ca612c4ea96534beb2e30877",
    "original independently reviewed helper text");
  for(const m of bundle.members){
    need(m.encoding==="utf-8"&&H.utf8(m.content).length===m.bytes&&
      H.sha256(m.content)===m.sha256,"whole member:"+m.path);
  }
  const request=H.losslessJSON(raw("RUN_ONCE_REQUEST.json"));
  const entry=raw("source/run_joint96_once.js");
  need(H.utf8(entry).length===request.entry.bytes&&H.sha256(entry)===request.entry.sha256,
    "fixed exact entry");
  const files={};
  for(const name of Object.keys(request.fixed_source_inputs))
    files[name]=raw((name.endsWith(".json")?"inputs/":"source/")+name);
  const run=Function(entry+"\nreturn runJointTaskConstructionOnce;")();
  let consumed=false;
  return function executeOneRegisteredConstruction() {
    need(!consumed,"this registered runner is single-use");consumed=true;
    const actual=run(files,{sha256Utf8:H.sha256,utf8Length:s=>H.utf8(s).length,
      parseJSON:H.losslessJSON,nowMilliseconds:()=>Date.now()});
    const original=JSON.stringify(actual,null,2)+"\n";
    const bytes=H.utf8(original).length,sha256=H.sha256(original);
    // Return the original even on an unexpected output-bound failure; never run the fit again.
    return {schema:"hepta.fit64.joint96-root-call-return.v1",
      output_within_bound:bytes<=request.result_utf8_limit,
      result_utf8:original,result_pin:{bytes,sha256},result:actual,
      science_entry_invocations:1,host_processes:0};
  };
}
