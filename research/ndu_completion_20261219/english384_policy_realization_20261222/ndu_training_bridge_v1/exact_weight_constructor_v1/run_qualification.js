"use strict";
return function runJoint96TrainingWeightQualification(input,sources,H){
  const sourcesExpected={"constructor_utf8":{"bytes":15771,"sha256":"aecae149ec7e6439830ff87168fe962aaf42837593dc648cf80f5d66d7e99f10"},"checker_utf8":{"bytes":16227,"sha256":"45b115fd8b87e98a1e073d4cbdc791fe5c4eb0fb2a3a9e552a26efe9b9a78deb"}};
  const caps={source_bytes:65536,input_characters:9437184,weight_bytes:4194304,
    check_bytes:131072,result_bytes:131072,hash_bytes:25165824,
    utf8_returned_bytes:50331648,utf8_calls:1000,hash_calls:16,wall_ms:125000};
  const t0=Date.now(),utility={hash_calls:0,hash_bytes:0,utf8_calls:0,utf8_returned_bytes:0};
  const r={schema:"hepta.FIT64.joint96.training-weight-qualification.v1",complete:false,
    first_error:null,phase:"source_admission",sources:sourcesExpected,caps,utility,
    constructor:{attempts:0,returns:0,complete:null,first_error:null,work:null},
    checker:{attempts:0,returns:0,complete:null,first_error:null,work:null},
    outputs:{weights:null,independent_check:null},scientific_calls:{
      model:0,head:0,fit:0,flow:0,exp:0,graph_construction:0,geometry:0},
    elapsed_ms:null};
  let weights_utf8=null,check_utf8=null;
  function need(b,s){if(!b)throw Error(s);}
  function clock(){need(Date.now()-t0<=caps.wall_ms,"qualification cooperative wall budget");}
  const util={
    utf8(text){need(typeof text==="string","utility UTF8 text");
      need(++utility.utf8_calls<=caps.utf8_calls,"UTF8 call budget");
      const b=H.utf8(text);utility.utf8_returned_bytes+=b.length;
      need(utility.utf8_returned_bytes<=caps.utf8_returned_bytes,"UTF8 returned-byte budget");return b;},
    sha256(bytes){need(++utility.hash_calls<=caps.hash_calls,"hash call budget");
      utility.hash_bytes+=bytes.length;need(utility.hash_bytes<=caps.hash_bytes,"hash byte budget");
      return H.sha256(bytes);}
  };
  function outputPin(raw,limit){const b=util.utf8(raw);need(b.length<=limit,"output byte budget");
    return {bytes:b.length,sha256:util.sha256(b)};}
  try{
    need(input&&Object.keys(input).sort().join(",")==="graph_utf8,policy_utf8,teacher_utf8","three original inputs");
    let chars=0;for(const name of Object.keys(input)){need(typeof input[name]==="string","original UTF8 text");chars+=input[name].length;}
    need(chars<=caps.input_characters,"bounded original text input");
    need(sources&&Object.keys(sources).sort().join(",")==="checker_utf8,constructor_utf8","two exact source modules");
    let sourceBytes=0;for(const name of Object.keys(sourcesExpected)){
      need(typeof sources[name]==="string","source text");const b=util.utf8(sources[name]);sourceBytes+=b.length;
      need(sourceBytes<=caps.source_bytes&&b.length===sourcesExpected[name].bytes
        &&util.sha256(b)===sourcesExpected[name].sha256,"fixed source bytes/hash: "+name);
    }
    clock();
    const build=Function(sources.constructor_utf8)(),check=Function(sources.checker_utf8)();
    need(typeof build==="function"&&typeof check==="function","fixed module interfaces");
    r.phase="constructor";r.constructor.attempts++;
    const made=build(input,util);r.constructor.returns++;
    need(made&&typeof made.original_utf8==="string"&&made.record,"constructor returned prefix");
    weights_utf8=made.original_utf8;r.outputs.weights=outputPin(weights_utf8,caps.weight_bytes);
    r.constructor.complete=made.record.complete;r.constructor.first_error=made.record.first_error;
    r.constructor.work=made.record.work;
    need(made.record.complete===true&&made.record.first_error===null,"constructor stopped; checker not invoked");
    clock();r.phase="independent_checker";r.checker.attempts++;
    const checked=check(input,weights_utf8,util);r.checker.returns++;
    check_utf8=JSON.stringify(checked)+"\n";r.outputs.independent_check=outputPin(check_utf8,caps.check_bytes);
    r.checker.complete=checked.complete;r.checker.first_error=checked.first_error;r.checker.work=checked.work;
    need(checked.complete===true&&checked.first_error===null&&checked.checked_rows===240,"independent exact check failed");
    clock();r.phase="complete";r.complete=true;
  }catch(e){r.first_error={name:e.name,message:e.message,phase:r.phase};}
  r.elapsed_ms=Date.now()-t0;
  const result_utf8=JSON.stringify(r)+"\n";
  need(H.utf8(result_utf8).length<=caps.result_bytes,"qualification result serialization cap");
  return {record:r,weights_utf8,check_utf8,result_utf8};
};
