"use strict";
function reviewF32Delivery(h,bundle){
 const R={schema:"hepta.root.f32-main-review.v3",complete:false,first_error:null,checks:0,source_files:0,source_bytes:0,patch_hunks:0,patch_stages:[],H_operations:[],test_runs:[],new_target_calls:0,new_tests:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const pin=(s,p,l)=>{ck(h.utf8(s).length===p.bytes,l+" bytes");ck(h.sha256(h.utf8(s))===p.sha256,l+" sha");};
 const lines=s=>s===""?[]:s.endsWith("\n")?s.slice(0,-1).split("\n"):null;
 const M={};for(const m of bundle.members){pin(m.content,m,m.filename);M[m.filename]=m.content;}
 const S=JSON.parse(M["SOURCE_CAPTURE.json"]),H=JSON.parse(M["H_ORIGINALS.json"]),base={},final={},stages=[];
 function parse(text){
  const ls=lines(text);ck(ls!==null,"patch newline");const files=[];let i=0;
  while(i<ls.length){
   if(!ls[i].startsWith("--- ")){i++;continue;}
   const oldPath=ls[i++].slice(4),newPath=ls[i++].slice(4);ck(ls[i-1].startsWith("+++ "),"paired header");
   const name=(newPath==="/dev/null"?oldPath:newPath).replace(/^[ab]\//,""),hunks=[];
   while(i<ls.length&&!ls[i].startsWith("--- ")&&!ls[i].startsWith("diff --git ")){
    if(!ls[i].startsWith("@@ ")){i++;continue;}
    const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(ls[i++]);ck(m!==null,"hunk header");
    const oldStart=+m[1],oldCount=m[2]===undefined?1:+m[2],newStart=+m[3],newCount=m[4]===undefined?1:+m[4],a=[],b=[];
    while(i<ls.length&&/^[ +\-]/.test(ls[i])&&!ls[i].startsWith("--- ")){
     const x=ls[i++];if(x[0]!=="+")a.push(x.slice(1));if(x[0]!=="-")b.push(x.slice(1));
    }
    ck(a.length===oldCount&&b.length===newCount,"body counts");hunks.push({oldStart,newStart,a,b});R.patch_hunks++;
   }
   ck(hunks.length>0,"hunks exist");files.push({name,hunks});
  }return files;
 }
 function apply(map,files,reverse){
  const out={...map};for(const f of files){
   const old=lines(out[f.name]??"");ck(old!==null,"source newline");const next=[];let cursor=0;
   for(const x of f.hunks){
    const a=reverse?x.b:x.a,b=reverse?x.a:x.b,n=reverse?x.newStart:x.oldStart,start=n===0?0:n-1;
    ck(start>=cursor,"ordered hunk");ck(same(old.slice(start,start+a.length),a),"exact context "+f.name);
    next.push(...old.slice(cursor,start),...b);cursor=start+a.length;
   }next.push(...old.slice(cursor));out[f.name]=next.length?next.join("\n")+"\n":"";
  }return out;
 }
 function snapshot(map,name){
  const s=S.snapshots.find(x=>x.name===name);ck(!!s,"snapshot "+name);
  for(const e of s.entries){if(e.absent)ck(map[e.path]===undefined||map[e.path]==="","absent "+e.path);else pin(map[e.path],e,name+" "+e.path);}
 }
 try{
  ck(S.complete&&S.first_error===null&&S.head===bundle.base_commit,"capture and base");
  ck(bundle.base_commit==="a09f6a410113eea200c5d4651d1c61d8dc7e0fea","exact main");
  for(const f of S.files){
   pin(f.content,f,f.path);final[f.path]=f.content;R.source_files++;R.source_bytes+=f.bytes;
   if(f.base.absent)base[f.path]="";else{pin(f.base.content,f.base,f.path+" base");base[f.path]=f.base.content;}
  }
  ck(R.source_files===18&&R.source_bytes===585469,"full source closure");
  const patches=[...S.parent_patches.map(p=>({name:p.stage,content:p.content,pin:p})),...S.extras.map(p=>({name:p.name,content:p.content,pin:p})),{name:"FIX_FMT_DELTA.patch",content:M["FIX_FMT_DELTA.patch"]}];
  let current={...base};
  for(const p of patches){
   if(p.pin)pin(p.content,p.pin,p.name);if(["c1","f32","joint"].includes(p.name))snapshot(current,p.name+"_before");if(p.name==="ADAPTER_SOURCE.patch")snapshot(current,"adapter_before");
   const parsed=parse(p.content),next=apply(current,parsed,false),back=apply(next,parsed,true);ck(same(back,current),"reverse "+p.name);
   current=next;if(["c1","f32","joint"].includes(p.name))snapshot(current,p.name+"_after");if(p.name==="ADAPTER_SOURCE.patch")snapshot(current,"adapter_after");
   R.patch_stages.push({name:p.name,files:parsed.length,hunks:parsed.reduce((n,x)=>n+x.hunks.length,0),forward_and_reverse:true});stages.push({name:p.name,files:{...current}});
  }
  ck(same(current,final),"final full reconstruction");ck(S.bazel_lock.same_bytes&&same(S.bazel_lock.final,S.bazel_lock.base),"unchanged Bazel lock");
  for(const e of S.snapshots.find(x=>x.name==="f32_after").entries)pin(final[e.path],e,"unchanged F32");
  ck(same(H.map(x=>x.name),["discovery","checkout","overlay","cache_setup","bazel","test","fixture_fix","test_v2","fixture_fix2","test_v3","fix","fmt","capture"]),"operation order");
  for(const op of H){
   const start=h.unwrap(op.start_response),term=h.unwrap(op.terminal_response),j=start.job;
   ck(start.audit_recorded===true&&j.id===op.job_id&&j.request_digest===op.request_digest&&String(j.request_fingerprint)===op.fingerprint_decimal,"H identity "+op.name);
   for(const k of ["host","executable","cwd","idempotency_key"])ck(j[k]===op.request[k],"request/start "+k);
   ck(same(j.args,op.request.args),"argv");ck(same(j.env_keys,Object.keys(op.request.env).sort()),"env keys");
   const memory=op.name==="capture"?536870912:["cache_setup","fixture_fix","fixture_fix2"].includes(op.name)?268435456:8589934592;
   ck(op.request.memory_max_bytes===memory&&op.request.cpu_quota_percent===200&&op.request.nice===15,"original per-operation resource caps");
   ck(term.job_id===op.job_id&&term.exit_code===op.exit_code&&term.output_complete&&term.output_durable&&term.terminal_publication_confirmed&&!term.timed_out&&!term.cancelled,"full terminal");
   ck(term.state===(op.exit_code===0?"succeeded":"failed"),"H state");
   const streams={stdout:"",stderr:""},offsets={stdout:0,stderr:0},eof={stdout:false,stderr:false};
   for(const raw of op.read_responses){const p=h.unwrap(raw);ck(p.job_id===op.job_id,"page job");
    for(const k of ["stdout","stderr"]){const v=p[k],b=h.unhex(v.bytes_hex);ck(v.offset===offsets[k]&&v.next_offset===v.offset+b.length,"gapless pages");
     streams[k]+=h.unutf8(b);offsets[k]=v.next_offset;eof[k]=v.eof;}
   }
   for(const k of ["stdout","stderr"]){
    ck(eof[k]&&term.log_synced[k]&&!term.log_truncated[k]&&term.log_errors[k]===null,"durable dual eof");
    pin(streams[k],op.streams[k],"stream "+op.name+"/"+k);ck(streams[k]===op.streams[k].utf8&&offsets[k]===term.log_bytes[k].stored&&offsets[k]===term.log_bytes[k].seen,"whole streams");
   }
   ck(op.exit_code===(["test","test_v2"].includes(op.name)?100:0),"preserved failures");
   R.H_operations.push({name:op.name,job_id:op.job_id,request_digest:op.request_digest,fingerprint_decimal:op.fingerprint_decimal,exit_code:op.exit_code,stdout:offsets.stdout,stderr:offsets.stderr});
   if(["test","test_v2","test_v3"].includes(op.name)){
    const tally={},seen=new Map();let repeated_summary_rows=0;for(const line of streams.stderr.split("\n")){
     const m=/^\s*(?:TRY\s+\d+\s+)?(PASS|FAIL)\s+\[\s*[\d.]+s\]\s+\(\s*(\d+)\/(\d+)\)\s+(codex-hepta-[a-z-]+)(?:::|\s)/.exec(line);if(!m)continue;
     if(seen.has(+m[2])){ck(seen.get(+m[2])===line,"identical repeated summary row");repeated_summary_rows++;continue;}seen.set(+m[2],line);tally[m[4]]??={pass:0,fail:0};tally[m[4]][m[1]==="PASS"?"pass":"fail"]++;
    }
    const expected=op.name==="test_v3"?{"codex-hepta-ndu":{pass:194,fail:0}}:{"codex-hepta-ndu":{pass:193,fail:1},"codex-hepta-neuron":{pass:347,fail:0}};
    ck(Object.entries(expected).every(([k,v])=>same(tally[k],v))&&Object.keys(tally).length===Object.keys(expected).length,"actual tally");
    ck(seen.size===(op.name==="test_v3"?194:541),"full result coverage");R.test_runs.push({name:op.name,tally,repeated_summary_rows});
   }
  }
  ck(H[5].streams.stderr.utf8.includes("DuplicateEvidence"),"first original failure");ck(H[7].streams.stderr.utf8.includes("InvalidOutcome"),"second original failure");
  ck(bundle.after_fix_fmt_tests===0||bundle.after_fix_fmt_tests===false,"no tests after fix/fmt");R.complete=true;
 }catch(e){R.first_error=String(e?.message??e);}
 return {report:R,stages,base,final};
}
return {reviewF32Delivery};
