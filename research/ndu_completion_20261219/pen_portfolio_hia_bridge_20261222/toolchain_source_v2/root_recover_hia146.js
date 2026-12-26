async function(sequence){
 const c=eval("("+load("rootCodec85")+")")();
 function u(r){if(r.isError)throw Error(JSON.stringify(r.content));return r.structuredContent||c.parse(r.content.find(x=>x.type==="text").text);}
 function need(v,m){if(!v)throw Error(m);}
 function bytes(hex){need(/^(?:[0-9a-f]{2})*$/.test(hex),"hex");const a=new Uint8Array(hex.length/2);for(let i=0;i<a.length;i++)a[i]=parseInt(hex.slice(2*i,2*i+2),16);return a;}
 const k="hia146_mutation_"+String(sequence).padStart(2,"0"),ack=load(k+"_ack"),req=load(k+"_request");
 need(ack?.operation&&req,"original operation");
 const op=ack.operation,cached=load(k+"_status"),status=cached?.terminal_publication_confirmed?cached:u(await tools.mcp__codex_apps__h_process_status({host:op.host,job_id:op.job_id}));
 store(k+"_status",status);
 if(!status.terminal_publication_confirmed)return{sequence,state:status.state,terminal:false};
 const pages=load(k+"_read_pages")||[],cursor={stdout:0,stderr:0},parts={stdout:[],stderr:[]};
 for(const page of pages)for(const s of ["stdout","stderr"]){need(page[s].offset===cursor[s],"cached contiguous page");parts[s].push(bytes(page[s].bytes_hex));cursor[s]=page[s].next_offset;}
 let last=pages.at(-1),count=pages.length;
 while(!last||!last.stdout.eof||!last.stderr.eof){
  need(count<64&&cursor.stdout+cursor.stderr<=1048576,"bounded report read");
  const page=u(await tools.mcp__codex_apps__h_process_read({host:op.host,job_id:op.job_id,stdout_offset:cursor.stdout,stderr_offset:cursor.stderr,limit:16384}));
  need(page.job_id===op.job_id,"log job");pages.push(page);store(k+"_read_pages",pages);count++;
  for(const s of ["stdout","stderr"]){const p=page[s],a=bytes(p.bytes_hex);need(p.offset===cursor[s]&&p.next_offset===p.offset+a.length&&p.next_offset<=p.size,"exact page bytes");parts[s].push(a);cursor[s]=p.next_offset;}
  last=page;
 }
 const raw={};for(const s of ["stdout","stderr"]){raw[s]=new Uint8Array(cursor[s]);let offset=0;for(const a of parts[s]){raw[s].set(a,offset);offset+=a.length;}}
 const record={schema:"hepta.root.hia-original-operation.v1",sequence,request:req.args,operation:op,transport:{ack,status,pages},stdout_pin:{bytes:raw.stdout.length,sha256:c.sha(raw.stdout)},stderr_pin:{bytes:raw.stderr.length,sha256:c.sha(raw.stderr)},report:null,complete:false};
 store(k+"_complete",record);store(k+"_stdout",c.dec(raw.stdout));store(k+"_stderr",c.dec(raw.stderr));
 const terminal=status.job_id===op.job_id&&status.state==="succeeded"&&status.exit_code===0&&!status.cancelled&&!status.timed_out&&status.output_complete&&status.output_durable&&status.terminal_publication_confirmed;
 need(terminal,"successful complete terminal");
 for(const s of ["stdout","stderr"])need(status.log_errors[s]===null&&!status.log_truncated[s]&&status.log_synced[s]&&status.log_bytes[s].seen===cursor[s]&&status.log_bytes[s].stored===cursor[s]&&last[s].size===cursor[s]&&last[s].eof,"complete durable "+s);
 const report=c.parse(c.dec(raw.stdout));record.report=report;store(k+"_report",report);store(k+"_complete",record);
 need(report.schema==="hia-agent-worker-report-v1"&&report.complete===true&&report.request_sha256===op.request_sha256&&report.tool===req.tool.replace(/^h_/,""),"full original report binding");
 const installed=load("hia142_manifest").installation;for(const s of ["backend_sha256","catalog_sha256","worker_sha256"])need(report[s]===installed[s],"installed "+s);
 need(report.profile_sha256===load("hia146_worker_profile_observed"),"same observed worker profile");
 need(report.response.contract_version==="hepta.hia.agent-native.v1"&&report.response.status==="completed","original complete response");
 const mapping=load("root142_hia_alias_index").bindings.find(r=>r.sequence===sequence),bindingRows=[mapping,...(mapping.additional||[])],aliases=load("hia146_bindings");
 for(const row of bindingRows){let v={report};for(const field of row.path)v=v?.[field];need(v&&typeof v.id==="string"&&/^[0-9a-f]{64}$/.test(v.sha256),"complete returned reference "+row.bind_response_as);aliases[row.bind_response_as]=v;}
 record.complete=true;record.terminal={state:status.state,exit_code:status.exit_code,output_complete:true,output_durable:true,terminal_publication_confirmed:true,both_eof:true,stdout_bytes:cursor.stdout,stderr_bytes:cursor.stderr};
 store("hia146_bindings",aliases);store(k+"_complete",record);store(k+"_stdout_pin",record.stdout_pin);
 return{sequence,state:status.state,complete:true,result:report.response.result,stdout:record.stdout_pin,stderr:record.stderr_pin};
}
