"use strict";
// Source-only reconstruction interface. The recorded audit used the already
// decoded, hash-verified cache objects; this adapter is not a second execution.
function assembleFiniteLawAuditInputs(envelopeText,baselineText,H,frameAPI) {
  function need(v,s){if(!v)throw Error("input reconstruction: "+s);}
  const envelope=H.losslessJSON(envelopeText),originalText=envelope.original_utf8;
  need(typeof originalText==="string","joint original UTF8");
  const originalBytes=H.utf8(originalText);
  need(originalBytes.length===4795858&&H.sha256(originalBytes)==="a97cce7f51fc7b4e306f5e5bf6fcaba307d79c02231749a7d0ba39d366e0d82a","joint original pin");
  const rawBaseline=H.utf8(baselineText);
  need(rawBaseline.length===1506244&&H.sha256(rawBaseline)==="14389ec6575117a63bd0f0b9ecd853743f335764e2e73ddb39a12519c4370f95","actual baseline pin");
  const joint=H.losslessJSON(originalText),baseline=H.losslessJSON(baselineText);
  const file=joint.verifier_input.physical_files["science.frames"],raw=H.unb64(file.content);
  need(raw.length===file.pin.bytes&&H.sha256(raw)===file.pin.sha256,"science frame pin");
  const expected=Object.fromEntries(joint.logical_inventory.rows.map(x=>[x.name,{bytes:x.bytes,sha256:x.sha256}]));
  const decoded=frameAPI.decodeFrames(raw,expected,16777216,67108864,H);
  need(decoded.rows.length===25&&decoded.total===19373985,"whole logical inventory");
  const get=name=>H.losslessJSON(H.unutf8(decoded.decoded[name]));
  const actual={};
  for(const f of baseline.files){
    const bytes=H.utf8(f.content);
    need(bytes.length===f.bytes&&H.sha256(bytes)===f.sha256,"actual member "+f.name);
    actual[f.name]=H.losslessJSON(f.content);
  }
  return {
    input:{
      graph:get("COMMON_CLOCK_GRAPH.json"),teacher:get("COMMON_CLOCK_TEACHER.json"),
      policy:get("SHARED_PUBLIC_POLICY.json"),selected:get("COMMON_CLOCK_SELECTED_POLICY.json"),
      zero:get("ZERO_RISK_CONTINUATIONS.json"),lifecycle:actual["LIFECYCLE.json"],
      ndu:actual["NDU_EVALUATION.json"],actualResult:actual["RESULT.json"],
      provenance:{logical_inventory:joint.logical_inventory,frame_pin:file.pin,
        baseline_input_observations:actual["INPUT_OBSERVATIONS.json"],baseline_H:baseline.science}
    },
    retained_transport_inventory:{physical_pin:file.pin,rows:decoded.rows,total:decoded.total,members:decoded.rows.length},
    original_bundle:joint,baseline_bundle:baseline
  };
}
return {assembleFiniteLawAuditInputs};
