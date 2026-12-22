function checkPrivate600NativePreflightPacket(input,I){
"use strict";
const expected={"source":{"bytes":48914,"sha256":"e8aee81cec55876ce1c1bb44c11a7f5b0ae6a614bd0424bea6703e46cdcdfa39","git_blob":"6b0c2ad09672597c8d361ae12f7b584975eb7ce9"},"builder":{"bytes":4232,"sha256":"ad3c4bdb422cc36dbec3b1eb016e4ae26fa3a5ec76ed216ae646a58c18b187ad","git_blob":"8d29fc11a07b1b1789068b35359abc3b4ea99167"},"config":{"bytes":333842,"sha256":"8151ab881ed3e933b4f648becddc7eec40d8c87e7096ff8d33ef6f95973cb7d6","git_blob":"bfd4619db3d30ad2bfa12f371aea0cfb84b3654f"},"request":{"bytes":409876,"sha256":"666070f99940ad32aa848e26630499711fd8f776bc7efa11a112db1981f47364","git_blob":"8eebf5a086aa4edbc655e970f0670663c3ad1ea2"}};
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m);};
for(const[k,p]of Object.entries(expected))need(JSON.stringify(I.pinText(input[k]))===JSON.stringify(p),"whole "+k);
const cfg=JSON.parse(input.config),req=JSON.parse(input.request),body=Object.fromEntries(Object.entries(cfg.files).map(([k,v])=>[k,v.content]));
const built=eval("("+input.builder+")")({source:input.source,files:body},I);
need(built.config_text===input.config,"whole native envelope rebuild");
need(built.request_text===input.request,"whole native H request rebuild");
need(I.pinText(input.config).bytes<=524288&&req.stdin===input.config,"complete bounded stdin");
need(req.host==="rog"&&req.cwd==="/"&&req.executable==="/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python","real configured interpreter path");
need(req.args.length===5&&req.args[0]==="-I"&&req.args[1]==="-B"&&req.args[2]==="-c"&&req.args[3]===input.source&&req.args[4]===expected.config.sha256,"whole -I -B source entry");
need(req.timeout_seconds===90&&req.cpu_quota_percent===100&&req.memory_max_bytes===536870912&&req.nice===15,"finite separate native preflight H budget");
need(req.idempotency_key==="ndu-private600-native-preflight-v1-"+expected.config.sha256.slice(0,24),"one immutable preflight identity");
const match=input.source.match(/^SPEC = json.loads\((.+)\)$/m);need(!!match,"closed source fixture specification");
const spec=JSON.parse(JSON.parse(match[1]));
need(spec.schema===cfg.schema&&spec.root===built.root,"fixed fresh native root");
need(JSON.stringify(Object.keys(spec.new_files).sort())===JSON.stringify(Object.keys(cfg.files).sort()),"all prospective source identities");
for(const[k,p]of Object.entries(spec.new_files))need(JSON.stringify(I.pinText(cfg.files[k].content))===JSON.stringify(p),"whole prospective "+k);
need(Object.keys(spec.current).length===6&&Object.keys(spec.copy_plan).join(",")==="job,control,compute","full current beforeimages and three closed copy sets");
need(Object.values(spec.copy_plan).reduce((s,v)=>s+Object.keys(v.files).length,0)===51,"all51 unchanged support copy declarations");
const prospective=JSON.parse(cfg.files["release-map.json"].content);
need(spec.prospective_roots.job===prospective.original_routing.job_registry.releases["private-cpu600-encoder-v1"].directory&&spec.prospective_roots.control===prospective.original_routing.control.directory,"same prospective registration roots");
for(const name of ["old_router.plan","router.plan","adapter.Profile","ledger.submit","ledger.claim","ledger.problem","owner_router.require_colab_ownership","dispatcher._routing_envelope","dispatcher._verify_release","private600.child_bootstrap","base.parser().parse_args","adoption.parser().parse_args"])
 need(input.source.includes(name),"actual Python functional call "+name);
need(input.source.includes('compile(bootstrap, "<new-private600-generated-child>"')&&input.source.includes('compile(old_bootstrap, "<unchanged-private60-generated-child>"'),"both generated child bootstraps compiled");
need(input.source.includes('sys.addaudithook(deny_external)')&&input.source.includes('"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"')&&input.source.includes('"/.local/state/hepta-"'),"external/provider and production-state guard");
need(input.source.includes('CREATED = False')&&input.source.includes('if not CREATED:')&&input.source.includes('checks=len(CHECKS), check_names=list(CHECKS)'),"fresh own root and frozen actual check list");
need(input.source.includes('normal_registration_changed": False')&&input.source.includes('actual_cloud_execution": False')&&input.source.includes('actual_cloud_observation": False'),"native fixture scope not real registration or cloud");
need(built.actual_execution===false&&built.normal_configuration_changed===false,"packet contains no native success claim");
return {schema:"hepta.private600.native-preflight-packet-check.v1",passed:true,checks,input_pins:expected,
 full_sources:spec.new_files,unchanged_support_files:51,current_preimages:spec.current,
 request:expected.request,config:expected.config,source:expected.source,
 native_compilation_not_yet_executed:true,functional_fixtures_not_yet_executed:true,live_registration_changed:false};
}