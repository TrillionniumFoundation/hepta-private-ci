function(){
const c=eval("("+load("rootCodec85")+")")(),r=load("minilm154_resolve_result"),o=load("minilm154_resolve_outputs"),m=load("minilm154_resolve_OUTPUT_MANIFEST");
function canonical(x){if(Array.isArray(x))return x.map(canonical);if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));return x;}
function eq(a,b){return JSON.stringify(canonical(a))===JSON.stringify(canonical(b));}function need(v,s){if(!v)throw Error(s);}
function pin(t){const b=c.enc(t);return{bytes:b.length,sha256:c.sha(b)};}
need(Object.keys(m.files).length===142&&Object.keys(o).length===143,"exact143outputs");
for(const [n,p]of Object.entries(m.files))need(eq(pin(o[n].text),p)&&eq(o[n].pin,p),"output "+n);
const s=load("MINILM153_RESOLVE_STATUS2_value"),rd=load("MINILM153_RESOLVE_READ2_value");
need(s.job_id==="1a2b20f68f4-d253-2ee90"&&s.exit_code===0&&s.output_complete&&s.output_durable&&s.terminal_publication_confirmed&&!s.cancelled&&!s.timed_out,"Hsuccess");
for(const stream of ["stdout","stderr"])need(rd[stream].eof&&rd[stream].offset===0&&rd[stream].next_offset===s.log_bytes[stream].stored&&s.log_bytes[stream].stored===s.log_bytes[stream].seen&&s.log_synced[stream]&&!s.log_truncated[stream]&&!s.log_errors[stream],"outerstream "+stream);
const stdout=c.parse(rd.stdout.text);need(stdout.passed&&stdout.commands===20&&stdout.first_error===null&&stdout.late_output_error===null&&stdout.numeric_forward_calls===0&&stdout.python_cleanup.length===0,"stdoutclosure");
need(r.passed&&r.first_error===null&&r.cleanup_errors.length===0&&r.python_cleanup.length===0&&r.retries===0&&r.numeric_forward_calls===0&&r.training_calls===0&&r.inference_library_imports===0&&r.installed===null&&!r.new_numeric_epoch_admitted,"resolveonly");
need(eq(r.source_before,r.source_after)&&eq(r.ABI_before,r.ABI_after)&&eq(r.bootstrap_before,r.bootstrap_after),"wholefirstlast");
const source=load("minilm153_final_payloads"),freeze=c.parse(source["source/SOURCE_FREEZE.json"].content);
for(const [n,p]of Object.entries(r.source_before))need(eq(pin(source["source/"+n].content),p),"source "+n);
need(Object.keys(r.source_before).length===11,"source11");
need(eq(r.ABI_before.pin,load("minilm152_abi_result")?load("minilm153_resolve_auth").abi.pin:r.ABI_before.pin),"ABI binding");
for(const f of load("minilm154_bootstrap_source_files").files){const n=f.path.includes("/ensurepip/")?"ensurepip":"venv";need(eq(pin(f.text),r.bootstrap_before.modules[n].pin),"actualbootstrap "+n);}
const pi=load("minilm154_bootstrap_pip_info"),pb=c.unb64(load("minilm154_bootstrap_pip_base64"));
need(load("minilm154_bootstrap_pip_verified")&&eq({bytes:pb.length,sha256:c.sha(pb)},r.bootstrap_before.selected_pip.pin)&&pi.path===r.bootstrap_before.selected_pip.path,"wholeactualpip");
const fixed=c.parse(source["source/WHEEL_INPUTS.json"].content).files,res=load("minilm154_resolve_RESOLVED_INPUTS");
need(fixed.length===20&&r.commands.length===20&&r.acquisitions.length===20&&res.wheels.length===20&&eq(res,r.resolved_inputs)&&res.downloaded_wheels===false,"fixed20");
let bytes=0,metadataBytes=0;const joins=[];
for(let i=0;i<20;i++){
const nn=String(i).padStart(2,"0"),cmd=r.commands[i],a=r.acquisitions[i],p=fixed[i],v=res.wheels[i],receipt=c.parse(o["commands/fetch_"+nn+".receipt.json"].text),argv=c.parse(o["commands/fetch_"+nn+".argv.json"].text),job=c.parse(o["jobs/"+nn+".json"].text),meta=c.parse(o["metadata/"+nn+".json"].text),network=c.parse(o["commands/fetch_"+nn+".stdout.bin"].text);
need(cmd.name==="fetch_"+nn&&eq(cmd.receipt,receipt)&&eq(cmd.receipt_pin,o["commands/fetch_"+nn+".receipt.json"].pin)&&eq(cmd.argv,argv.argv)&&eq(cmd.argv,receipt.argv),"command joins "+i);
need(receipt.passed&&receipt.started&&receipt.wait_returned&&receipt.waitpid_ECHILD&&receipt.process_group_absent&&receipt.returncode===0&&receipt.first_error===null&&receipt.cleanup_error===null&&receipt.eof.stdout&&receipt.eof.stderr,"Owner "+i);
for(const st of ["stdout","stderr"]){const lp=o["commands/fetch_"+nn+"."+st+".bin"].pin;need(lp.bytes===receipt.retained_log_bytes[st]&&lp.bytes===receipt.observed_bytes[st]&&lp.sha256===receipt.observed_sha256[st],"ownerlog "+i+st);}
const sub=receipt.linux_subreaper;need(sub.restored&&sub.enabled_before_spawn&&sub.restored_flag===sub.prior_flag&&sub.phases.natural.complete&&sub.phases.cleanup.complete&&sub.phases.natural.ECHILD_observations>0&&sub.phases.cleanup.ECHILD_observations>0,"subreaper "+i);
need(eq(a.network,network)&&a.complete&&a.index===i&&a.kind==="metadata"&&eq(a.actual,o["metadata/"+nn+".json"].pin)&&eq(a.job_pin,o["jobs/"+nn+".json"].pin),"acquisition "+i);
need(network.complete&&network.error===null&&network.cleanup_errors.length===0&&network.https_chain_and_hostname_verified&&network.bytes===a.actual.bytes&&network.sha256===a.actual.sha256&&job.index===i&&job.kind==="metadata"&&job.url==="https://pypi.org/pypi/"+p.name+"/"+p.version+"/json"&&job.output===a.path,"networkjob "+i);
need(meta.info.version===p.version&&meta.info.name.toLowerCase().replace(/[-_.]+/g,"-")===p.name,"releaseidentity "+i);
const matches=meta.urls.filter(x=>x.filename===p.filename);need(matches.length===1,"unique wheel "+i);const f=matches[0];
need(!f.yanked&&f.packagetype==="bdist_wheel"&&f.digests.sha256===p.published_sha256&&f.size>0,"fixedwhole "+i);
need(v.name===p.name&&v.version===p.version&&v.filename===p.filename&&v.sha256===f.digests.sha256&&v.bytes===f.size&&v.url===f.url&&v.requires_python_from_release===(f.requires_python??null),"exactselection "+i);
need(v.url.startsWith("https://files.pythonhosted.org/"),"fixedhost "+i);bytes+=v.bytes;metadataBytes+=a.actual.bytes;joins.push({index:i,name:p.name,version:p.version,filename:p.filename,bytes:v.bytes,sha256:v.sha256,Owner_closed:true,raw_metadata_pin:a.actual});
}
need(bytes===res.exact_wheel_bytes&&bytes<=(96<<20)&&metadataBytes===res.raw_metadata_bytes,"totals");
return{schema:"hepta.root.minilm-resolve-retained-verification.v1",passed:true,output_files:142,manifest_files_included:143,output_payload_bytes:Object.values(m.files).reduce((n,p)=>n+p.bytes,0),complete_raw_metadata_files:20,metadata_bytes:metadataBytes,wheel_bytes:bytes,Owner_closures:20,source_files_unchanged:11,ABI_before_after_equal:true,bootstrap_before_after_equal:true,actual_pip_full_collected:true,numeric_forward_calls:0,training_calls:0,inference_library_imports:0,installation:null,new_numeric_epoch_admitted:false,joins};
}
