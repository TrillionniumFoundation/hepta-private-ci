"use strict";

/*
 * Explicit pure reproduction entry. Merely loading this file does not run it.
 * Caller supplies the exact manifest-verified text members of this source bundle.
 * This driver was authored after the recorded construction and was not itself executed.
 * Calling it performs one Gram solve and two64-key original integer readouts.
 */
function reproduceSharedTaskEvidence(files) {
  function need(x,m){if(!x)throw Error(m);}
  const json=name=>JSON.parse(files[name]);
  function sourceFunction(name,functionName){
    need(typeof files[name]==="string","complete admitted source:"+name);
    return eval(files[name]+"\n"+functionName+";");
  }
  const rank=json("PUBLIC_PACKET_RANK.json"),capsule=json("PUBLIC_TASK_SUPERVISION.json");
  const sets=sourceFunction("task_packet_sets.js","deriveOriginalTaskPackets")(rank);
  const admission=sourceFunction("task_supervision_admit.js","admitSharedTaskSupervision")(
    capsule,sets.full,sets.prefix,rank.source_graph);
  const gram=eval(files["shared_task_exact_gram.js"]);
  const head=eval(files["original_integer_head.js"]);
  const base=sourceFunction("shared_task_constructor.js","constructSharedFullTaskHead")(
    admission.full.records,json("CONSTRUCTION_PROVENANCE.json"),gram,head,sets.full);
  need(base.complete===true&&base.constructed===true,"one base construction succeeded");
  const scaled=sourceFunction("shared_task_scale.js","scaleSharedFullTaskHead")(
    base.candidate,admission.full.records,head,
    json("NUMERIC_ARTIFACT_PINS.json")["SHARED_TASK_HEAD_CANDIDATE.json"],
    json("SCALE_IMPLEMENTATION_PIN.json"));
  need(scaled.complete===true,"one geometry-only successor succeeded");
  return {admission,base,scaled};
}
