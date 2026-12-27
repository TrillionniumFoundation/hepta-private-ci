function(e){
 const c=eval("("+load("rootCodec85")+")")(),canonical=eval("("+load("root188_canonical")+")");
 const same=(a,b)=>canonical(a)===canonical(b),pin=t=>({bytes:c.enc(t).length,sha256:c.sha(c.enc(t))});
 const checks={},failures=[];function ck(name,ok){checks[name]=(checks[name]||0)+1;if(!ok)failures.push(name);}
 const s=c.parse(e.stdout),r=c.parse(e.receiptRaw),st=e.status,j=e.job;
 ck("original_H_identity",st.job_id===j.id&&j.host==="rog");
 ck("H0_terminal",st.state==="succeeded"&&st.exit_code===0&&st.output_complete&&st.output_durable&&st.terminal_publication_confirmed&&!st.timed_out&&!st.cancelled&&!st.automatic_retry);
 ck("full_log_lengths",st.log_bytes.stdout.stored===st.log_bytes.stdout.seen&&st.log_bytes.stdout.stored===c.enc(e.stdout).length&&st.log_bytes.stderr.seen===0&&st.log_bytes.stderr.stored===0&&e.stdoutVerified.bytes===c.enc(e.stdout).length&&e.stdoutVerified.sha256===pin(e.stdout).sha256);
 ck("closed_log_status",["stdout","stderr"].every(n=>st.log_synced[n]===true&&st.log_truncated[n]===false&&st.log_errors[n]===null));
 ck("summary_complete",s.schema==="hepta.fit64.exact-parameter-materialization-summary.v1"&&s.passed===true&&s.first_error===null&&s.late_error===null&&s.cleanup.length===0);
 ck("full_original_receipt",same(pin(e.receiptRaw),s.receipt)&&e.receiptInfo.size===s.receipt.bytes&&e.receiptInfo.sha256===s.receipt.sha256&&e.receiptVerified===true);
 ck("receipt_complete",r.schema==="hepta.fit64.exact-parameter-materialization.v1"&&r.passed===true&&r.first_error===null&&r.late_error===null&&r.errors.length===0&&r.cleanup.length===0);
 ck("exact_authority",same(r.authority_pin,pin(e.authRaw))&&same(c.parse(e.authRaw),e.cfg.authority)&&r.source_publication===e.sourcePublication);
 ck("whole_configuration",same(r.config_pin,pin(e.cfgRaw))&&same(c.parse(e.cfgRaw),e.cfg));
 ck("whole_source_bundle",same(r.bundle_pin,pin(e.payloads["SOURCE_BUNDLE.json"].content)));
 ck("whole_freeze",same(r.freeze_pin,pin(e.payloads["source/SOURCE_FREEZE.json"].content)));
 const expected={};for(const[n,p]of Object.entries(e.payloads))if(n.startsWith("source/"))expected["source_v1/"+n.slice(7)]=pin(p.content);
 expected["transport_v1/AUTH.parameters.json"]=pin(e.authRaw);
 for(const[n,raw]of Object.entries(e.cfg.parent_evidence_utf8))expected["transport_v1/"+n]=pin(raw);
 ck("20_exact_payloads",Object.keys(expected).length===20&&same(Object.keys(expected).sort(),Object.keys(r.scan1).sort()));
 ck("two_equal_whole_scans",same(r.scan1,r.scan2));
 for(const[n,p]of Object.entries(expected)){
  const q=r.scan1[n],m=q?.metadata;
  ck("payload_full_pin_and_owned_mode",!!q&&same(q.pin,p)&&Array.isArray(m)&&m.length===9&&m[2]===33152&&m[3]===1000&&m[5]===1&&m[6]===p.bytes);
  const v=r.created_prefix[n];
  ck("each_payload_write_complete",!!v&&v.created===true&&v.complete===true&&same(v.intended,p)&&same(v.write_metadata,m));
 }
 const py=Object.keys(e.payloads).filter(n=>n.startsWith("source/")&&n.endsWith(".py")).map(n=>n.slice(7)).sort();
 ck("16_native10_compiled",r.native_files===16&&r.native_bytes===175688&&s.native_files===16&&s.compile_only===10&&same(r.compile_only.slice().sort(),py));
 ck("20_payloads21_final_files",Object.keys(r.created_prefix).length===20&&s.complete_created===21);
 ck("no_science_execution",s.run_created===false&&r.run_created===false&&r.old_original_files_written===0&&s.candidate_execute===0&&s.forward===0&&s.fit===0&&r.candidate_import===0&&r.candidate_execute===0&&r.network===0&&r.subprocess===0);
 ck("all67_opens_closed25_fsyncs",s.io.opens===67&&s.io.closes===67&&s.io.fsyncs===25);
 ck("exact_written_bytes",s.io.write_bytes===175688+10319+pin(e.authRaw).bytes+s.receipt.bytes);
 ck("unchanged_original_sides",Object.keys(e.cfg.parent_evidence_utf8).length===3&&Object.values(e.cfg.parent_evidence_utf8).reduce((a,t)=>a+c.enc(t).length,0)===10319);
 ck("bounded_resources",s.elapsed_seconds<120&&s.io.read_requested_bytes<=8*1024**2&&s.io.write_bytes<=2*1024**2&&s.io.read_calls<=1024&&s.io.write_calls<=1024);
 return{schema:"hepta.root.exact-native-parameter-materialization-review.v1",accepted:failures.length===0,checks,check_count:Object.values(checks).reduce((a,b)=>a+b,0),failures,H:{host:j.host,job_id:j.id,request_digest:j.request_digest,exit_code:st.exit_code,complete:st.output_complete,durable:st.output_durable,terminal_confirmed:st.terminal_publication_confirmed},source_publication:e.sourcePublication,authority_publication:e.authorityPublication,dispatch_publication:e.dispatchPublication,receipt:s.receipt,authority:r.authority_pin,summary:s,actual_scientific_calls:0,actual_typed_exports:0,actual_original_reader_inputs:0};
}
