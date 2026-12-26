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
