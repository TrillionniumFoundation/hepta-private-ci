"use strict";
function reviewNativeOwner(h,input){
 const R={schema:"hepta.root.hia-owner-review.v2",complete:false,first_error:null,checks:0,common_fields:0,actual_native_calls:0,query_site_joins:0,choice_site_joins:0,new_target_calls:0,new_reader_calls:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const raw=m=>m.encoding==="base64"?h.unb64(m.content):h.utf8(m.content);
 const pin=(b,p,n)=>{ck(b.length===p.bytes,n+" length");ck(h.sha256(b)===p.sha256,n+" digest");};
 const get=(bundle)=>{const m={};for(const x of bundle.members){pin(raw(x),x,x.name);ck(!m[x.name],"unique member");m[x.name]=x;}return m;};
 const text=(m,n)=>m[n].content,js=(m,n)=>JSON.parse(text(m,n));
 const old=get(input.source1),S=get(input.source2),F=get(input.failure),A=get(input.actual);
 const parent={};for(const f of input.parent.files){pin(h.utf8(f.content),f,f.name);parent[f.name]=f.content;}
 function H(m,phase,jobid,digest,exit){
  const request=js(m,phase+"/REQUEST.json"),start=h.unwrap(js(m,phase+"/H_START.original.json")),sr=js(m,phase+"/H_STATUS_READ.original.json");
  ck(sr.every(x=>x.status==="fulfilled"),"H status/read fulfilled");const terminal=h.unwrap(sr[0].value),pages=[h.unwrap(sr[1].value)];
  for(let i=1;m[phase+"/H_READ_PAGE_"+i+".original.json"];i++){const x=js(m,phase+"/H_READ_PAGE_"+i+".original.json");ck(x.status==="fulfilled","page fulfilled");pages.push(h.unwrap(x.value));}
  ck(start.audit_recorded&&start.job.id===jobid&&start.job.request_digest===digest,"start identity");
  for(const k of ["host","executable","cwd","idempotency_key"])ck(start.job[k]===request[k],"original request "+k);
  ck(same(start.job.args,request.args)&&start.job.launch_state==="launched","original launched argv");
  ck(request.timeout_seconds===(phase==="owner"?180:60)&&request.memory_max_bytes===(phase==="owner"?1073741824:536870912)&&request.cpu_quota_percent===100&&request.nice===15,"original caps");
  ck(terminal.job_id===jobid&&terminal.exit_code===exit&&terminal.output_complete&&terminal.output_durable&&terminal.terminal_publication_confirmed&&!terminal.timed_out&&!terminal.cancelled,"complete H terminal");
  const bytes={stdout:[],stderr:[]},off={stdout:0,stderr:0},eof={stdout:false,stderr:false};
  for(const p of pages){ck(p.job_id===jobid,"page job");for(const k of ["stdout","stderr"]){const v=p[k],b=h.unhex(v.bytes_hex);ck(v.offset===off[k]&&v.next_offset===off[k]+b.length,"contiguous bytes");bytes[k].push(...b);off[k]=v.next_offset;eof[k]=v.eof;}}
  for(const k of ["stdout","stderr"])ck(eof[k]&&terminal.log_synced[k]&&!terminal.log_truncated[k]&&terminal.log_errors[k]===null&&terminal.log_bytes[k].seen===off[k]&&terminal.log_bytes[k].stored===off[k],"dual durable eof");
  ck(off.stderr===0&&h.unutf8(new Uint8Array(bytes.stdout))===text(m,phase+"/STDOUT.json"),"full raw stdout");
  return {job_id:jobid,request_digest:digest,fingerprint_decimal:String(start.job.request_fingerprint),exit_code:exit,stdout_bytes:off.stdout};
 }
 try{
  const root1="/home/qian-qi/.cache/ndu-hia-guarded-owner-fit64-282018-v1",root2=root1.replace(/v1$/,"v2");
  const swap=t=>t.replaceAll(root1,root2);
  const line1='            io.need((key in node) == (key in old) and node.get(key) == old.get(key),';
  const line2='            io.need((key in node) == (key in old) and\n                    io.raw_json(node.get(key)) == io.raw_json(old.get(key)),';
  ck(swap(text(old,"source_v1/lifecycle_entry.py")).replace(line1,line2)===text(S,"source_v1/lifecycle_entry.py"),"sole comparison correction plus fresh root");
  ck(swap(text(old,"source_v1/lifecycle_io.py"))===text(S,"source_v1/lifecycle_io.py"),"io namespace only");
  ck(swap(text(old,"materialize_owner.py")).replace('len(originals) == 33 and len({x["path"] for x in originals}) == 33','len(originals) == 62 and len({x["path"] for x in originals}) == 62')===text(S,"materialize_owner.py"),"materializer only protects extra originals");
  for(const [n,x] of Object.entries(S))if(n.startsWith("source_v1/")&&!["lifecycle_entry.py","lifecycle_io.py","HIA_BINDING.json","SOURCE_FREEZE.json"].some(v=>n.endsWith("/"+v)))ck(h.sha256(raw(x))===h.sha256(raw(old[n])),"unchanged algorithm "+n);
  const freeze=js(S,"source_v1/SOURCE_FREEZE.json"),binding=js(S,"source_v1/HIA_BINDING.json"),cfg=js(S,"MATERIALIZE_STDIN.json");
  for(const [n,p] of Object.entries(freeze.files))pin(raw(S["source_v1/"+n]),p,"frozen "+n);
  ck(Object.keys(freeze.files).length===15&&freeze.root===root2,"exact freeze");
  ck(js(A,"owner/REQUEST.json").args.at(-1)===h.sha256(raw(S["source_v1/SOURCE_FREEZE.json"])),"actual freeze argv");
  const b1=js(old,"source_v1/HIA_BINDING.json"),b2={...binding};delete b2.failed_predecessor;b2.root=root1;ck(same(b1,b2),"unchanged operational binding");
  R.failed_H=H(F,"owner","1a2b9f90d32-49c7-1c5e","a60f67a6a2c83761265fa4538a666546819b19031807b8bd84e53562d838ee78",1);
  R.materialize_H=H(A,"materialize","1a2b9ff2c75-49c7-1ce1","d6770e7a896324a3d9f4cbe24eb327db3e916b90a5159926e944bedaa76425e3",0);
  R.owner_H=H(A,"owner","1a2ba019e63-49c7-1d4e","73beb701da2a06d2645948ab35416aa8253b7bb694cfc9301c668cda95304687",0);
  const mat=js(A,"materialize/STDOUT.json");ck(mat.complete&&mat.first_error===null&&mat.root===root2&&mat.source_count===16&&mat.python_sources===12,"materialization complete");
  ck(same(mat.old_before,mat.old_after)&&same(mat.new_first,mat.new_second)&&Object.keys(mat.old_before).length===62,"all original identities retained");
  for(const x of cfg.originals)ck(same(mat.old_before[x.name].pin,x.pin),"original materialization pin");
  for(const x of cfg.files){pin(raw(x),x,x.name);ck(same(mat.new_first[x.name].pin,{bytes:x.bytes,sha256:x.sha256})&&h.sha256(raw(x))===h.sha256(raw(S["source_v1/"+x.name])),"actual source copy");}
  ck(mat.encoder_calls===0&&mat.fit_calls===0&&mat.model_calls===0&&mat.native_calls===0,"zero materialization science");
  const files=Object.keys(A).filter(x=>x.startsWith("owner/run_v1/"));ck(files.length===13,"thirteen original outputs");R.output_bytes=files.reduce((n,k)=>n+A[k].bytes,0);ck(R.output_bytes===848552,"whole output bytes");
  for(const [n,p] of Object.entries(js(A,"owner/run_v1/OUTPUT_MANIFEST.json").members))pin(raw(A["owner/run_v1/"+n]),p,"output manifest "+n);
  const result=js(A,"owner/run_v1/RESULT.json"),life=js(A,"owner/run_v1/LIFECYCLE.json"),native=js(A,"owner/run_v1/NATIVE_RESULT.json");
  ck(result.complete&&result.first_error===null&&result.late_errors.length===0&&Object.values(result.phases).every(x=>x==="complete"),"complete owner phases");
  ck(result.actual_native_calls===112&&result.actual_task_head_calls===128&&result.actual_critic_HEAD_calls===0&&result.new_encoder_forwards===0&&result.new_parameter_updates===0&&result.re_emissions===0,"physical work counts");
  const failed=js(F,"owner/run_v1/RESULT.json");ck(!failed.complete&&failed.first_error.message==="same operational node field 0/state"&&text(F,"owner/run_v1/NDU_EVALUATION.json")==="{}","original failure before NDU");
  ck(text(F,"owner/run_v1/LIFECYCLE.json")===text(A,"owner/run_v1/LIFECYCLE.json")&&text(F,"owner/run_v1/NATIVE_RESULT.json")===text(A,"owner/run_v1/NATIVE_RESULT.json"),"same returned prefix after observation repair");
  for(const type of ["SOURCE","INPUT"])ck(text(A,"owner/run_v1/"+type+"_BEFORE.json")===text(A,"owner/run_v1/"+type+"_AFTER.json"),"identity before after "+type);
  const sb=js(A,"owner/run_v1/SOURCE_BEFORE.json");for(const [n,p] of Object.entries(freeze.files))ck(same(sb[n].pin,p),"source observed pin "+n);
  ck(Object.keys(sb).length===15&&Object.keys(js(A,"owner/run_v1/INPUT_BEFORE.json")).length===21,"observed closure");
  const rb=js(A,"owner/run_v1/RUNTIME_BEFORE.json"),ra=js(A,"owner/run_v1/RUNTIME_AFTER.json");
  ck(Object.keys(rb.files).length===77&&Object.keys(rb.modules).length===99,"runtime closure");for(const k of Object.keys(rb))if(k!=="maps_raw_pin")ck(same(rb[k],ra[k]),"runtime same "+k);
  ck(same(result.selectors_before,binding.selectors)&&same(result.selectors_after,binding.selectors)&&Object.keys(binding.selectors).length===43&&Object.values(binding.selectors).every(x=>x===null),"actual selectors unchanged");
  const parentLife=JSON.parse(parent["LIFECYCLE.json"]),fields=["id","kind","state","events","support","transitions","terminal_assessments","service","side","duration","held_p","started_state","query_public_key_sha256","scores_q32","selected","reference_target","matches_reference_target"];
  ck(life.complete&&parentLife.complete&&same(Object.keys(life.nodes),Object.keys(parentLife.nodes))&&Object.keys(life.nodes).length===400,"exact reached nodes");
  for(const k of ["worlds","roots","primitive_work","actor_queries","actual_task_head_calls","actual_paid_P_returns","saved_encoder_returns","changed_selection_nodes","changed_selection_world_visits"])ck(same(life[k],parentLife[k]),"operational original "+k);
  for(const [gid,node] of Object.entries(life.nodes))for(const k of fields){const oldNode=parentLife.nodes[gid];ck((k in node)===(k in oldNode)&&same(node[k],oldNode[k]),"whole operational field "+gid+"/"+k);R.common_fields++;}
  ck(life.primitive_work.transitions===848&&life.primitive_work.selectors===224,"owner work counts");
  ck(native.complete&&native.target_load_attempts===1&&native.target_load_returns===1&&native.native_attempts===112&&native.native_returns===112&&native.calls.length===112&&native.reference_actor_calls===0&&native.held_ELF_rechecked,"native one-load path");
  const rowBytes=h.unb64(input.inputRows.content),lookup=new Map(input.readout.rows.map(x=>[x.public_key_sha256,x]));
  ck(rowBytes.length===240*6432&&lookup.size===240,"accepted input corpus");const journal=text(A,"owner/run_v1/NATIVE_JOURNAL.jsonl").trimEnd().split("\n").map(JSON.parse);
  ck(journal.length===227&&journal[0].kind==="load_attempt"&&journal[1].kind==="loaded"&&journal.at(-1).kind==="complete","durable journal sequence");
  let margin=null;const ids=new Set();const i64=b=>{let v=0n;for(let j=7;j>=0;j--)v=(v<<8n)|BigInt(b[j]);return v>=1n<<63n?v-(1n<<64n):v;};
  for(const [i,c] of native.calls.entries()){
   const ref=lookup.get(c.public_key_sha256);ck(!!ref&&c.index===i&&c.returned&&c.status_word==="0"&&c.parameters_unchanged&&c.input_unchanged&&c.output_guards_unchanged,"actual returned query");
   pin(rowBytes.slice(ref.index*6432,(ref.index+1)*6432),c.row,"same actual public input row");ck(same(c.parameters,binding.parameters)&&same(c.scores_q32,ref.scores_q32)&&c.selected===ref.selected,"original Reader result");
   const bytes=h.unhex(c.output_hex);ck(bytes.length===40,"native output width");for(let k=0;k<4;k++)ck(i64(bytes.slice(k*8,k*8+8))===BigInt(c.scores_q32[k]),"native signed score bytes");ck(i64(bytes.slice(32))===BigInt(c.selected),"native selector bytes");
   const attempt=journal[2+2*i],returned=journal[3+2*i];ck(attempt.kind==="attempt"&&attempt.index===i&&!attempt.returned&&same(attempt.row,c.row)&&attempt.public_key_sha256===c.public_key_sha256,"journal intent");const rr={...returned};delete rr.kind;const cc={...c};delete cc.scores_q32;delete cc.selected;ck(returned.kind==="return"&&same(rr,cc),"whole durable native return");
   const legal=ref.legal.map((yes,k)=>yes?k:null).filter(x=>x!==null);const gap=Math.min(...legal.filter(k=>k!==c.selected).map(k=>(c.scores_q32[c.selected]-c.scores_q32[k])/16384));ck(gap>0,"unique legal maximum");margin=margin===null?gap:Math.min(margin,gap);ids.add(c.public_key_sha256);R.actual_native_calls++;
  }
  const siteUses=[];for(const n of Object.values(life.nodes))if(n.native_query_calls)for(const i of n.native_query_calls){const c=native.calls[i];ck(!!c&&c.public_key_sha256===n.query_public_key_sha256&&same(c.scores_q32,n.scores_q32),"actual query owner site");siteUses.push(i);R.query_site_joins++;}
  ck(siteUses.length===112&&new Set(siteUses).size===112&&ids.size===72&&margin===3037,"all actual calls consumed");
  const consumed=[];for(const n of Object.values(life.nodes))if(n.native_selection_calls)for(const i of n.native_selection_calls){const c=native.calls[i];ck(!!c&&n.selected===c.selected&&same(n.scores_q32,c.scores_q32),"native return actually consumed by choice");consumed.push(i);R.choice_site_joins++;}
  ck(consumed.length===112&&new Set(consumed).size===112&&consumed.every(i=>siteUses.includes(i))&&life.oracle_selection_calls===0&&life.restored_operational_states===0,"all returned choices consumed exactly once without oracle restore");
  const ndu=text(A,"owner/run_v1/NDU_EVALUATION.json");ck(ndu===parent["NDU_EVALUATION.json"],"complete original NDU byte identical");const v=JSON.parse(ndu);ck(v.complete&&v.work.flow_calls===336&&v.work.exp_terms===16128&&same(v.episode,result.episode),"actual original NDU counters and root");
  ck(same(v.episode.risk,[["0","1"],["0","1"]])&&same(v.episode.mean_terminal_utility,["-853","8192"]),"original costs and risk");
  R.native_reached_margin_q24=margin;R.true_NDU_equal_by_identical_law_paths_costs=true;R.NDU_byte_identical=true;R.physical_cost_or_speed_advantage_claimed=false;R.failed_predecessor_accepted=false;R.complete=true;
 }catch(e){R.first_error=String(e?.message??e);}
 return R;
}
return {reviewNativeOwner};
