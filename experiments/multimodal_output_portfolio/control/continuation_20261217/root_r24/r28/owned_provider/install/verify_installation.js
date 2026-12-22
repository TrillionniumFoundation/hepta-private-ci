function verifyOwnedInstall(t,I){
 let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m);};
 const norm=x=>Array.isArray(x)?x.map(norm):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,norm(x[k])])):x,eq=(a,b)=>JSON.stringify(norm(a))===JSON.stringify(norm(b)),pin=r=>({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob});
 const inputPins=Object.fromEntries(Object.entries(t).map(([k,v])=>[k,I.pinText(v)]));
 need(inputPins.request.git_blob==="3ec466e9ccb2834b977d5355380bd381c288eaa7","frozen request");
 const req=JSON.parse(t.request),launch=JSON.parse(t.launch),s=JSON.parse(t.status),o=JSON.parse(t.output),r=JSON.parse(t.result),m=JSON.parse(t.manifest),pre=JSON.parse(t.preflightResult),cfg=JSON.parse(t.preflightInput),ic=JSON.parse(req.stdin);
 const specLine=req.args[3].split("\n").find(l=>l.startsWith("SPEC = json.loads(")),spec=JSON.parse(JSON.parse(specLine.slice("SPEC = json.loads(".length,-1)));
 need(launch.reused===false&&launch.audit_recorded===true&&launch.local_record_pending===false&&launch.launch.ok===true&&launch.job.launch_state==="launched"&&launch.job.launch_error===null,"original successful launch");
 for(const k of ["host","executable","args","cwd","idempotency_key"])need(eq(launch.job[k],req[k]),"full original job "+k);
 need(eq(launch.job.env_keys,Object.keys(req.env).sort()),"environment keys");
 need(s.job_id===launch.job.id&&o.job_id===s.job_id&&s.audit_recorded===true&&o.audit_recorded===true&&s.state==="succeeded"&&s.exit_code===0&&s.cancelled===false&&s.timed_out===false&&s.automatic_retry===false&&s.output_complete===true&&s.output_durable===true&&s.terminal_publication_confirmed===true&&s.terminal_publication_protocol===1,"same durable original terminal");
 for(const k of ["stdout","stderr"]){const f=o[k],b=I.utf8(f.text);need(f.offset===0&&f.eof===true&&f.size===b.length&&f.next_offset===b.length&&f.bytes_hex===Array.from(b,x=>x.toString(16).padStart(2,"0")).join(""),"whole log "+k);need(s.log_bytes[k].seen===b.length&&s.log_bytes[k].stored===b.length&&s.log_synced[k]===true&&s.log_truncated[k]===false&&s.log_errors[k]===null,"durable log "+k);}
 need(o.stderr.text==="","empty actual stderr");const pub=JSON.parse(o.stdout.text);
 need(pub.exit_code===0&&pub.passed===true&&pub.normal_registration_changed===true&&pub.original_H_terminal_and_full_reception_required===true&&pub.result.path===spec.root+"/INSTALL_RESULT.json"&&pub.manifest.path===spec.root+"/INSTALL_MANIFEST.json"&&eq(pin(pub.result),inputPins.result)&&eq(pin(pub.manifest),inputPins.manifest),"complete actual publication");
 need(r.schema==="hepta.owned-encoder.normal-install-result.v1"&&r.schema===pub.schema&&r.passed===true&&r.normal_registration_changed===true&&r.provider_calls===0&&r.science_executed===false&&r.execution_job_or_account_ledger_modified===false&&r.old_releases_modified===false,"successful limited installation");
 for(const k of ["error","error_type","traceback"])need(!Object.hasOwn(r,k),"no failure "+k);
 need(m.schema==="hepta.owned-encoder.normal-install-manifest.v1"&&m.passed===true&&m.normal_registration_changed===true&&m.atomic_replacements_completed===2&&eq(m.result,pub.result),"whole manifest");
 need(eq(r.input,I.pinText(req.stdin))&&eq(r.actual_preflight,ic.preflight)&&eq(ic.preflight.result,inputPins.preflightResult)&&eq(ic.preflight.manifest,inputPins.preflightManifest)&&eq(r.ROOT_external_H_assertion,ic.root_full_H_acceptance)&&eq(r.normal_source_closure,spec.normal_source_closure),"whole prerequisite and source closure");
 need(r.cpu_seconds>=0&&r.cpu_seconds<=38&&r.wall_seconds>=0&&r.wall_seconds<=54,"bounded actual installation");
 const changed=[["/home/qian-qi/.config/hepta-colab/release-map.json","release-map.json"],["/home/qian-qi/.local/bin/hepta-compute","hepta-compute"]];
 need(r.atomic_replacements.length===2,"two replacements");
 for(let i=0;i<2;i++){const a=r.atomic_replacements[i],[p,n]=changed[i],v=I.pinText(cfg.files[n].content);need(a.path===p&&eq(a.before,spec.current[p])&&eq(a.after,v)&&eq(a.expected_after,v)&&a.complete_readback===true&&a.directory_fsynced===true,"whole atomic file replacement "+n);}
 const release=JSON.parse(cfg.files["release-map.json"].content),rt=JSON.parse(cfg.files["runtime-files.json"].content);
 const inventories={job:release.original_routing.job_registry.releases["private-owned-encoder-v1"].files,control:release.original_routing.control.files,compute:{...rt.files,"bootstrap_fixed.py":cfg.files["bootstrap_fixed.py"].sha256,"runtime-files.json":cfg.files["runtime-files.json"].sha256}};
 const native=new Map(pre.whole_postimages.map(x=>[x.path,pin(x)])),created=new Map(r.created_release_files.map(x=>[x.path,pin(x)])),actual=new Map(r.whole_unchanged_postimages.map(x=>[x.path,pin(x)])),wanted=new Map();
 const metadataPath=spec.preflight_root+"/staged/compute/runtime-files.json",metadataPin=I.pinText(cfg.files["runtime-files.json"].content);
 need(!native.has(metadataPath),"runtime metadata is a frozen input copy, outside preflight remembered-source table");
 native.set(metadataPath,metadataPin);
 need(created.size===r.created_release_files.length&&actual.size===r.whole_unchanged_postimages.length,"unique complete namespaces");
 const expect=(p,v)=>{need(v!==undefined&&(!wanted.has(p)||eq(wanted.get(p),v)),"consistent expected source "+p);wanted.set(p,v);};
 for(const[p,v]of Object.entries(spec.current))if(!changed.some(([z])=>z===p))expect(p,v);
 expect(spec.preflight_root+"/PREFLIGHT.py",spec.preflight_source);expect(spec.preflight_root+"/INPUT.json",inputPins.preflightInput);expect(spec.preflight_root+"/PREFLIGHT_RESULT.json",inputPins.preflightResult);expect(spec.preflight_root+"/PREFLIGHT_MANIFEST.json",inputPins.preflightManifest);
 let count=0;const groups={};for(const[g,fs]of Object.entries(inventories)){groups[g]=0;for(const[n,h]of Object.entries(fs)){const p=spec.prospective_roots[g]+"/"+n,st=spec.preflight_root+"/staged/"+g+"/"+n,v=created.get(p);need(v&&v.sha256===h&&eq(v,native.get(st)),"actual complete installed source "+p);expect(st,v);count++;groups[g]++;}}
 need(count===70&&created.size===70,"all70 installed files");
 for(const [n,sha]of [["encoder_credit_shard.py","942b2db68fa698ecd809e2251f349feabe3ab948"],["provider-preparation-component.py","f846b0a35267c69f02a65acb7b9351d9a565a394"]]){const p=spec.preflight_root+"/fixtures/"+n,c=pre.compiled.filter(x=>x.group==="fixture-source"&&x.relative===n);need(c.length===1&&c[0].git_blob===sha,"exact actual compile-only source");const v=pin(c[0]);need(!native.has(p)||eq(native.get(p),v),"compile and remembered source agree");expect(p,v);}
 for(const plan of Object.values(spec.copy_plan))for(const[n,h]of Object.entries(plan.files)){const p=plan.root+"/"+n,v=native.get(p);need(v&&v.sha256===h,"complete unchanged support");expect(p,v);}
 need(wanted.size===131&&actual.size===131,"all131 unchanged originals");for(const[p,v]of wanted)need(eq(actual.get(p),v),"complete postimage "+p);
 return{schema:"hepta.owned-encoder.actual-install-root-acceptance.v1",passed:true,checks,input_pins:inputPins,job_id:s.job_id,created_files:70,groups,whole_unchanged_originals:131,explicit_metadata_copy:{path:metadataPath,...metadataPin,provenance:"complete frozen actual preflight input"},atomic_replacements:r.atomic_replacements,normal_registration_installed:true,each_replacement_read_back_and_fsynced:true,cross_file_transaction_claimed:false,provider_calls:0,science_executed:false,old_releases_or_job_ledger_modified:false,cpu_seconds:r.cpu_seconds,wall_seconds:r.wall_seconds};
}
