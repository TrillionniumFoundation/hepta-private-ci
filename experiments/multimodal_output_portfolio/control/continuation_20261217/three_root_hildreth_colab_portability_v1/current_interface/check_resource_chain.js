function audit_deployed_resources(R,H) {
 const checks=[]; const ok=(name,v,detail=null)=>{checks.push({name,passed:v===true,detail});if(v!==true)throw Error(name)};
 const canon=v=>JSON.stringify(v&&typeof v==="object"?(Array.isArray(v)?v.map(x=>JSON.parse(canon(x))):Object.fromEntries(Object.keys(v).sort().map(k=>[k,JSON.parse(canon(v[k]))]))):v);
 const M=JSON.parse(R.release_map),job=M.job_registry.releases[M.job_registry.current], C=M.control;
 ok("actual schema2/current",M.schema===2&&M.job_registry.current==="research-30ec7cd-20261130");
 ok("actual current fixed directory",job.directory==="/home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd");
 const names={runner:"remote_runner.py",resource_profiles:"resource_profiles.py",selected_launcher:"account_launcher.py",adapter:"hepta_colab.py"};
 for(const [key,path]of Object.entries(names)){
  ok("actual current SHA "+path,H.identity(R[key]).sha256===job.files[path],H.identity(R[key]));
  ok("control compatibility same "+path,C.files[path]===job.files[path]);
 }
 ok("current runner hash",job.runner_sha256===H.identity(R.runner).sha256);
 ok("control base release identity",C.base_job_release===M.job_registry.current&&C.base_job_release_sha256===H.identity("hepta.colab.job-release.v1\u0000"+canon(job)).sha256);
 const unsigned=Object.fromEntries(Object.entries(C).filter(([k])=>k!=="sha256"));
 ok("control closure identity",C.sha256===H.identity("hepta.colab.control-closure.v1\u0000"+canon(unsigned)).sha256);
 ok("two profiles literal limits",R.resource_profiles.includes('LEGACY: (600, 32 << 20, 8 << 20)')&&R.resource_profiles.includes('RESEARCH: (3600, 128 << 20, 8 << 20)'));
 ok("profile fields exact three",R.resource_profiles.includes('FIELDS = ("max_wall_seconds", "max_artifact_bytes", "max_output_bytes")'));
 ok("default legacy explicit",R.resource_profiles.includes('result.get("resource_profile", LEGACY)'));
 ok("launcher validates contract",R.selected_launcher.includes("resources.verify_profile(record, profile)")&&R.selected_launcher.includes("resources.from_record(record)"));
 ok("ledger hashes profile and runner",R.adapter.includes('"profile_hash": profile.fingerprint')&&R.adapter.includes('"runner_sha256": runner_sha, "adapter_schema": 1'));
 ok("remote payload only three resource fields",R.adapter.includes('"remote_dir": job["remote_dir"], "wall_seconds": job["wall_seconds"],')&&R.adapter.includes('"artifacts": job["artifacts"], "max_artifact_bytes": self.profile.max_artifact_bytes,')&&R.adapter.includes('"max_output_bytes": self.profile.max_output_bytes}'));
 ok("remote resource validation before claim",R.runner.indexOf("_hepta_validate_resources(payload)\n    import hashlib")>=0);
 ok("remote inherits one FSIZE enforcement",R.runner.includes("resource.setrlimit(resource.RLIMIT_FSIZE")&&(R.runner.match(/setrlimit/g)||[]).length===1);
 for(const marker of ["memory.max","cpu.max","sched_setaffinity","setpriority","RLIMIT_AS","RLIMIT_CPU"])
  ok("scoped literal absence current resource path "+marker,![R.runner,R.resource_profiles,R.adapter].some(s=>s.includes(marker)));
 ok("runner taskgroup not cgroup",R.runner.includes("start_new_session=True")&&R.runner.includes("stop_group(proc)"));
 ok("failed artifact affects success",R.runner.includes('if artifact_errors and state == "succeeded":'));
 return {schema:"hepta.current-colab-resource.pure-checks.v1",count:checks.length,checks,candidate_executed:false,H_calls:0,refs_changed:false};
}
