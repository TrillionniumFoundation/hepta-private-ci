"use strict";
function reviewCloud(h,bundle){
 const R={schema:"hepta.root.current-cloud-readiness-review.v1",complete:false,checks:0,first_error:null,providers:{},new_H:0,new_model:0,new_cloud_allocations:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 try{
  const m={};for(const f of bundle.files){const bytes=h.utf8(f.content);ck(bytes.length===f.bytes&&h.sha256(bytes)===f.sha256,"whole member "+f.name);ck(!Object.hasOwn(m,f.name),"unique member");m[f.name]=f.content;}
  ck(Object.keys(m).length===35&&bundle.normal_provider_evaluate_calls===2&&bundle.scientific_executions===0,"two official observations only");
  const js=n=>h.losslessJSON(m[n]),unwrap=n=>h.unwrap(js(n));
  const expected={colab:{job:"1a2ba2d7beb-49c7-2301",digest:"710b8de03126bd5d0d8a36c31a9634e298dba9ced73f7bd5bb63829207b38fa3",accounts:["qiqian"],blocker:"AUTH_KEYRING_LOCKED"},kaggle:{job:"1a2ba2dc3ea-49c7-2315",digest:"7ff40e5b03ad0df0dcc2bab45d857951f160b758f1f8be41ea245785e532ff7f",accounts:["qiqian","sunfo","tomas"],blocker:"HTTP_ERROR"}};
  for(const provider of ["colab","kaggle"]){
   const e=expected[provider],q=js(provider+"/REQUEST.json"),start=unwrap(provider+"/H_START.original.json"),sr=js(provider+"/H_STATUS_READ.original.json");
   ck(sr.length===2&&sr.every(x=>x.status==="fulfilled"),"original status/read fulfilled");const st=h.unwrap(sr[0].value),page=h.unwrap(sr[1].value);
   const argv=["evaluate","--provider",provider,...(provider==="colab"?["--account","qiqian"]:[]),"--accelerator","cpu","--timeout","120","--json"];
   ck(q.host==="rog"&&q.executable==="/home/qian-qi/.local/bin/hepta-compute"&&same(q.args,argv)&&same(q.env,{})&&q.stdin===undefined,"official readonly evaluate invocation");
   ck(q.timeout_seconds===210&&q.memory_max_bytes===536870912&&q.cpu_quota_percent===100&&q.nice===15,"original bounded readiness request");
   ck(js(provider+"/DISPATCH.json").dispatch_count===1&&start.reused===false&&start.audit_recorded&&start.launch.ok,"single original launch");
   ck(start.job.id===e.job&&start.job.request_digest===e.digest&&start.job.launch_state==="launched"&&start.job.launch_error===null,"exact H identity");
   for(const key of ["host","executable","cwd","idempotency_key"])ck(start.job[key]===q[key],"H request "+key);ck(same(start.job.args,q.args),"H argv");
   ck(st.job_id===e.job&&page.job_id===e.job&&st.exit_code===0&&st.output_complete&&st.output_durable&&st.terminal_publication_confirmed&&!st.timed_out&&!st.cancelled&&!st.automatic_retry,"observer H0 durable complete");
   for(const stream of ["stdout","stderr"]){const p=page[stream],bytes=h.unhex(p.bytes_hex),text=h.unutf8(bytes),name=provider+"/"+stream+(stream==="stdout"?".json":".txt");
    ck(p.offset===0&&p.eof&&p.next_offset===bytes.length&&p.size===bytes.length&&text===m[name],"full original byte stream");
    ck(st.log_synced[stream]&&!st.log_truncated[stream]&&st.log_errors[stream]===null&&st.log_bytes[stream].seen===bytes.length&&st.log_bytes[stream].stored===bytes.length,"full persisted log extent");
   }
   ck(m[provider+"/stderr.txt"]==="","empty actual stderr");
   const data=js(provider+"/stdout.json");ck(data.ok&&data.result.schema==="hepta-compute-evaluation-v1"&&data.result.automatic_account_rotation===false&&data.result.quota_is_allocation_guarantee===false,"normal projected readiness schema");
   ck(same(data.result.candidates.map(c=>c.account),e.accounts),"exact configured accounts");
   for(const c of data.result.candidates){ck(c.provider===provider&&c.resource.accelerator==="cpu"&&c.ready===false&&c.authenticated===false&&same(c.blockers,[e.blocker]),"actual non-ready observation");
    ck(c.failure_diagnostic===undefined&&c.resource.eligible===undefined&&c.active_runtime_count===undefined,"no invented detailed cause or quota/assignment");
   }
   R.providers[provider]={job_id:e.job,request_digest:e.digest,fingerprint_decimal:String(start.job.request_fingerprint),exit_code:0,stdout_bytes:h.utf8(m[provider+"/stdout.json"]).length,stdout_sha256:h.sha256(m[provider+"/stdout.json"]),accounts:e.accounts,ready:false,blocker:e.blocker};
  }
  for(const name of ["launcher","frontend","bootstrap"])ck(same(unwrap("installed/"+name+"/BEFORE.original.json"),unwrap("installed/"+name+"/AFTER.original.json")),"installed source first/last identity "+name);
  for(const name of ["launcher","bootstrap","manifest"]){
   const p=unwrap("installed/"+name+"/READ.original.json"),after=unwrap("installed/"+name+"/AFTER.original.json"),body=m["installed/"+name+"/SOURCE.txt"],bytes=h.unb64(p.data_base64);
   ck(h.unutf8(bytes)===body&&p.offset===0&&p.eof&&p.next_offset===bytes.length&&p.size===bytes.length&&p.chunk_sha256===h.sha256(bytes),"full installed source read "+name);
   ck(after.path===p.path&&after.version===p.version&&after.size===bytes.length&&after.sha256===h.sha256(bytes),"installed exact version pin "+name);
  }
  const manifest=js("installed/manifest/SOURCE.txt");
  ck(manifest.schema==="hepta-kaggle-adoption-runtime-files-v1","installed manifest schema");
  for(const name of ["hepta_compute_base.py","hepta_compute_adoption.py"])ck(manifest.files[name]===h.sha256(m["provider_source/"+name]),"full recovered source pin "+name);
  ck(unwrap("installed/frontend/BEFORE.original.json").sha256===manifest.files["hepta_compute_adoption.py"],"direct frontend source pin");
  const failure=js("installed/base/FILE_INFO_FAILURE.original.json");ck(failure.isError&&failure.structuredContent.error_code==="INVALID_ARGUMENT","direct base read limitation retained");
  R.installed_base_direct_read_succeeded=false;R.cloud_ready=false;R.claim_scope="Two new normal evaluate observations; no task allocated/submitted, no unlock, no HTTP cause inferred. Base source tied through manifest/bootstrap; direct file_info was unavailable.";
  R.complete=true;
 }catch(e){R.first_error=String(e.message);}
 return R;
}
return {reviewCloud};