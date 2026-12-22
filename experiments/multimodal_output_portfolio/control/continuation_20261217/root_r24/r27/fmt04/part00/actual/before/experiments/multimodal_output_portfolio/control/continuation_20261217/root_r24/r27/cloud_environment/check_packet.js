function checkEncoderEnvironmentObservation(input,I){
"use strict";
let checks=0;const need=(x,s)=>{checks++;if(!x)throw Error(s);};
need(JSON.stringify(I.pinText(input.source))===JSON.stringify({"bytes":14891,"sha256":"bf8aef59c7bc947c11c64da75e7bb7e42a4c8156468768bcf16dcf8860d974ad","git_blob":"9b9755d1c1986bee6cb34cf66dd1982b2aa631e2"}),"complete source");
need(JSON.stringify(I.pinText(input.builder))===JSON.stringify({"bytes":2513,"sha256":"2d923afcb21427f0f3c8ada2ea93e49a8085cf1e6898dd328b7fe05387fd5e02","git_blob":"80b3156ecdddab2a755651fb16d2ed8ae360229d"}),"complete builder");
const out=eval("("+input.builder+")")(input.source,I);
need(JSON.stringify(out,null,2)+"\n"===input.packet,"whole packet rebuild");
const req=JSON.parse(out.request.text),mf=JSON.parse(out.manifest.text);
need(req.source_sha256===I.pinText(input.source).sha256,"same executed source");
need(mf.files.length===1&&mf.files[0].bytes===I.pinText(out.request.text).bytes&&mf.files[0].sha256===I.pinText(out.request.text).sha256,"whole only input");
need(mf.total_bytes===out.request.bytes&&mf.total_bytes<=8192,"tiny actual private input");
need(mf.owning_task===out.task_id&&mf.is_private===true&&mf.license_name==="Proprietary","private task declaration");
need(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(out.task_id),"normal request id");
need(!out.task_id.includes("n12")&&out.root!=="/home/qian-qi/HeptaRuntimeTasks/ndu-n12-private-colab-minimax-v1","old unknown excluded");
need(out.plan_argv.includes("--colab-private-inputs-v1")&&!out.plan_argv.includes("--colab-resource-profile")&&!out.plan_argv.includes("--colab-private-inputs-cpu600-v1"),"known current old60 normal route");
need(out.plan_argv[out.plan_argv.indexOf("--account")+1]==="qiqian"&&out.plan_argv[out.plan_argv.indexOf("--timeout")+1]==="60","explicit one account and60");
need(out.plan_argv.filter(x=>x==="--artifact").length===1&&out.plan_argv.at(-1)==="ENCODER_ENVIRONMENT.json","managed attestation names injected by original normalrouter");
need(out.collect_argv.at(-1)==="1048576"&&out.mode_decimal===384,"bounded collect/private stage");
for(const key of ["--request-id","--source","--private-input-manifest","--colab-private-inputs-v1","--artifact","--max-bytes"])
 need(input.router.includes('"'+key+'"'),"actual CLI option "+key);
need(input.protocol.includes("private-cpu-process-60-v1")&&input.protocol.includes("'cpu_soft_seconds': 45, 'cpu_hard_seconds': 46")&&input.protocol.includes("'address_space_bytes': 1 << 30"),"actual unchanged old profile");
for(const text of ['"foundation_forward_calls": 0','"foundation_VJP_calls": 0','"network_calls": 0','"installation_attempts": 0','"private600_registered_or_ready": False','"new_science_started": False'])
 need(input.source.includes(text),"observational output "+text);
need(!/^import (torch|torchvision|transformers)\b/m.test(input.source)&&!/^from (torch|torchvision|transformers)\b/m.test(input.source),"no foundation imports");
need(input.source.includes('os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600')&&input.source.includes('stable(path, 65536, owner=True) == raw'),"create-only whole readback");
need(input.source.includes('"cpu_seconds": 32, "wall_seconds": 42')&&input.source.includes('len(raw) <= 65536'),"fixed observation budget");
need(input.source.includes('sys.version.split()[0] == LOCK["python"] and not mismatches')&&input.source.includes('and all(row["matches"] for row in source_rows)'),"version and real whole source separately checked");
return {schema:"hepta.encoder.environment-observation-source-check.v1",passed:true,checks,
 input_pins:Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)])),
 private_input_bytes:out.request.bytes,three_files:out.create_only_files.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob})),
 actual_native_compilation:false,actual_normal_execution:false,private600_ready:false};
}