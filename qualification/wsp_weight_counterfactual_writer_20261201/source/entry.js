"use strict";
// Trusted orchestration supplies already Git-authenticated frozen source strings.
// This is reproducibility checking, not a security sandbox.
function wf_verify_text_pin(text,pin) {
  wf_assert(pin && typeof text==="string", "text/pin required");
  const bytes=wf_utf8(text);
  wf_assert(bytes.length===pin.bytes && wf_sha256_bytes(bytes)===pin.sha256, "whole text pin");
}
function wf_entry_once(expectedProtocolSha,expectedWriterSealSha,bundle) {
  wf_assert(typeof expectedProtocolSha==="string" && /^[0-9a-f]{64}$/.test(expectedProtocolSha), "frozen protocol pin");
  wf_assert(wf_sha256_bytes(wf_utf8(bundle.protocol_json))===expectedProtocolSha, "protocol whole SHA");
  const protocol=wf_unique_json(bundle.protocol_json);
  wf_assert(protocol.status==="FROZEN_FOR_FOUR_WRITERS_AND_ONE_CHECK", "DRAFT before any labels or forwards");
  wf_assert(wf_same(Object.keys(bundle.source_contents).sort(),Object.keys(protocol.operational_sources).sort()),"complete source names");
  for(const name of Object.keys(protocol.operational_sources)) wf_verify_text_pin(bundle.source_contents[name],protocol.operational_sources[name]);
  wf_verify_text_pin(bundle.tasks_json,protocol.inputs["TASKS.json"]);
  wf_verify_text_pin(bundle.manifest_json,protocol.inputs["REVIEWER_MANIFEST.json"]);
  wf_verify_text_pin(bundle.word_pins_json,protocol.inputs["PROTECTED_WORD_PINS.json"]);
  wf_assert(typeof expectedWriterSealSha==="string" && /^[0-9a-f]{64}$/.test(expectedWriterSealSha),"pre-evaluation writer seal");
  wf_assert(wf_sha256_bytes(wf_utf8(bundle.writer_seal_json))===expectedWriterSealSha,"writer seal whole SHA");
  const seal=wf_unique_json(bundle.writer_seal_json);
  wf_assert(seal.status==="FOUR_FINAL_RESPONSES_SEALED_BEFORE_EVALUATION" &&
    seal.protocol_sha256===expectedProtocolSha && seal.records.length===4,"writer seal identity");
  const tasks=wf_unique_json(bundle.tasks_json), manifest=wf_unique_json(bundle.manifest_json);
  const wordPins=wf_unique_json(bundle.word_pins_json);
  wf_assert(wordPins.tasks.length===4,"four parameter-word inventories");
  const checkWords=(words,pin)=>{
    const bytes=wf_word_bytes(words);
    wf_assert(words.length===pin.words && bytes.length===pin.bytes &&
      wf_sha256_bytes(bytes)===pin.sha256,"complete parameter-word identity");
  };
  for(let i=0;i<4;i++){
    wf_validate_task(tasks[i]);
    const p=wordPins.tasks[i], nonhead=wf_nonhead_words(tasks[i]),head=wf_head_words(tasks[i].head_q256);
    wf_assert(p.instance_id===tasks[i].instance_id,"word inventory task");
    checkWords(nonhead.slice(0,12),p.first_layer);
    checkWords(nonhead.slice(12),p.middle_layer);
    checkWords(head,p.old_readout); checkWords(nonhead,p.protected_nonhead);
    checkWords([...nonhead,...head],p.whole_parent);
    wf_assert(wf_sha256_bytes(wf_word_bytes([...nonhead,...head].sort((a,b)=>a-b)))===
      p.parameter_word_multiset_sha256,"parameter multiset");
  }
  wf_assert(bundle.responses.length===4,"four original responses");
  const agentIds=new Set();
  for(let i=0;i<4;i++){
    const r=seal.records[i];
    wf_assert(r.ordinal===i+1 && r.instance_id===tasks[i].instance_id &&
      r.fork_turns==="none" && r.requested_tools==="none" && r.final_submission_count===1,
      "declared writer route");
    wf_assert(typeof r.agent_id==="string" && !agentIds.has(r.agent_id),"distinct fresh agent IDs");
    agentIds.add(r.agent_id);
    wf_verify_text_pin(bundle.responses[i],r.response);
    wf_assert(r.prompt_sha256===protocol.writer_prompts[tasks[i].instance_id].sha256,"frozen writer prompt");
  }
  const result=wf_score_once(protocol,tasks,manifest,bundle.responses);
  result.protocol_sha256=expectedProtocolSha;
  result.writer_seal_sha256=expectedWriterSealSha;
  result.writer_route_evidence="trusted controller records; fresh-conversation instructions, not a security attestation";
  result.writer_invocations_recorded=4;
  result.new_trials_after_response_or_score=0;
  return result;
}
