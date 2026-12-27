"use strict";

/*
 * Source-only single-call entry. Root supplies complete frozen text and already-reviewed
 * SHA256/UTF8 helpers. This file does nothing until runJointTaskConstructionOnce is called.
 * The 120s wall check is cooperative; it is not an OS CPU/RSS limit.
 */
function runJointTaskConstructionOnce(files,helpers) {
  const PINS={
  "task_packet_sets.js": {
    "bytes": 1301,
    "sha256": "f89a8b94b60b7b22501a2665beff80b1b0bb257ea286fbd9e4fdea8d3d65c2f4"
  },
  "task_supervision_admit.js": {
    "bytes": 5874,
    "sha256": "cc31a3dda10eaf569e292bc2c9276eb047aae66024fab5893bbb76b6b2f1351f"
  },
  "original_integer_head.js": {
    "bytes": 6641,
    "sha256": "f0e04e0684056b8828758c5c61ce7caf608f9395e398d3b1fed6cd643b8931c3"
  },
  "shared_task_exact_gram96.js": {
    "bytes": 4513,
    "sha256": "fbbf78b69bf5afb156916760cccf8525d85383bf24725787352d6c66565e2d04"
  },
  "shared_task_joint96_constructor.js": {
    "bytes": 12562,
    "sha256": "ffb0bef7a3cf3c30c6a259a3bd62a6a227a0ccbd479af73524cf3b0cd49ee516"
  },
  "shared_task_joint96_scale.js": {
    "bytes": 4883,
    "sha256": "b96d49bb0fd93963a78f6cd477b76edeb2064b3cafffa65238d2216e5e0ea48d"
  },
  "PUBLIC_PACKET_RANK.json": {
    "bytes": 305799,
    "sha256": "8db1c8a45270a0a0a7ce22c142b3b7d7a3790f054a7f7e23446444b24b0db777"
  },
  "PUBLIC_TASK_SUPERVISION.json": {
    "bytes": 327976,
    "sha256": "116f0e6fa9ecd83a350143ef4dae2f4d03f5a80e888521aa0a2a733905c25105"
  }
};
  const out={schema:"hepta.fit64.joint96-single-construction-run.v1",
    complete:false,stage:"source_admission",failure:null,first_error:null,
    fixed_M:32,maximum_calls:1,actual_fit_attempts:0,actual_integer_head_attempts:0,actual_integer_head_returns:0,
    source_inputs:PINS,provenance:{parent_bundle:"3b8c1c03b6e95f40daf86f4c3f1d4298d0a899e2",
      preserved_actual_bundle:"cb9db994228dbd960ae508bfb12cd781442a6ae9",
      scope:"frozen FIT64 only; no heldout/generalization or production adoption",
      source_publication:null},
    timing:{cooperative_wall_limit_ms:120000,checks:0,last_ms:null,elapsed_ms:null,
      operating_system_CPU_RSS_limits_asserted:false},
    physical_IO:0,host_calls:0,model_calls:0,encoder_calls:0,typed_exports:0,
    new_graphs:0,flow_calls:0,risk_oracle_calls:0,actual_typed_reader_prerequisites:null};
  function need(ok,m){if(!ok)throw Error(m);}
  let started=null,last=null;
  function checkpoint(){
    const t=helpers.nowMilliseconds();
    need(Number.isSafeInteger(t)&&t>=0,"exact millisecond clock");
    if(started===null)started=t;
    need(last===null||t>=last,"nondecreasing observed wall clock");
    last=t;out.timing.checks++;out.timing.last_ms=t;out.timing.elapsed_ms=t-started;
    need(t-started<=120000,"single construction cooperative deadline");
  }
  function fn(name,expression){
    return Function(files[name]+"\nreturn "+expression+";")();
  }
  try {
    need(helpers&&typeof helpers.sha256Utf8==="function"&&
      typeof helpers.utf8Length==="function"&&typeof helpers.parseJSON==="function"&&
      typeof helpers.nowMilliseconds==="function",
      "explicit pinned pure helpers and clock");
    checkpoint();
    need(files&&typeof files==="object"&&!Array.isArray(files)&&
      JSON.stringify(Object.keys(files).sort())===JSON.stringify(Object.keys(PINS).sort()),
      "only the eight fixed sources and supervision inputs");
    for(const [name,pin] of Object.entries(PINS)){
      need(typeof files[name]==="string"&&helpers.utf8Length(files[name])===pin.bytes&&
        helpers.sha256Utf8(files[name])===pin.sha256,"full admitted input:"+name);
    }
    const rank=helpers.parseJSON(files["PUBLIC_PACKET_RANK.json"]);
    const capsule=helpers.parseJSON(files["PUBLIC_TASK_SUPERVISION.json"]);
    const sets=fn("task_packet_sets.js","deriveOriginalTaskPackets")(rank);
    const admission=fn("task_supervision_admit.js","admitSharedTaskSupervision")(
      capsule,sets.full,sets.prefix,rank.source_graph);
    out.supervision_admission={schema:admission.schema,complete:admission.complete,
      checks:admission.checks,terminal_cells:admission.terminal_cells,worlds:admission.worlds,
      recovered_error_mass:admission.recovered_error_mass,joint_information_floor_mass:admission.joint_information_floor_mass,
      full_counts:admission.full.counts,prefix_counts:admission.prefix.counts,
      full_source_row_permutation:admission.full.source_row_permutation,
      prefix_source_row_permutation:admission.prefix.source_row_permutation};
    const gram=Function("return "+files["shared_task_exact_gram96.js"]+";")();
    const head=Function("return "+files["original_integer_head.js"]+";")();
    const factory=Function(files["shared_task_joint96_constructor.js"]+"\n"+
      files["shared_task_joint96_scale.js"]+
      "\nreturn {construct:constructSharedPrefixFullTaskHead,scale:scaleSharedPrefixFullTaskHead};")();
    out.stage="one_joint96_fit";
    out.base=factory.construct(admission.full.records,admission.prefix.records,out.provenance,
      gram,head,sets.full,sets.prefix,checkpoint);
    out.actual_fit_attempts=out.base.Gram_attempts;
    out.actual_integer_head_attempts=out.base.readout?.work?.head_attempts||0;
    out.actual_integer_head_returns=out.base.readout?.work?.head_returns||0;
    if(!out.base.complete||!out.base.constructed){
      out.stage=out.base.stage;out.first_error=out.base.failure;
      out.complete=out.base.complete;
      out.status=out.base.complete?"base_rejected_no_scale":"failed_no_retry";
      return out;
    }
    const baseRaw=JSON.stringify(out.base.candidate,null,2)+"\n";
    out.base_candidate_pin={bytes:helpers.utf8Length(baseRaw),sha256:helpers.sha256Utf8(baseRaw)};
    out.stage="one_geometry_successor";out.scaled={};
    factory.scale(out.base,head,checkpoint,out.scaled);
    out.actual_integer_head_attempts+=out.scaled.readout?.work?.head_attempts||0;
    out.actual_integer_head_returns+=out.scaled.readout?.work?.head_returns||0;
    if(!out.scaled.complete){
      out.first_error=out.scaled.failure;out.stage=out.scaled.stage;out.status="failed_no_retry";
      return out;
    }
    out.scaled.candidate.base_candidate_pin=out.base_candidate_pin;
    const selectedRaw=JSON.stringify(out.scaled.candidate,null,2)+"\n";
    out.selected_candidate_pin={bytes:helpers.utf8Length(selectedRaw),sha256:helpers.sha256Utf8(selectedRaw)};
    need(out.actual_fit_attempts===1&&out.actual_integer_head_attempts===192&&out.actual_integer_head_returns===192,"one fit and two fixed96 readouts");
    need(out.scaled.tested_geometry_count===22,"registered complete geometry list only");
    checkpoint();
    out.complete=true;out.stage="completed";out.status="constructed_not_exported_or_adopted";
  }catch(error){
    out.failure={stage:out.stage,type:String(error.name),message:String(error.message).slice(0,2000)};
    out.first_error=out.first_error||out.failure;out.status="failed_no_retry";
  }finally{
    // Exact feature/count inputs are already frozen once. Do not duplicate them in each output.
    if(out.base&&out.base.records)delete out.base.records;
    if(out.base)out.actual_fit_attempts=out.base.Gram_attempts;
    out.actual_integer_head_attempts=(out.base?.readout?.work?.head_attempts||0)+
      (out.scaled?.readout?.work?.head_attempts||0);
    out.actual_integer_head_returns=(out.base?.readout?.work?.head_returns||0)+
      (out.scaled?.readout?.work?.head_returns||0);
  }
  return out;
}
