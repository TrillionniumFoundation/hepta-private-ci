"use strict";
function auditFiniteLawInputJoins(H,joint,baseline,decoded,flowSource) {
  let checks=0;
  function need(v,s){checks++;if(!v)throw Error("input join: "+s);}
  const same=(a,b,s)=>need(JSON.stringify(a)===JSON.stringify(b),s);
  for(const name of ["archive_helper","frame_decoder","actual_driver","actual_request"]){
    const row=joint[name],raw=H.utf8(row.content);
    need(raw.length===row.pin.bytes&&H.sha256(raw)===row.pin.sha256,name+" original pin");
  }
  need(decoded.members===25&&decoded.total===19373985,"full decoded member inventory");
  const originals=new Map(joint.logical_inventory.rows.map(x=>[x.name,x]));
  for(const row of decoded.rows){
    const old=originals.get(row.name);
    need(old&&row.bytes===old.bytes&&row.sha256===old.sha256&&row.zbytes===old.zbytes&&row.zsha256===old.zsha256,"all 25 frame pins");
  }
  const observed={};
  for(const file of baseline.files){
    const raw=H.utf8(file.content);
    need(raw.length===file.bytes&&H.sha256(raw)===file.sha256,"baseline actual member "+file.name);
    observed[file.name]={bytes:file.bytes,sha256:file.sha256};
  }
  need(Object.keys(observed).length===8,"eight actual members");
  const manifest=H.losslessJSON(baseline.files.find(x=>x.name==="OUTPUT_MANIFEST.json").content);
  need(manifest.manifest_excludes_itself&&manifest.complete_before_final_H,"baseline manifest semantics");
  need(Object.keys(manifest.members).length===7,"manifest exact seven others");
  for(const [name,pin] of Object.entries(manifest.members))same(pin,observed[name],"baseline member manifest "+name);
  const sources=H.losslessJSON(baseline.files.find(x=>x.name==="SOURCE_OBSERVATIONS.json").content);
  const flowPin={bytes:H.utf8(flowSource).length,sha256:H.sha256(H.utf8(flowSource))};
  same(sources["common_clock_reference.py"].pin,flowPin,"same actual reference flow source");
  const status=H.unwrap(joint.verifier_input.H_originals.status),logs=H.unwrap(joint.verifier_input.H_originals.read);
  need(status.job_id===joint.authority.job_id&&logs.job_id===joint.authority.job_id,"joint original H identity");
  need(status.exit_code===0&&status.state==="succeeded"&&status.output_complete&&status.output_durable&&status.terminal_publication_confirmed,"joint original H success");
  need(logs.stdout.eof&&logs.stderr.eof&&logs.stderr.size===0,"joint original streams");
  need(status.log_bytes.stdout.stored===logs.stdout.size&&status.log_bytes.stderr.stored===0,"joint complete stored logs");
  const inputs=H.losslessJSON(baseline.files.find(x=>x.name==="INPUT_OBSERVATIONS.json").content);
  same(inputs["physical/science.frames"].pin,decoded.physical_pin,"actual owner consumed the exact joint law");
  return {schema:"hepta.FIT64.finite-law-input-joins.v1",complete:true,checks,
    decoded_members:25,decoded_bytes:19373985,actual_members:observed,
    original_joint_H:{job_id:status.job_id,request_digest:joint.authority.request_digest,
      exit_code:0,output_complete:true,output_durable:true},
    original_reference_flow:flowPin,
    actor_input_pins:Object.fromEntries(Object.entries(inputs).filter(([k])=>k.startsWith("actor/")).map(([k,v])=>[k,v.pin])),
    parameter_or_Reader_execution:0,scientific_reexecution:0};
}
return {auditFiniteLawInputJoins};
