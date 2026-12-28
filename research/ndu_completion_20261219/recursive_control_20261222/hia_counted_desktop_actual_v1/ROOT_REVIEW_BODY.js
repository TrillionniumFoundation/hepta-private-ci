function reviewRootDesktopActual(bundle,m,bound,h) {
  const checks=[],check=(name,ok)=>{checks.push({name,passed:ok===true});if(ok!==true)throw Error(name);};
  const canon=x=>Array.isArray(x)?"["+x.map(canon).join(",")+"]":x&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}":JSON.stringify(x);
  const eq=(a,b)=>canon(a)===canon(b),pin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(h.utf8(s))});
  const parse=n=>JSON.parse(m[n].content);
  function original(rec){check("fulfilled retained record",rec.result.status==="fulfilled"&&rec.result.value.isError!==true);const t=rec.result.value.content.filter(x=>x.type==="text");check("one original JSON text",t.length===1);return {text:t[0].text,value:h.losslessJSON(t[0].text)};}
  const manifest=parse("original/native/OUTPUT_MANIFEST.json"),seen=new Map(),chunks=new Map();
  const records=[...parse("native/OUTPUT_INITIAL_READ_RECORDS.json"),...parse("native/OUTPUT_CAPTURE_READ_RECORDS.json")];
  for(const rec of records){
    const o=original(rec).value;
    if(o.files){
      check("complete independent read bundle",o.truncated===false&&o.encoding==="utf-8");
      for(const f of o.files){
        const name=f.path.split("/").pop(),member=m["original/native/"+name];
        check("exact complete text "+name,!!member&&f.eof===true&&f.text===member.content&&eq(pin(f.text),{bytes:f.size,sha256:f.sha256})&&rec.request.paths.includes(f.path)&&!seen.has(name));
        seen.set(name,{version:f.version,path:f.path});
      }
    }else{
      const name=o.path.split("/").pop(),a=chunks.get(name)||[],bytes=h.unb64(o.data_base64);
      check("complete pinned chunk "+name+":"+o.offset,o.path===rec.request.path&&o.offset===rec.request.offset&&o.next_offset===o.offset+bytes.length&&h.sha256(bytes)===o.chunk_sha256&&bytes.length<=rec.request.limit&&(!rec.request.expected_version||rec.request.expected_version===o.version));
      a.push({...o,decoded:bytes});chunks.set(name,a);
    }
  }
  for(const [name,parts] of chunks){
    parts.sort((a,b)=>a.offset-b.offset);let offset=0;const bytes=new Uint8Array(parts[0].size);
    for(const p of parts){check("contiguous same-version binary "+name+":"+offset,p.offset===offset&&p.version===parts[0].version&&p.size===bytes.length&&p.eof===(p.next_offset===p.size));bytes.set(p.decoded,offset);offset=p.next_offset;}
    const f=m["original/native/"+name];check("whole original binary "+name,offset===bytes.length&&f.bytes===bytes.length&&h.sha256(bytes)===f.sha256&&h.unutf8(bytes)===f.content&&!seen.has(name));seen.set(name,{version:parts[0].version,path:parts[0].path});
  }
  check("exact 24 received native members",seen.size===24&&[...seen.keys()].every(n=>!!m["original/native/"+n]));
  for(const f of manifest.files){const s=seen.get(f.name),v=f.metadata;check("manifest physical version "+f.name,s.version===[v[0],v[1],v[6],v[7],v[8]].join(":"));}
  for(const phase of ["materialize","native"]){
    const req=parse(phase+"/REQUEST.json"),start=h.losslessJSON(m[phase+"/H_START_ORIGINAL.json"].content),startTool=parse(phase+"/H_START_TOOL.json");
    const startText=startTool.content.filter(x=>x.type==="text").map(x=>x.text);
    check(phase+" original launch text exact",startText.length===1&&startText[0]===m[phase+"/H_START_ORIGINAL.json"].content);
    check(phase+" frozen launch",start.reused===false&&start.launch.ok===true&&start.job.launch_state==="launched"&&start.job.host===req.host&&start.job.idempotency_key===req.idempotency_key&&start.job.executable===req.executable&&start.job.cwd===req.cwd&&eq(start.job.args,req.args)&&eq(start.job.env_keys,Object.keys(req.env).sort()));
    const st=original(parse(phase+"/H_STATUS_RECORDS.json")[0]).value;
    check(phase+" successful durable H0",st.job_id===start.job.id&&st.exit_code===0&&st.state==="succeeded"&&st.automatic_retry===false&&st.timed_out===false&&st.cancelled===false&&st.output_complete===true&&st.output_durable===true&&st.terminal_publication_confirmed===true);
    const rs=parse(phase+"/H_READ_RECORDS.json"),joined={stdout:"",stderr:""},offs={stdout:0,stderr:0};let last;
    for(const rr of rs){const r=original(rr).value;check(phase+" log job",r.job_id===start.job.id&&rr.request.job_id===start.job.id);for(const s of ["stdout","stderr"]){const b=h.unhex(r[s].bytes_hex);check(phase+" "+s+" contiguous original bytes "+offs[s],r[s].offset===offs[s]&&rr.request[s+"_offset"]===offs[s]&&r[s].next_offset===offs[s]+b.length&&h.unutf8(b)===r[s].text);offs[s]=r[s].next_offset;joined[s]+=r[s].text;}last=r;}
    for(const s of ["stdout","stderr"])check(phase+" "+s+" full EOF pin",joined[s]===m[phase+"/"+s+".txt"].content&&last[s].eof===true&&last[s].size===offs[s]&&st.log_bytes[s].seen===offs[s]&&st.log_bytes[s].stored===offs[s]&&st.log_synced[s]===true&&st.log_truncated[s]===false&&st.log_errors[s]===null);
  }
  check("Root frozen materialize request exact",m["materialize/REQUEST.json"].content===bound.materialize_request.content);
  const mat=parse("materialize/MATERIALIZATION_RECEIPT.json"),binding=parse("materialize/BINDING.json"),bTemplate=JSON.parse(bound.binding_template.content);
  bTemplate.elf.metadata=mat.elf_created.metadata;
  check("BINDING only real copy metadata",eq(binding,bTemplate)&&m["materialize/stdout.txt"].content===m["materialize/MATERIALIZATION_RECEIPT.json"].content&&eq(pin(m["materialize/BINDING.json"].content),{bytes:mat.binding_created.bytes,sha256:mat.binding_created.sha256}));
  const fInfos=parse("materialize/FILE_INFO_RECORDS.json"),bReads=parse("materialize/BINARY_READ_RECORDS.json");
  for(const f of fInfos){const info=original(f).value,r=bReads.find(x=>x.name===f.name),v=original(r).value,b=h.unb64(v.data_base64),member=m["materialize/"+f.name];check("materialized independent full file "+f.name,info.path===f.request.path&&info.path===r.request.path&&r.request.expected_version===info.version&&v.version===info.version&&v.path===info.path&&v.offset===0&&v.next_offset===v.size&&v.size===info.size&&v.eof===true&&h.sha256(b)===v.chunk_sha256&&v.chunk_sha256===info.sha256&&h.unutf8(b)===member.content);}
  check("materialization work retained",mat.complete===true&&mat.first_error===null&&mat.HIA_target_calls===0&&mat.Rust_executions===0&&mat.model_calls===0&&mat.elapsed_before_receipt<50&&mat.io_before_receipt.read_bytes<=536870912&&mat.io_before_receipt.write_bytes<=4194304&&mat.io_before_receipt.opens===mat.io_before_receipt.closes);
  const sourceNames=JSON.parse(m["frozen/EXECUTION_FREEZE.json"].content).files;
  for(const f of sourceNames){const mm=m["frozen/Python/source_v1/"+f.path],a=mat.source_created.find(v=>v.path===mat.root+"/source_v1/"+f.path);check("source pinned before and after "+f.path,!!mm&&eq(pin(mm.content),{bytes:f.bytes,sha256:f.sha256})&&!!a&&a.bytes===f.bytes&&a.sha256===f.sha256);}
  check("all materialization identities unchanged",eq(mat.source_created,mat.source_rechecked)&&eq(mat.runtime_before,mat.runtime_after)&&eq(mat.selectors_before,mat.selectors_after)&&eq(mat.binary_before,mat.binary_after)&&eq(mat.witness_before,mat.witness_after)&&eq(mat.elf_created,mat.elf_after));
  const tmpl=JSON.parse(bound.native_template.content).request;
  tmpl.args[tmpl.args.length-2]=String(m["materialize/BINDING.json"].bytes);tmpl.args[tmpl.args.length-1]=m["materialize/BINDING.json"].sha256;tmpl.stdin=m["materialize/ACCEPTANCE.json"].content;
  check("native request only actual BINDING and accepted H filled",eq(tmpl,parse("native/REQUEST.json")));
  const outputs=[...seen.keys()].sort().map(name=>({...m["original/native/"+name],name,metadata:manifest.files.find(f=>f.name===name)?.metadata}));
  const input={outputs,inputs:Object.values(m).filter(f=>f.name.startsWith("frozen/")).map(f=>({...f,name:f.name.slice(7)})),request:parse("native/REQUEST.json"),bound:m["native/REQUEST.json"],binding:m["materialize/BINDING.json"].content,materialization:m["materialize/MATERIALIZATION_RECEIPT.json"].content,acceptance:m["materialize/ACCEPTANCE.json"].content,matReview:m["materialize/REVIEW.json"].content,start:m["native/H_START_ORIGINAL.json"].content,status:original(parse("native/H_STATUS_RECORDS.json")[0]).text,read:original(parse("native/H_READ_RECORDS.json")[0]).text,stdout:m["native/stdout.txt"].content,utf8:h.utf8};
  const body=m["review/NATIVE_REVIEW_BODY.js"].content;
  const independent=Function("return ("+body+");")()(input,pin,s=>({value:h.losslessJSON(s)}));
  const normalized=o=>({...o,checks:o.checks.map(x=>[x.name,x.passed]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)}); check("Root reconstructs all original 482 checks",independent.passed===true&&independent.check_count===482&&eq(normalized(independent),normalized(parse("review/NATIVE_REVIEW.json"))));
  return {schema:"hepta.hia.counted-desktop-Root-actual-review.v1",accepted_by:"Root",accepted:true,bundle:{blob:"2815235c4b40620ebb62517d3b974f1312db0ef5",bytes:3226039,sha256:"2b5f37a96af1dcc4ff09e97a2bb2b82cd319011b9b936a169c67729ee992911d"},member_pins:72,transport_and_binding_checks:checks,retained_native_checks:482,all_passed:true,actual:independent.actual,scope:"Six actual counted-DAG native calls in the accepted desktop fixture; original 343 normal tests remain distinct; no natural model, owner, physical fee or service clock adoption.",root_review_execution:{new_H:0,new_Rust:0,new_native:0,retained_output_comparison:true,independent_BigInt_rows:6},original_initial_peer_review_failure_retained:true};
}
