function runCohortReferenceV1(modules,pinHelpers,specText,inputFiles,now) {
  "use strict";
  const requiredSpec={"bytes":4387,"sha256":"74a4fb04c87b4f20ba199481cb0d0061ea63b03a97a97fd79a102e014d47b795"};
  const out={schema:"hepta.ndu.survival-cohort.actual-reference.v1",complete:false,
    source_entry_calls:1,first_error:null,active:{phase:"initialization"},
    input_binding:[],case_results:[],checks:[],core_counts:null,oracle_counts:null,
    scope:{mathematical_reference_only:true,physical_observations:0,RNG_calls:0,H_calls:0,
      Rust_calls:0,Reader_calls:0,training_calls:0,prior_reference_entries:0,
      production_owner_adoption:false,cost_profile:"declared terminal cost only"}};
  let A=null,cohort=null,oracle=null,ports=null;
  function retain(error) {
    if (out.first_error!==null) return;
    out.first_error={name:error.name||"Error",kind:error.kind||null,code:error.code||null,
      message:String(error.message),stack:String(error.stack||""),stage:{...out.active},
      input_prefix:error.prefix||null,solve_prefix:error.solve_prefix||null,
      oracle_prefix:error.oracle_prefix||null};
    out.complete=false;
  }
  try {
    if (typeof now!=="function") throw Error("clock_port_required");
    A=modules.arithmetic.createCohortArithmetic(now);
    out.caps={...A.caps,input_files:11,input_bytes_each:65536,checks:2048,result_bytes:2097152};
    ports=Object.freeze({
      utf8_bytes:text=>pinHelpers.utf8(text).length,
      hash_utf8:text=>pinHelpers.sha256(pinHelpers.utf8(text))
    });
    out.active={phase:"fixed_spec_binding"};
    if (typeof specText!=="string" || specText.length>65536) throw Error("spec_size");
    A.pulse(Math.ceil(specText.length/64)+1);
    if (ports.utf8_bytes(specText)>65536) throw Error("spec_size");
    A.pulse(Math.ceil(ports.utf8_bytes(specText)/64)+1);
    if (ports.utf8_bytes(specText)!==requiredSpec.bytes || ports.hash_utf8(specText)!==requiredSpec.sha256)
      throw Error("fixed_spec_pin");
    const spec=JSON.parse(specText);
    if (spec.schema!=="hepta.ndu.survival-cohort.fixed-inputs.v1" || spec.inputs.length!==11)
      throw Error("fixed_spec_schema");
    const expectedNames=spec.inputs.map(item=>item.filename).sort();
    if (JSON.stringify(Object.keys(inputFiles).sort())!==JSON.stringify(expectedNames))
      throw Error("input_file_set");
    for (const item of spec.inputs) {
      out.active={phase:"fixed_input_binding",input:item.name};
      const text=inputFiles[item.filename];
      if (typeof text!=="string" || text.length>65536) throw Error("input_byte_cap");
      A.pulse(Math.ceil(text.length/64)+1);
      if (ports.utf8_bytes(text)>65536) throw Error("input_byte_cap");
      A.pulse(Math.ceil(ports.utf8_bytes(text)/64)+1);
      const actual={filename:item.filename,bytes:ports.utf8_bytes(text),sha256:ports.hash_utf8(text)};
      out.input_binding.push(actual);
      if (actual.bytes!==item.bytes || actual.sha256!==item.sha256) throw Error("fixed_input_pin");
    }
    out.active={phase:"reference_construction"};
    cohort=modules.cohort.createCohortReference(A,ports);
    oracle=modules.oracle.createFullHistoryOracle(A,ports);
    modules.checks.runCohortChecks(A,{cohort,oracle},inputFiles,spec,out);
    A.pulse();
    out.active={phase:"complete"};
    out.complete=true;
  } catch (error) {
    retain(error);
  }
  if (cohort!==null) out.core_counts=cohort.statistics();
  if (oracle!==null) out.oracle_counts=oracle.statistics();
  out.passed=out.checks.filter(row=>row.passed).length;
  out.failed=out.checks.filter(row=>!row.passed).length;
  if (A!==null) out.work=A.snapshot();
  if (ports!==null) {
    try {
      const size=ports.utf8_bytes(JSON.stringify(out));
      out.result_bytes_before_size_field=size;
      if (size>2097152) throw Error("result_byte_budget");
      if (out.first_error===null) { A.pulse(); out.work=A.snapshot(); }
      if (ports.utf8_bytes(JSON.stringify(out))>2097152) throw Error("result_byte_budget");
    } catch (error) { retain(error); if (A!==null) out.work=A.snapshot(); }
  }
  return out;
}
return {runCohortReferenceV1};
