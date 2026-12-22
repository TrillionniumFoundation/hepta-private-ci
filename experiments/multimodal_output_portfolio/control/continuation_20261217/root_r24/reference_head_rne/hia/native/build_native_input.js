function(I,C){
"use strict";
const ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1";
const SCOPE="tools/research/hia_reference_head_rne_v1";
const PINS={
 prior_input:"de8cfa2dd3ee155cbac108f1ba9273ef3cdc9132",
 bundle:"c5a8c4df472e4e08a14229b04f2ecec13e0ef585",
 core:"0b05c7c2eb272111f51ee3f93513be530f6726ec",
 caller:"af6875dea600be1a919c562677b92c1bc4840369",
 worker:"9c8c28e0fd6d55071cada1b8d78633a38986a173",
 carrier:"e6ed191ce4d2500a906c0b11afd23c82c3d0b98f",
 primitives:"1759437e02743295ccdd6d76c3bbfcf5ce03c642",
 activations:"df01808fa160ecac86967074d4e3e172da15c605",
 parameters:"fab0686c3cbfa6ce5733ceb238ff07fa9c4b1315",
 head_result:"72b7660de0c172c05fb4bf6326c55682768b3036"
};
function need(x,m){if(!x)throw Error(m);}
function build(input){
 for(const[k,sha]of Object.entries(PINS))need(typeof input[k]==="string"&&I.pinText(input[k]).git_blob===sha,"whole bound input "+k);
 const prior=JSON.parse(input.prior_input),manifest=JSON.parse(input.bundle),facts=JSON.parse(input.head_result);
 need(manifest.source_files===298&&manifest.package_files===293&&manifest.source_bytes===4543566&&manifest.packs.length===6,"complete fixed source denominator");
 const heads=facts.outputs.map(x=>({name:x.name,sigma:x.sigma,input_words:x.input_words,response_pin:x.response_pin,response_base64:x.response_base64}));
 need(heads.length===4&&heads.every(x=>x.input_words.length===16&&[-1,0,1].includes(x.sigma)),"four original head requests");
 for(const h of heads){const raw=C.decode(h.response_base64);need(raw.length===12292&&JSON.stringify(C.pin(raw,I))===JSON.stringify(h.response_pin),"full exact oracle response");}
 const head_text=JSON.stringify(heads,null,2)+"\n",files=[];
 function text(name,s){files.push({path:SCOPE+"/"+name,encoding:"utf-8",...I.pinText(s),content:s});}
 text("reference_head.core.json",input.core);text("native_calls.py",input.caller);text("build_and_call.py",input.worker);
 text("PRIMITIVES.tsv",input.primitives);text("ACTIVATIONS.tsv",input.activations);
 const parameterBytes=C.decode(input.parameters),parameterPin=C.pin(parameterBytes,I);
 need(parameterPin.git_blob==="34131d23f8d4e4f2e3279f714b51eb675f070348"&&parameterBytes.length===208896,"original actual extracted head");
 files.push({path:SCOPE+"/THETA0_IMAGE_HEAD.f32",encoding:"base64",...parameterPin,encoded_pin:I.pinText(input.parameters),content:input.parameters});
 text("HEAD_CASES.json",head_text);
 const cfg={
 schema:"hepta.hia.reference-head.native-input.v1",root:ROOT,
 profile:"hepta.head-rational-rne-binary32.hia-direct-portable.v1",
 core_delivery:"90d37a46f009b368f8a69b9597bf5d5cc8fc5b5a",
 core_functional_peer:"a965c1bd74e55dac94331a65bb02b8ad0a69eb15",
 native_call_source:PINS.caller,native_call_peer:"99d6b637dc60db2c6b09329789f9a42d0462c13f",
 official_portable_route_peer:"30d1c9ec6af7948c7d9651fee8b774a3d3c72506",
 worker_source_peer:"571816de3a4c3de32d1215c364bcdf1bb6307f01",
 reference_actual_native_delivery:"1659fc595582e78b92890b1f84abc8fd5ce7a3ea",
 source_bundle:{...I.pinText(input.bundle),content:input.bundle},
 limits:{work_seconds:180,publication_seconds:200,H_timeout_seconds:210,native_worker_wall_seconds:140,native_worker_cpu_seconds:55,child_cpu_soft:60,child_cpu_hard:61,memory_bytes:536870912,child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15},
 fixed_tools:prior.fixed_tools,formatter_uv:prior.formatter_uv,linker:"/usr/bin/ld",
 support:prior.support,files,carrier_source:I.pinText(input.carrier),
 official_foreign_buffer_exports:[["reference_head_rne",208896],["reference_primitive_rne",12]],
 expected_methods:["test_01_primitive_rows","test_02_activation_rows","test_03_complete_heads","test_04_normal_errors","test_05_foreign_abi"],
 expected_calls:{native_calls:3184,primitive_rows:2580,activation_rows:583,arithmetic_error_rows:711,head_cases:4,core_error_cases:13,abi_cases:4},
 source_staging:{parent:"/home/qian-qi/HeptaRuntimeTasks",parts:manifest.packs.map(({normal_fullfetch,...r})=>r),owner_controlled_regular_files:true,source_only_no_parameters:true,create_only:true,execution:false},
 fixed_original_theta:prior.fixed_original_theta,
 science_scope:{head_only:true,full_model_calls:0,training_calls:0,package_installs:0,old_MKL_uniform_bridge_closed:false,installed_MCP_owner_qualified:false,official_VM_step_quota_qualification:false,backend_refinement_proved:false,shared_theta_quality_or_NDU_training_claim:false},
 protocol:"Fresh isolated portable compiler source. Every present HEPTA_HIA_* key is refused, including empty values. No selector/default/source guard is modified. Official verify and emit precede re-emission/linkage with explicit deadline/PDEATH. The unchanged sealed native caller runs five methods and returns four full responses. Test then actual just fmt, whole postimages/diffs, no post-format retest. Any format change needs separate complete review. Default formatter excludes research Python and has no HIA Core formatter."
 };
 const input_text=JSON.stringify(cfg)+"\n",input_pin=I.pinText(input_text);need(input_pin.bytes<=1048576,"H stdin bound");
 const request={host:"rog",executable:"/usr/bin/python3",args:["-I","-S","-B","-c",input.carrier,input_pin.sha256],cwd:"/",stdin:input_text,cpu_quota_percent:100,memory_max_bytes:536870912,nice:15,timeout_seconds:210,idempotency_key:"ndu-hia-reference-head-native-v1-"+input_pin.sha256.slice(0,20)};
 return{input:cfg,input_text,input_pin,request,request_text:JSON.stringify(request)+"\n",head_cases_text:head_text,head_cases_pin:I.pinText(head_text),source_pack_pins:manifest.packs};
}
function staging(index,pack_text,bundle_text){
 need(I.pinText(bundle_text).git_blob===PINS.bundle,"fixed bundle");
 const m=JSON.parse(bundle_text);need(Number.isInteger(index)&&index>=0&&index<6,"fixed part index");
 const row=m.packs[index],p=I.pinText(pack_text);
 need(p.git_blob===row.git_blob&&p.bytes===row.bytes&&p.sha256===row.sha256&&p.bytes<=900000,"whole source-only part");
 const base64=C.encode(I.utf8(pack_text)).replace(/\n$/,"");
 need(C.decode(base64).length===p.bytes,"exact staging extent");
 return{host:"rog",path:"/home/qian-qi/HeptaRuntimeTasks/"+row.name,expected_version:"absent",data_base64:base64};
}
return{PINS,build,staging};
}