function replayReferenceHeadPackage(texts, manifest, I) {
  "use strict";
  let identityChecks=0;
  function need(v,s){if(!v)throw Error(s);identityChecks++;}
  function identity(actual,want){return actual.bytes===want.bytes&&actual.sha256===want.sha256&&actual.git_blob===want.git_blob;}
  for(const [name,row]of Object.entries(manifest.inputs)){need(typeof texts[name]==="string","missing source:"+name);need(identity(I.pinText(texts[name]),row.pin),"whole source identity:"+name);}
  const protocol=JSON.parse(texts.protocol),extraction=JSON.parse(texts.parameter_extraction);
  const core=eval("("+texts.core_checker+")")({oracle_source:texts.oracle,implementation_source:texts.simulator,protocol});
  const coreSmall={...core};delete coreSmall.native_fixture;
  need(JSON.stringify(coreSmall,null,2)+"\n"===texts.core_result,"complete core result bytes");
  need(JSON.stringify(core.native_fixture,null,2)+"\n"===texts.fixtures,"complete independent fixture bytes");
  need(core.native_fixture.primitive.map(x=>[x.op,x.a,x.b,x.word||"!"+x.error].join("\t")).join("\n")+"\n"===texts.primitives_tsv,"primitive TSV derived exactly");
  need(core.native_fixture.activation.map(x=>[x.x,x.word||"!"+x.error].join("\t")).join("\n")+"\n"===texts.activation_tsv,"activation TSV derived exactly");
  const result=eval("("+texts.parameter_checker+")")({oracle_source:texts.oracle,implementation_source:texts.simulator,binary_codec_source:texts.binary_codec,integrity:I,parameter_base64:texts.parameter_base64,extraction,protocol});
  need(JSON.stringify(result,null,2)+"\n"===texts.parameter_result,"complete fixed-head result bytes");
  const plan=JSON.parse(texts.native_plan),B=eval("("+texts.binary_codec+")")();
  for(const file of plan.files){
    const source=Object.values(manifest.inputs).find(x=>x.pin.git_blob===(file.encoded_pin||file.pin).git_blob);
    need(!!source,"native file source mapped:"+file.path);
    const name=Object.keys(manifest.inputs).find(k=>manifest.inputs[k]===source),raw=texts[name];
    if(file.encoding==="base64"){need(identity(B.pin(B.decode(raw),I),file.decoded_pin),"native decoded file:"+file.path);}else{need(identity(I.pinText(raw),file.pin),"native text file:"+file.path);}
  }
  const methodNames=Array.from(texts.tests.matchAll(/#\[test\]\s*fn\s+([A-Za-z0-9_]+)\s*\(/g),x=>x[1]);
  need(JSON.stringify(methodNames)===JSON.stringify(plan.exact_test_inventory),"actual five test declarations");
  need(!/\b(?:f32|f64|u128|unsafe)\b/.test(texts.rust.replace(/\/\/[^\n]*/g,"")),"integer-only production syntax");
  need(plan.process_start_request_available===false,"no fabricated H request");
  return {schema:"hepta.reference-head.package-replay.v1",identity_checks:identityChecks,core_checks:core.checks,fixed_parameter_checks:result.checks,core_complete_bytes_reproduced:true,fixture_complete_bytes_reproduced:true,fixed_head_complete_bytes_reproduced:true,native_files:plan.files.length,native_test_methods:methodNames.length,native_executed:false,old_mkl_uniform_bridge_closed:false,head_output_words_independently_compared:result.independent_complete_head_output_words};
}