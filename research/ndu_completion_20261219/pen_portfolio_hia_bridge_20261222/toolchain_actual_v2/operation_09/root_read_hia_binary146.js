async function(label,artifact){
 const c=eval("("+load("rootCodec85")+")")(),k="HIA_READ146_"+label;
 function need(v,m){if(!v)throw Error(m);}
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 function bytes(h){need(/^(?:[0-9a-f]{2})*$/.test(h),"read hex");return Uint8Array.from(h.match(/../g)||[],x=>parseInt(x,16));}
 const request={artifact,catalog_sha256:load("hia142_manifest").catalog_sha256,max_bytes:65536};
 if(load(k+"_request"))need(JSON.stringify(load(k+"_request"))===JSON.stringify(request),"same retained read request");else store(k+"_request",request);
 let ack=load(k+"_ack");
 if(!ack){need(!load(k+"_pending"),"unknown retained read");store(k+"_pending",true);const raw=await tools.mcp__codex_apps__h_hia_read(request);store(k+"_ack_raw",raw);ack=u(raw);store(k+"_ack",ack);}
 let completed=ack;
 if(ack.status==="accepted"){
  const op=ack.operation;need(op?.job_id&&op.host,"original read operation");
  const status=u(await tools.mcp__codex_apps__h_process_status({host:op.host,job_id:op.job_id}));store(k+"_status",status);
  if(!status.terminal_publication_confirmed)return{complete:false,state:status.state,operation:op};
  const pages=load(k+"_pages")||[],parts={stdout:[],stderr:[]},offsets={stdout:0,stderr:0};
  for(const p of pages)for(const s of ["stdout","stderr"]){need(p[s].offset===offsets[s],"cached read offsets");parts[s].push(bytes(p[s].bytes_hex));offsets[s]=p[s].next_offset;}
  let last=pages.at(-1);
  while(!last||!last.stdout.eof||!last.stderr.eof){need(pages.length<64&&offsets.stdout+offsets.stderr<=1048576,"bounded original read report");const p=u(await tools.mcp__codex_apps__h_process_read({host:op.host,job_id:op.job_id,stdout_offset:offsets.stdout,stderr_offset:offsets.stderr,limit:16384}));pages.push(p);store(k+"_pages",pages);need(p.job_id===op.job_id,"read job");for(const s of ["stdout","stderr"]){const b=bytes(p[s].bytes_hex);need(p[s].offset===offsets[s]&&p[s].next_offset===offsets[s]+b.length,"original read range");parts[s].push(b);offsets[s]=p[s].next_offset;}last=p;}
  need(status.state==="succeeded"&&status.exit_code===0&&!status.cancelled&&!status.timed_out&&status.output_complete&&status.output_durable,"read worker terminal");
  const raw={};for(const s of ["stdout","stderr"]){need(status.log_errors[s]===null&&!status.log_truncated[s]&&status.log_synced[s]&&status.log_bytes[s].seen===offsets[s]&&status.log_bytes[s].stored===offsets[s]&&last[s].size===offsets[s]&&last[s].eof,"read complete "+s);raw[s]=new Uint8Array(offsets[s]);let at=0;for(const b of parts[s]){raw[s].set(b,at);at+=b.length;}}
  const report=c.parse(c.dec(raw.stdout));store(k+"_worker_report",report);store(k+"_stdout",c.dec(raw.stdout));store(k+"_stdout_pin",{bytes:raw.stdout.length,sha256:c.sha(raw.stdout)});
  need(report.schema==="hia-agent-worker-report-v1"&&report.complete===true&&report.tool==="hia_read"&&report.request_sha256===op.request_sha256,"original read report");
  for(const f of ["backend_sha256","catalog_sha256","worker_sha256"])need(report[f]===load("hia142_manifest").installation[f],"read installed "+f);
  need(report.profile_sha256===load("hia146_worker_profile_observed"),"read worker profile");
  completed=report.response;
 }
 need(completed.status==="completed"&&completed.contract_version==="hepta.hia.agent-native.v1","completed artifact read");
 store(k+"_completed",completed);
 need(JSON.stringify(completed.result.artifact)===JSON.stringify(artifact)&&completed.result.next_cursor===null,"complete same artifact page");
 const encoded=completed.result.content;need(completed.result.encoding==="base64"&&typeof encoded==="string","binary artifact encoding");const raw=c.unb64(encoded);need(c.sha(raw)===artifact.sha256,"complete binary artifact SHA");
 store(k+"_base64",encoded);store(k+"_bytes",raw.length);store(k+"_verified",true);
 return{complete:true,bytes:raw.length,sha256:artifact.sha256,worker_operation:ack.operation||null};
}
