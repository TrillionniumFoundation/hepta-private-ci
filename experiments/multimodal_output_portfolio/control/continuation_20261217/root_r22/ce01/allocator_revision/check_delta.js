function checkCe01V4Delta(previous,current,pinText){
 let checks=0;const need=(c,m)=>{checks++;if(!c)throw Error(m);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const a=JSON.parse(previous.input),b=JSON.parse(current.input),oldRoot=a.root,newRoot=b.root;
 const keys=Object.keys(a).filter(k=>!["root","worker","carrier_source"].includes(k));
 for(const k of keys)need(same(a[k],b[k]),"unchanged original input field "+k);
 need(Object.keys(b).length===Object.keys(a).length+3,"exact three new allocator fields");
 need(current.worker.replaceAll(newRoot,oldRoot)===previous.worker,"worker root only");
 need(current.carrier.split(current.parser).length===2,"whole exact parser inline");
 need(pinText(current.parser).git_blob==="0a5fc28b1db8a9a2e6c138f3f0912f0710747dc1","final parser v3");
 need(pinText(current.fixtures).git_blob==="c74d1dee2189ed04891674e6187d4e0cc3263f49","final35 fixtures");
 need(b.allocator_parser.content===current.parser&&b.allocator_fixtures.content===current.fixtures,"whole pinned allocator inputs");
 let s=current.carrier.replaceAll(newRoot,oldRoot);
 s=s.replace('COMPILER_MALLOC_CONF = "abort_conf:true,confirm_conf:true,narenas:1,retain:false"\n',"");
 const g0=s.indexOf('need(cfg["compiler_allocator"] == '),g1=s.indexOf('need(not ROOT.exists()',g0);
 need(g0>=0&&g1>g0,"one fixed allocator gate");s=s.slice(0,g0)+s.slice(g1);
 const f0=s.indexOf("def compiler_environment():\n"),f1=s.indexOf("def compile_rust(arm, suite):",f0);
 need(f0>=0&&f1>f0,"allocator helper section");s=s.slice(0,f0)+s.slice(f1);
 s=s.replace('    label = "compile_" + arm + "_" + suite["name"]\n    rc, out, err = capture(label, argv, ROOT / arm, 30, compiler_environment())\n    record_compiler_configuration(label, err)\n','    rc, out, err = capture("compile_" + arm + "_" + suite["name"], argv, ROOT / arm, 30)\n');
 s=s.replace('        compiler = path == str(RUST_BIN / "rustc")\n        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10,\n                              compiler_environment() if compiler else None)\n        if compiler:\n            record_compiler_configuration("tool_version_" + str(i), err)\n','        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10)\n');
 const c0=s.indexOf('    expected_confirmations = ['),c1=s.indexOf('    positives = ',c0);
 need(c0>=0&&c1>c0,"five compiler confirmation gate");s=s.slice(0,c0)+s.slice(c1);
 const i0=previous.carrier.indexOf("    original_argv = sys.orig_argv\n"),i1=previous.carrier.indexOf('    worker = cfg["worker"]',i0),identity=previous.carrier.slice(i0,i1);
 need(s.split(identity+"    qualify_allocator_parser(actual_carrier)\n").length===2,"same self identity check moved before fixture qualification");
 s=s.replace(identity+"    qualify_allocator_parser(actual_carrier)\n","").replace('    worker = cfg["worker"]',identity+'    worker = cfg["worker"]');
 need(s===previous.carrier,"full v4 carrier inverse reproduces v3 exactly");
 const extra=Object.fromEntries(["compiler_allocator","allocator_parser","allocator_fixtures"].map(k=>[k,b[k]]));
 const tail=Object.entries(extra).map(([k,v])=>'  '+JSON.stringify(k)+": "+JSON.stringify(v,null,2).replaceAll("\n","\n  ")).join(",\n");
 need(current.input.endsWith(",\n"+tail+"\n}\n"),"only appended allocator metadata");
 let raw=current.input.slice(0,-(",\n"+tail+"\n}\n").length)+"\n}\n";
 raw=raw.replaceAll(newRoot,oldRoot).replace(b.worker.sha256,a.worker.sha256).replace(b.worker.git_blob,a.worker.git_blob);
 raw=raw.replace('  "carrier_source": '+JSON.stringify(b.carrier_source,null,2).replaceAll("\n","\n  "),'  "carrier_source": '+JSON.stringify(a.carrier_source,null,2).replaceAll("\n","\n  "));
 need(raw===previous.input,"whole raw input inverse preserves old integer tokens and source bytes");
 for(const[k,v]of Object.entries(previous.request))if(!["args","stdin","idempotency_key"].includes(k))need(same(v,current.request[k]),"same request resource/environment "+k);
 need(current.request.stdin===current.input&&current.request.args[3]===current.carrier&&current.request.args[4]===pinText(current.input).sha256,"exact request bytes");
 need(current.request.idempotency_key==="ndu-r21-ce01-native-v4-"+pinText(current.carrier).sha256.slice(0,12)+"-"+pinText(current.input).sha256.slice(0,12),"fresh stable key");
 const wanted="abort_conf:true,confirm_conf:true,narenas:1,retain:false";
 need(b.compiler_allocator.value===wanted&&b.compiler_allocator.environment_name==="MALLOC_CONF","fixed environment literal");
 need(current.carrier.includes('    environment = dict(os.environ)\n    environment.pop("_RJEM_MALLOC_CONF", None)\n    environment["MALLOC_CONF"] = COMPILER_MALLOC_CONF\n    return environment'),"copy and remove alternate compiler env only");
 need(current.carrier.split("compiler_environment()").length===4,"factory declaration plus only version and compile call sites");
 const fixture=JSON.parse(current.fixtures);
 need(fixture.case_count===35&&fixture.cases.length===35&&fixture.positive_count===4&&fixture.negative_count===31,"35 separate allocator fixtures");
 need(current.carrier.includes('except ValueError as error:')&&current.carrier.includes('case["expected_pass"] is False')&&current.carrier.includes('case["expected_pass"] is True'),"typed positive/negative fixture admission");
 need(current.carrier.includes('"source_records": 5 * case["expected_blocks"]')&&current.carrier.includes('"compiler_success_or_memory_fit_inferred": False'),"complete positive fixture summary");
 need(current.carrier.includes('"CE_methods_counted": 0')&&current.carrier.includes('(accepted, rejected) == (4, 31)'),"fixture checks are not CE methods");
 need(current.carrier.indexOf('    qualify_allocator_parser(actual_carrier)\n')<current.carrier.indexOf('    for i, path in enumerate(list(cfg["fixed_tools"]) + additional):'),"real parser fixture gate before first compiler");
 need(current.carrier.includes('{"label": label, "stderr": {"path": label + ".stderr", **pin(stderr)}, **record}'),"raw stderr bound to parsed confirmation");
 need(current.carrier.includes('and len(expected_confirmations) == 5')&&current.carrier.includes('record_compiler_configuration(label, err)\n    need(rc == 0'),"every compiler config and real exit gate");
 const shifts=[...current.input.matchAll(/"shifts":\s*\[([^\]]*)\]/g)];
 need(shifts.length===1,"one raw shifts array");
 need(shifts[0][1].split(",").map(s=>BigInt(s.trim())).join(",")==="1073741824,18014398509481984,36028797018963968,-36028797018963968","exact four integer shifts");
 return{schema:"hepta.R21.CE01.native-v4-delta-check.v1",checks,whole_carrier_inverse_exact:true,whole_raw_input_inverse_exact:true,
  all_original_source_test_resource_fields_identical:true,final_parser_v3_bound:true,allocator_fixture_cases:35,
  allocator_fixture_positive:4,allocator_fixture_negative:31,actual_compiler_confirmations_required:5,
  old_positive_CE_methods:4,old_negative_CE_methods:6,after_CE_methods:10,
  H_request_dispatched:false,native_executions:0,Python_compile_executed:false,scope:"Source and byte-exact delta checks only."};
}

