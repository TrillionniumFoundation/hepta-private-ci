"use strict";
function reviewBenchmarkSource(h, input) {
 const R={schema:"hepta.root.hia-benchmark-source-review.v2",complete:false,checks:0,first_error:null,new_native_calls:0,new_reader_calls:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const raw=f=>f.encoding==="base64"?h.unb64(f.content):h.utf8(f.content);
 const pin=(b,p,n)=>{ck(b.length===p.bytes,n+" byte count");ck(h.sha256(b)===p.sha256,n+" SHA256");};
 const members=b=>{const out={};ck(b.members.length===b.member_count&&b.member_index.length===b.members.length,"member counts");for(const [i,f] of b.members.entries()){ck(!out[f.name],"unique member");pin(raw(f),f,f.name);ck(eq(b.member_index[i],{name:f.name,encoding:f.encoding,bytes:f.bytes,sha256:f.sha256}),"member index");out[f.name]=f;}return out;};
 const txt=(m,n)=>m[n].content,js=(m,n)=>h.losslessJSON(txt(m,n));
 try {
  const A=members(input.v1),B=members(input.v2);
  const r1="/home/qian-qi/.cache/ndu-hia-actor-three-arm-240-282018-v1",r2=r1.replace(/v1$/,"v2");
  const swap=s=>s.replaceAll(r1,r2);
  ck(swap(txt(A,"source_v1/benchmark.py"))===txt(B,"source_v1/benchmark.py"),"entry only namespace");
  ck(swap(txt(A,"source_v1/benchmark_io.py")).replaceAll("NATIVE_JOURNAL.jsonl","BENCHMARK_JOURNAL.jsonl")===txt(B,"source_v1/benchmark_io.py"),"only namespace and three journal literals");
  ck((txt(A,"source_v1/benchmark_io.py").match(/NATIVE_JOURNAL\.jsonl/g)||[]).length===3,"three old literals");
  ck(!txt(B,"source_v1/benchmark_io.py").includes("NATIVE_JOURNAL.jsonl"),"no unmatched old journal name");
  ck((txt(B,"source_v1/benchmark_io.py").match(/BENCHMARK_JOURNAL\.jsonl/g)||[]).length===4,"open/index/read/update same name");
  ck(swap(txt(A,"materialize_benchmark.py")).replaceAll("== 49","== 61")===txt(B,"materialize_benchmark.py"),"materializer only namespace and protected count");
  for(const [n,f] of Object.entries(A))if(n.startsWith("source_v1/")&&!["benchmark.py","benchmark_io.py","BENCHMARK_BINDING.json","SOURCE_FREEZE.json"].some(x=>n.endsWith("/"+x)))ck(eq(f,B[n]),"unchanged numerical source "+n);
  const binding1=js(A,"source_v1/BENCHMARK_BINDING.json"),binding2=js(B,"source_v1/BENCHMARK_BINDING.json");
  ck(txt(A,"source_v1/BENCHMARK_BINDING.json").split(r1).length===3&&swap(txt(A,"source_v1/BENCHMARK_BINDING.json"))===txt(B,"source_v1/BENCHMARK_BINDING.json"),"exact two namespace changes, all remaining binding bytes unchanged");
  ck(txt(A,"OUTPUT_PROTOCOL.json")===txt(B,"OUTPUT_PROTOCOL.json")&&txt(A,"NUMERIC_EQUIVALENCE.md")===txt(B,"NUMERIC_EQUIVALENCE.md"),"same protocol and arithmetic proof");
  for(const [m,root,n] of [[A,r1,49],[B,r2,61]]) {
   const freeze=js(m,"source_v1/SOURCE_FREEZE.json"),cfg=js(m,"MATERIALIZE_STDIN.json"),req=js(m,"MATERIALIZE_REQUEST.json"),run=js(m,"EXECUTION_REQUEST.json");
   ck(freeze.root===root&&Object.keys(freeze.files).length===11&&cfg.root===root&&cfg.files.length===12,"fixed source closure");
   for(const [name,p] of Object.entries(freeze.files))pin(raw(m["source_v1/"+name]),p,"freeze "+name);
   for(const file of cfg.files){const retained=m["source_v1/"+file.name];ck(retained&&Object.keys(file).length===5&&["encoding","bytes","sha256","content"].every(k=>file[k]===retained[k]),"source payload exact apart from retained path prefix");}
   ck(cfg.originals.length===n&&new Set(cfg.originals.map(x=>x.path)).size===n,"protected original closure");
   ck(req.args.at(-2)===txt(m,"materialize_benchmark.py")&&req.args.at(-1)===h.sha256(txt(m,"MATERIALIZE_STDIN.json"))&&req.stdin===txt(m,"MATERIALIZE_STDIN.json"),"exact materializer and stdin");
   ck(req.timeout_seconds===60&&req.memory_max_bytes===536870912&&req.cpu_quota_percent===100&&req.nice===15,"unchanged materializer caps");
   ck(run.timeout_seconds===120&&run.memory_max_bytes===1073741824&&run.cpu_quota_percent===100&&run.nice===15&&run.args.at(-1)===h.sha256(txt(m,"source_v1/SOURCE_FREEZE.json")),"unchanged compute caps and exact freeze");
  }
  const cfg1=js(A,"MATERIALIZE_STDIN.json"),cfg2=js(B,"MATERIALIZE_STDIN.json");
  const byPath=new Map(cfg2.originals.map(x=>[x.path,x]));
  for(const f of cfg1.originals)ck(eq(byPath.get(f.path),f),"all 49 originals retained");
  for(const [n,f] of Object.entries(A))if(n.startsWith("source_v1/")){const p=byPath.get(r1+"/"+n);ck(p&&p.pin.bytes===f.bytes&&p.pin.sha256===f.sha256,"new protection for every v1 source");}
  const c=js(B,"v1_materialization/ORIGINAL_CAPTURE.json"),request=h.losslessJSON(c.request),start=h.unwrap(c.H_START),terminal=h.unwrap(c.H_STATUS);
  pin(h.utf8(c.request),c.request_pin,"v1 actual request");
  ck(c.request===txt(A,"MATERIALIZE_REQUEST.json"),"actual request exact source");
  ck(start.audit_recorded&&start.job.id==="1a2ba17cbcd-49c7-20d9"&&start.job.launch_state==="launched","original materializer H");
  for(const k of ["host","executable","cwd","idempotency_key"])ck(start.job[k]===request[k],"original request "+k);
  ck(eq(start.job.args,request.args),"original argv");
  ck(start.job.request_digest==="e775ca2169328d3b2225743a5afbef6fca765ba72d2ad264ac8c28165d465704"&&String(start.job.request_fingerprint)===BigInt("0x"+start.job.request_digest.slice(0,16)).toString(),"full request fingerprint");
  ck(terminal.job_id===start.job.id&&terminal.exit_code===0&&terminal.output_complete&&terminal.output_durable&&terminal.terminal_publication_confirmed&&!terminal.cancelled&&!terminal.timed_out,"actual H0 durable terminal");
  const data={stdout:[],stderr:[]},offset={stdout:0,stderr:0},eof={stdout:false,stderr:false};
  for(const page0 of c.H_READ_PAGES){const page=h.unwrap(page0);ck(page.job_id===start.job.id,"page identity");for(const k of ["stdout","stderr"]){const p=page[k],b=h.unhex(p.bytes_hex);ck(p.offset===offset[k]&&p.next_offset===offset[k]+b.length,"contiguous full log");data[k].push(...b);offset[k]=p.next_offset;eof[k]=p.eof;}}
  for(const k of ["stdout","stderr"])ck(eof[k]&&terminal.log_synced[k]&&!terminal.log_truncated[k]&&terminal.log_errors[k]===null&&terminal.log_bytes[k].seen===offset[k]&&terminal.log_bytes[k].stored===offset[k],"dual durable EOF");
  const stdout=h.unutf8(new Uint8Array(data.stdout));ck(offset.stdout===28392&&offset.stderr===0&&stdout===txt(B,"v1_materialization/MATERIALIZATION_RESULT.json"),"whole original stdout");
  const result=h.losslessJSON(stdout);
  ck(result.complete&&result.first_error===null&&eq(result.old_before,result.old_after)&&eq(result.new_first,result.new_second),"source-only actual closure");
  ck(Object.keys(result.old_before).length===49&&Object.keys(result.new_first).length===12&&result.work.compiled===9&&result.work.opens===result.work.closes,"actual source counts");
  for(const file of cfg1.originals){ck(eq(result.old_before[file.name].pin,file.pin),"original protected pin");}
  for(const file of cfg1.files){ck(eq(result.new_first[file.name].pin,{bytes:file.bytes,sha256:file.sha256}),"actual new source pin");}
  for(const k of ["native_calls","model_calls","encoder_calls","fit_calls","imports_of_frozen_sources"])ck(result[k]===0,"no execution "+k);
  const no=js(B,"V1_BENCHMARK_NOT_DISPATCHED.json");
  ck(c.benchmark_dispatch_count===0&&no.benchmark_request_dispatched_by_agent===false&&no.benchmark_H===null&&no.measured_passes===0&&no.warmup_passes===0,"v1 source issue caught before benchmark");
  R.v1_materialize={job_id:start.job.id,request_digest:start.job.request_digest,fingerprint_decimal:String(start.job.request_fingerprint),exit_code:0,stdout_bytes:offset.stdout,stderr_bytes:0};
  R.changed_algorithm=false;R.corrected_journal_literals=3;R.protected_originals_v2=61;R.complete=true;
 }catch(e){R.first_error=String(e.stack||e);}
 return R;
}