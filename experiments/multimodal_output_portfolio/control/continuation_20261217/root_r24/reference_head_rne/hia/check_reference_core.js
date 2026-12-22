function makeHiaReferenceHeadChecks(I,C,makeInterpreter,makeOracle){
  "use strict";
  const status={NonFinite:1,Overflow:2,DivisionByZero:3,OutOfDomain:4,Shape:5,InvalidRequest:6,ParameterRange:7,AllocationFailure:8};
  const word=x=>Number.parseInt(x,16),hex=x=>(x>>>0).toString(16).padStart(8,"0");
  function base(core,interpreterSource){
    const rows=[];let checks=0;const need=(ok,label)=>{checks++;if(!ok)throw Error("HIA reference check: "+label);};
    const run=makeInterpreter(core),pin=o=>I.pinText(JSON.stringify(o,null,2)+"\n");
    return {run,need,rows,count:()=>checks,bindings:{core:pin(core),interpreter:I.pinText(interpreterSource)}};
  }
  function outcome(call){try{return hex(call());}catch(e){if(!(e.message in status))throw e;return "!"+e.message;}}
  function expected(x){return x[0]==="!"?{word:0,status:status[x.slice(1)]}:{word:word(x),status:0};}
  function request(op,a,b){const r=new Uint8Array(12),d=new DataView(r.buffer);d.setUint32(0,op,true);d.setUint32(4,a,true);d.setUint32(8,b,true);return r;}
  function primitiveFixtures(core,interpreterSource,primitiveTsv,activationTsv){
    const B=base(core,interpreterSource),{run,need}=B,O=makeOracle();
    const p=primitiveTsv.trimEnd().split("\n").map(r=>r.split("\t"));
    const a=activationTsv.trimEnd().split("\n").map(r=>r.split("\t"));
    need(p.length===2580&&a.length===583,"frozen complete row counts");
    let steps=0,calls=0,errors=0,maxDepth=0;
    for(const [i,row]of p.concat(a.map(r=>["activation",r[0],"00000000",r[1]])).entries()){
      const [op,ah,bh,eh]=row,aw=word(ah),bw=word(bh);
      need(row.length===4&&["add","mul","div","activation"].includes(op)&&/^[0-9a-f]{8}$/.test(ah)&&/^[0-9a-f]{8}$/.test(bh),"fixture syntax "+i);
      const oracle=outcome(()=>op==="activation"?O.rWord(aw):O.binary(op,aw,bw));
      need(oracle===eh,"exact rational oracle fixture "+i);
      const ex=expected(eh),fn=op==="activation"?"rne_rational_tanh_bits":"rne_"+op+"_bits";
      const direct=run.run(fn,op==="activation"?[BigInt(aw)]:[BigInt(aw),BigInt(bw)]);
      need(direct.values[0]===BigInt(ex.word)&&direct.values[1]===BigInt(ex.status),"Core function "+i);
      const input=request({add:0,mul:1,div:2,activation:3}[op],aw,bw),output=new Uint8Array(4).fill(0xa5);
      const result=run.run("reference_primitive_rne",[run.readbuf(input),run.mutbuf(output)]);
      need(result.values[0]===BigInt(ex.status),"primitive wire status "+i);
      if(ex.status===0)need(new DataView(output.buffer).getUint32(0,true)===ex.word,"complete primitive response "+i);
      else {need(output.every(x=>x===0xa5),"primitive rejected response unchanged "+i);errors++;}
      for(const r of [direct,result]){steps+=r.stats.steps;calls+=r.stats.calls;maxDepth=Math.max(maxDepth,r.stats.maxDepth);}
    }
    return {schema:"hepta.hia.reference-head.exact-primitives.v1",checks:B.count(),bindings:{...B.bindings,primitives:I.pinText(primitiveTsv),activation:I.pinText(activationTsv)},structural:run.structural,
      rows:p.length+a.length,primitive_rows:p.length,activation_rows:a.length,explicit_error_rows:errors,all_direct_and_wire_equal:true,
      interpreted_steps:steps,interpreted_calls:calls,interpreted_max_depth:maxDepth,official_hia_admission:false,native_executed:false};
  }
  function headRequest(spec){
    const request=new Uint8Array(72),d=new DataView(request.buffer);request.set([72,82,70,49]);d.setInt32(4,spec.sigma,true);
    for(let i=0;i<16;i++)d.setUint32(8+4*i,word(spec.input_words[i]),true);return request;
  }
  function headCase(core,interpreterSource,parameterBase64,spec){
    const B=base(core,interpreterSource),{run,need}=B,parameters=C.decode(parameterBase64.trim()),expectedBytes=C.decode(spec.response_base64.trim()),input=headRequest(spec),output=new Uint8Array(12292).fill(0xa5);
    need(parameters.length===208896&&expectedBytes.length===12292,"fixed bytes");
    const original=C.pin(parameters,I),inputPin=C.pin(input,I);
    const result=run.run("reference_head_rne",[run.readbuf(parameters),run.readbuf(input),run.mutbuf(output)]);
    need(result.values[0]===0n,"complete head returned success");
    for(let i=0;i<output.length;i++)need(output[i]===expectedBytes[i],"complete head byte "+i);
    need(JSON.stringify(C.pin(output,I))===JSON.stringify(spec.response_pin),"exact response pin");
    need(JSON.stringify(C.pin(parameters,I))===JSON.stringify(original)&&JSON.stringify(C.pin(input,I))===JSON.stringify(inputPin),"inputs unchanged");
    need(result.stats.attempts===1&&result.stats.allocations===1&&result.stats.frees===1&&result.stats.peakBytes===12356&&result.stats.loansStarted===2&&result.stats.loansEnded===2,"exact temporary lifecycle");
    return {schema:"hepta.hia.reference-head.exact-head.v1",checks:B.count(),bindings:B.bindings,name:spec.name,parameter_pin:original,request_pin:inputPin,response_pin:C.pin(output,I),response_base64:C.encode(output)+"\n",equal_complete_bytes:true,stats:result.stats,official_hia_admission:false,native_executed:false};
  }
  function errorCases(core,interpreterSource){
    const B=base(core,interpreterSource),{run,need}=B;
    const zeroSpec={sigma:0,input_words:Array(16).fill("00000000")};
    const cases=[
      {name:"parameter_shape",status:5,configure:x=>{x.parameters=new Uint8Array(208895);}},
      {name:"request_shape",status:5,configure:x=>{x.request=new Uint8Array(71);}},
      {name:"response_shape",status:5,configure:x=>{x.response=new Uint8Array(12291).fill(0xa5);}},
      {name:"request_magic",status:6,configure:x=>{x.request[0]=0;}},
      {name:"sigma_outside_contract",status:6,configure:x=>{new DataView(x.request.buffer).setUint32(4,2,true);}},
      {name:"input_nonfinite",status:1,configure:x=>{new DataView(x.request.buffer).setUint32(8,0x7f800000,true);}},
      {name:"input_above_cube",status:4,configure:x=>{new DataView(x.request.buffer).setUint32(8,0x3f800001,true);}},
      {name:"last_parameter_nonfinite",status:1,configure:x=>{new DataView(x.parameters.buffer).setUint32(208892,0x7fc00001,true);}},
      {name:"last_parameter_range",status:7,configure:x=>{new DataView(x.parameters.buffer).setUint32(208892,0x40800001,true);}},
      {name:"allocation_failed_empty_owner",status:8,configure:x=>{x.heapLimit=0;}},
      {name:"last_output_activation_rejected",status:4,configure:x=>{new DataView(x.parameters.buffer).setUint32(208892,0x40000000,true);}}
    ];
    const rows=[];
    for(const spec of cases){
      const x={parameters:new Uint8Array(208896),request:headRequest(zeroSpec),response:new Uint8Array(12292).fill(0xa5),heapLimit:12356};spec.configure(x);
      const initial=[C.pin(x.parameters,I),C.pin(x.request,I),C.pin(x.response,I)];
      const r=run.run("reference_head_rne",[run.readbuf(x.parameters),run.readbuf(x.request),run.mutbuf(x.response)],{heapLimit:x.heapLimit});
      need(r.values[0]===BigInt(spec.status),spec.name+" exact status");
      need(JSON.stringify(initial)===JSON.stringify([C.pin(x.parameters,I),C.pin(x.request,I),C.pin(x.response,I)]),spec.name+" all external bytes unchanged");
      if(spec.name==="last_output_activation_rejected")need(r.stats.allocations===1&&r.stats.frees===1&&r.stats.peakBytes===12356&&r.stats.loansStarted===1&&r.stats.loansEnded===1,"late cleanup");
      else if(spec.name==="allocation_failed_empty_owner")need(r.stats.attempts===1&&r.stats.allocations===0&&r.stats.loansStarted===0,"empty failed owner cleaned");
      else need(r.stats.attempts===0&&r.stats.peakBytes===0,"pre-allocation rejection");
      rows.push({name:spec.name,status:spec.status,response_unchanged:true,stats:r.stats});
    }
    for(const [name,inputSize,outputSize,op,code]of [["primitive_request_shape",11,4,0,5],["primitive_response_shape",12,3,0,5],["primitive_bad_opcode",12,4,4,6]]){
      const input=new Uint8Array(inputSize),output=new Uint8Array(outputSize).fill(0xa5);new DataView(input.buffer).setUint32(0,op,true);
      const r=run.run("reference_primitive_rne",[run.readbuf(input),run.mutbuf(output)]);
      need(r.values[0]===BigInt(code)&&output.every(v=>v===0xa5),name);
      rows.push({name,status:code,response_unchanged:true,stats:r.stats});
    }
    return {schema:"hepta.hia.reference-head.error-values.v1",checks:B.count(),bindings:B.bindings,cases:rows,
      allocation_failure_kind:"independent interpreter heap quota; not observed native allocator fault",
      excludes:["native pointer validity","host termination","abort traps","arbitrary budget interruption"],official_hia_admission:false,native_executed:false};
  }
  function mutationControls(core,interpreterSource){
    const B=base(core,interpreterSource),{run,need}=B,O=makeOracle();
    const aw=1,bw=0x3f000000,expectedWord=O.binary("mul",aw,bw);
    const before=run.run("rne_mul_bits",[BigInt(aw),BigInt(bw)]);
    need(expectedWord===0&&before.values[0]===0n&&before.values[1]===0n,"unmutated ties-even control");
    const mutant=JSON.parse(JSON.stringify(core)),f=mutant.functions.find(f=>f.name==="rne_right_even"),b=f.blocks.find(b=>b.id==="ordinary");
    const selected=b.ops.filter(i=>i.op==="compare.gt");need(selected.length===1,"unique rounding tie mutant");
    selected[0].op="compare.ge";
    const wrong=makeInterpreter(mutant).run("rne_mul_bits",[BigInt(aw),BigInt(bw)]);
    need(wrong.values[0]===1n&&wrong.values[1]===0n&&wrong.values[0]!==BigInt(expectedWord),"wrong ties-up Core is rejected by exact expected result");
    const packed=1n<<32n,high=packed>>32n,low=BigInt.asUintN(32,packed);
    need(high===1n&&low===0n,"u32 ABI truncation concrete false-success counterexample");
    return {schema:"hepta.hia.reference-head.counterexamples.v1",checks:B.count(),bindings:B.bindings,
      rounding:{a_hex:hex(aw),b_hex:hex(bw),oracle_hex:hex(expectedWord),unmutated_hex:hex(Number(before.values[0])),mutant_hex:hex(Number(wrong.values[0])),mutation:"rne_right_even/ordinary unique compare.gt to compare.ge"},
      abi_truncation:{packed_decimal:packed.toString(),abi_status:Number(high),core_status:Number(low),required_return_type:"c_uint64",must_reject_abi_nonzero:true},
      official_hia_admission:false,native_executed:false};
  }
  return {primitiveFixtures,headCase,errorCases,mutationControls};
}
