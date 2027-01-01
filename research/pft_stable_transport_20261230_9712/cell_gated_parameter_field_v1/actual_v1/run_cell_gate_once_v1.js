function runCellGateOnceV1(source, input) {
  "use strict";
  const trace = {};
  const entered = Date.now();
  let output = null, thrown = null;
  try {
    const make = new Function(source + "\nreturn createCellGateConstructorV8;")();
    output = make().construct(input, trace);
  } catch (error) {
    thrown = {type:String(error && error.name || "Error"),message:String(error && error.message || "")};
  }
  const returned = Date.now();
  return {
    schema:"pft.cell-gated-head.v8-owning-run.v1",
    execution_location:"functions.exec V8 isolate",
    attempts:1,
    source_bytes:20106,
    source_sha256:"9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301",
    source_blob:"a765da58cc439521b2a5a52e272480b09eb39406",
    old_rule_commit:"6b3a5c9a147a8da05e23883e0dad0291989ae8a4",
    output,
    partial_trace_if_thrown:thrown ? trace : null,
    thrown,
    elapsed_Date_now_milliseconds:returned-entered,
    clock_scope:"factory compilation and one construct; excludes input retrieval, owning result serialization, durable write and publication",
    cpu_seconds:null,
    max_rss_bytes:null,
    original_cloud_requests_executed:false,
    native_gated_module_executed:false,
    model_calls:0,
    new64_input_reads:0
  };
}
