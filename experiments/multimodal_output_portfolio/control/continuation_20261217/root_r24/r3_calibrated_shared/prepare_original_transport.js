async function prepareR3Transport(slotIndex){
 const I=new Function(load("standard_integrity_helper"))(),u=eval("("+load("tool_unwrap_fn")+")"),put=eval("("+load("put_text_fn")+")"),add=eval("("+load("R24_ADD_ENTRY")+")");
 const pool=slotIndex>=4,index=slotIndex%4,pre="R3_"+(pool?"POOL":"PROBE")+"_"+index,dir="r3_calibrated_shared/"+(pool?"pool":"probe")+String(index).padStart(2,"0");
 const base=pool?load(pre+"_CANDIDATE_BASE_PIN"):{bytes:3308492,sha256:"ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",git_blob:"183716f6470a63c4e51ca553ea7c915951b894da"};
 const made=eval("("+load("R26_R3_LOSSLESS_BUILDER")+")")(slotIndex,load(pre+"_MANIFEST_TEXT"),I.pinText(load(pre+"_OUTER_TEXT")),base,I),src=load("R26_R3_LOSSLESS_PACKER");
 if(I.pinText(src).git_blob!=="f00bf19a25d06bdf28f179f9f7c73c251fb99a30")throw Error("whole fixed R3 transport source");
 const req={host:"rog",executable:"/usr/bin/python3",args:["-I","-B","-c",src,made.input_pin.sha256],cwd:"/",env:{PYTHONDONTWRITEBYTECODE:"1"},cpu_quota_percent:100,memory_max_bytes:268435456,nice:15,timeout_seconds:60,idempotency_key:"ndu-r34-lossless-r3-slot"+String(slotIndex).padStart(2,"0")+"-"+made.input_pin.sha256.slice(0,24),stdin:made.input_text};
 const rt=JSON.stringify(req,null,2)+"\n";store(pre+"_LOSSLESS_INPUT_TEXT",made.input_text);store(pre+"_LOSSLESS_REQUEST",req);store(pre+"_LOSSLESS_REQUEST_TEXT",rt);
 const ip=await put(made.input_text),rp=await put(rt);add(dir+"/transport/INPUT.json",ip,"bound original complete transport inventory");add(dir+"/transport/H_REQUEST.json",rp,"read-only extraction of existing original outputs; no science");
 if(load(pre+"_LOSSLESS_LAUNCH"))return {existing:true,job:load(pre+"_LOSSLESS_LAUNCH").job.id};
 store(pre+"_LOSSLESS_DISPATCH_INTENT",{request:rp,slot:slotIndex,key:req.idempotency_key});
 const z=u(await tools.mcp__codex_apps__h_process_start(req));store(pre+"_LOSSLESS_LAUNCH",z);const lt=JSON.stringify(z,null,2)+"\n";store(pre+"_LOSSLESS_LAUNCH_TEXT",lt);const lp=await put(lt);add(dir+"/transport/H_LAUNCH.json",lp,"actual original transport H launch");
 const root="/home/qian-qi/HeptaRuntimeTasks/ndu-r34-lossless-r3-slot"+String(slotIndex).padStart(2,"0")+"-"+made.input_pin.sha256.slice(0,16);store(pre+"_LOSSLESS_ROOT",root);
 return {slot:slotIndex,job:z.job?.id,reused:z.reused,root,input:ip,request:rp,launch:lp};
}