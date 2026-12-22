function buildPrivate600NativePreflight(input,I){
"use strict";
const expectedSource={"bytes":48914,"sha256":"e8aee81cec55876ce1c1bb44c11a7f5b0ae6a614bd0424bea6703e46cdcdfa39","git_blob":"6b0c2ad09672597c8d361ae12f7b584975eb7ce9"},expectedFiles={"colab_private_cpu600.py":{"bytes":16064,"sha256":"1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9","git_blob":"7dfc46383a95cda29484389d8e92272595398c69"},"resource_profiles.py":{"bytes":12155,"sha256":"260d32198055cbb2b20e4385ac0635f873f26ba9e6dad179fd08d42009da95d7","git_blob":"ffddacc3c9ca48ce982ebc6059a4cf551359e311"},"hepta_colab.py":{"bytes":62367,"sha256":"9a6570cbcf6cc08649dd1175fce23194b06b7b00133bd8331d24a36a6cdcce13","git_blob":"ab4c8d3219a35a15493a99a5d866c4d3fe21c2c5"},"remote_runner.py":{"bytes":21044,"sha256":"74f7fe3111b14888c2f1852339f15a3d9c17387b0408768c00f419183d104d31","git_blob":"00af5d78467b0a60d51bafe37b9934b4ec4ec067"},"hepta_compute_base.py":{"bytes":127376,"sha256":"7f2ddb545dacf0c211511cbd553365f26639e6199618c820f2d11c7e3c601714","git_blob":"51753df1f3875d71cb0c0e3131a5a3cfe4c44410"},"hepta_compute_adoption.py":{"bytes":26461,"sha256":"a8c5a34906328f44892d64586cded8cb23cb20a8127aaef9f059480028cf656e","git_blob":"2dbf1fff11e7c96af897fb0b32f7bf6795562c98"},"stage_registered_runner.py":{"bytes":10454,"sha256":"fbc35e4b87dde81138a14c8a41aa5abe4bb0f3cd34b68d311068712e81a8b90e","git_blob":"bda8471747589862943f091f496daa843aed7abc"},"bootstrap_fixed.py":{"bytes":4482,"sha256":"bad9e522f5c673f2d7f6047eaa2babad0d48a1a58c9ac69b9bd98c1ded9b70df","git_blob":"f1248ea23f6cedd1b21d4fb225121b4233be289e"},"hepta-compute":{"bytes":462,"sha256":"56ef99360c73f0e39eebdf143d414e6786a91847c5bdd9f879b1a4d354a8fdbe","git_blob":"a99929340205fc0c90adac1680767f61beb7bd65"},"release-map.json":{"bytes":34134,"sha256":"bfd42137c3096ace084c8711557993472ac0b0b77331e9d4eb6d73424a12cd5d","git_blob":"334749ac348c312e36baf3d473aa662d477a7bc9"},"runtime-files.json":{"bytes":2249,"sha256":"47163bb9e23d723a5a850d52630685776e142fcd6e607cbe9d93bed2c553f645","git_blob":"15c468f556ddcf962797b76bce1811a20b198421"}};
if(JSON.stringify(I.pinText(input.source))!==JSON.stringify(expectedSource))throw Error("complete native preflight source");
if(JSON.stringify(Object.keys(input.files).sort())!==JSON.stringify(Object.keys(expectedFiles).sort()))throw Error("complete prospective native sources");
const files={};for(const[name,p]of Object.entries(expectedFiles)){
 const content=input.files[name];if(JSON.stringify(I.pinText(content))!==JSON.stringify(p))throw Error("whole native source "+name);
 files[name]={content,...p};
}
const config={schema:"hepta.private600.native-preflight.v1",source:expectedSource,files};
const stdin=JSON.stringify(config)+"\n",c=I.pinText(stdin);
if(c.bytes>524288)throw Error("bounded full native preflight input");
const request={args:["-I","-B","-c",input.source,c.sha256],cpu_quota_percent:100,cwd:"/",
 env:{PYTHONDONTWRITEBYTECODE:"1",BLIS_NUM_THREADS:"1",MKL_NUM_THREADS:"1",NUMEXPR_NUM_THREADS:"1",OMP_NUM_THREADS:"1",OPENBLAS_NUM_THREADS:"1",VECLIB_MAXIMUM_THREADS:"1",CUDA_VISIBLE_DEVICES:""},
 executable:"/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python",
 host:"rog",idempotency_key:"ndu-private600-native-preflight-v1-"+c.sha256.slice(0,24),
 memory_max_bytes:536870912,nice:15,stdin,timeout_seconds:90};
return {schema:"hepta.private600.native-preflight-packet.v1",config_text:stdin,config_pin:c,
 request_text:JSON.stringify(request,null,2)+"\n",request_pin:I.pinText(JSON.stringify(request,null,2)+"\n"),
 source:expectedSource,new_sources:expectedFiles,
 actual_execution:false,normal_configuration_changed:false,prospective_directories_created:false,
 native_scope:"Compile all three directory copies and execute actual router/parser/profile/ledger/ownership functions on isolated explicit fixtures. Full current preimages and original support files must match before any work.",
 input_budget:524288,process_limits:{CPU:[40,41],AS:536870912,FSIZE:4194304,NOFILE:64,CORE:0,work_cpu:34,work_wall:48,publish_cpu:38,publish_wall:54},
 output_files:["PREFLIGHT_RESULT.json","PREFLIGHT_MANIFEST.json"],
 root:"/home/qian-qi/HeptaRuntimeTasks/ndu-private600-native-preflight-v1"};
}