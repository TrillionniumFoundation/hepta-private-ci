function verifyCacheText(p) {
  const checks = [];
  function need(condition, label) { checks.push({ label, passed: !!condition }); if (!condition) throw Error(label); }
  function bytes(s) { let n = 0; for (const c of s) { const x=c.codePointAt(0); n += x<128?1:x<2048?2:x<65536?3:4; } return n; }
  function sameTuple(a,b) { return ["path","bytes","sha256","git_blob"].every(k=>a[k]===b[k]); }
  const d=JSON.parse(p.cache_delta), delivery=JSON.parse(p.cache_delivery);
  const names=["cache_helper","cache_workflow","cache_run","cache_protocol","cache_delta","cache_peer"];
  for(let i=0;i<names.length;i++) need(bytes(p[names[i]])===delivery.files[i].bytes,names[i]+":UTF8_bytes");
  for(const kind of ["helper","workflow"]) {
    const original=p["cache_old_"+kind]; let changed=original;
    for(const [i,e] of d[kind+"_replacements"].entries()) {
      need(changed.split(e.before).length-1===e.occurrences,kind+":forward_occurrences:"+i);
      changed=changed.split(e.before).join(e.after);
    }
    need(changed===p["cache_"+kind],kind+":forward_exact");
    for(const [i,e] of [...d[kind+"_replacements"]].reverse().entries()) {
      need(changed.split(e.after).length-1===e.occurrences,kind+":inverse_occurrences:"+i);
      changed=changed.split(e.after).join(e.before);
    }
    need(changed===original,kind+":inverse_exact");
  }
  const old=JSON.parse(p.cache_old_run), next=JSON.parse(p.cache_run), priv=JSON.parse(p.private_run);
  const op=new Map(old.pins.map(x=>[x.path,x])), np=new Map(next.pins.map(x=>[x.path,x])), pp=new Map(priv.pins.map(x=>[x.path,x]));
  need(op.size===30&&np.size===34,"old30_new34_unique");
  for(const [path,row] of op)need(sameTuple(np.get(path),row),"old_tuple_unchanged:"+path);
  const added=[...np.keys()].filter(x=>!op.has(x)).sort();
  need(JSON.stringify(added)===JSON.stringify(["codex-rs/cli/Cargo.toml","codex-rs/cli/build.rs","codex-rs/utils/build-identity/src/lib.rs","codex-rs/utils/cargo-bin/src/lib.rs"]),"only_four_CLI_additions");
  for(const path of added)need(sameTuple(np.get(path),pp.get(path)),"previously_root_reviewed_CLI_tuple:"+path);
  need(next.pins.reduce((s,x)=>s+x.bytes,0)===778174,"source_pin_total");
  for(const k of ["source_commit","source_tree","base_commit","changed_rust","packages"])need(JSON.stringify(next[k])===JSON.stringify(old[k]),"fixed_cache_contract:"+k);
  need(JSON.stringify(next.required_tests.slice(0,6))===JSON.stringify(old.required_tests),"old_six_required_fixtures");
  need(JSON.stringify(next.required_tests.slice(6))===JSON.stringify(["native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone"]),"requires_actual_old_failure");
  for(const e of next.engineering_sources)need(sameTuple(e,delivery.files.find(x=>x.path===e.path)),"engineering_tuple:"+e.path);
  need(p.cache_workflow.includes("cancel-in-progress: false"),"old_jobs_not_cancelled");
  return {schema:"hepta.cache-v3.root-exact-text-review.v1",passed:true,check_count:checks.length,checks,
    bytes_and_exact_strings_checked:true,independent_crypto_recalculation:false,
    blob_identities:"Full bodies obtained by GitHub fetch_blob using fixed Git IDs; no replaced body inferred from SHA alone",
    candidate_AST_import_execution:false,Rust_build_test_fix_fmt:false,model_or_RNG:false,
    failed_primary_executor_attempt:"CreateProcess rejected: exec-server transport disconnected; recovery timed out after 45s; the proposed Python reader was not started",
    reader_runtime:"functions V8; plain UTF-8 byte counts, JSON and exact string replacement only"};
}
const result = verifyCacheText(packet);
