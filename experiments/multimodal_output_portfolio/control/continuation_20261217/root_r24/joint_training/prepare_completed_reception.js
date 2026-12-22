async function prepareJ1CompletedReception(index) {
 const I=new Function(load("standard_integrity_helper"))(),B=new Function(load("binary_codec_helper"))();
 const u=eval("("+load("tool_unwrap_fn")+")"),put=eval("("+load("put_text_fn")+")"),add=eval("("+load("R24_ADD_ENTRY")+")");
 if(!Number.isInteger(index)||index<0||index>=24)throw Error("registered slot index");
 const key="J1_STEP"+index,pre="joint_training/step"+String(index).padStart(2,"0");
 if(load(key+"_LOSSLESS_LAUNCH"))return {index,already_prepared:true,pack_job:load(key+"_LOSSLESS_LAUNCH").job.id};
 const rt=load(key+"_REQUEST_TEXT"),req=JSON.parse(rt),cfg=JSON.parse(req.stdin),launch=load(key+"_LAUNCH")??JSON.parse(load(key+"_LAUNCH_TEXT"));
 const job=launch.job.id;if(typeof job!=="string")throw Error("original known native job");
 const results=await Promise.allSettled([
  tools.mcp__codex_apps__h_process_status({host:req.host,job_id:job}),
  tools.mcp__codex_apps__h_process_read({host:req.host,job_id:job,limit:16384,stdout_offset:0,stderr_offset:0})
 ]);
 for(const x of results)if(x.status!=="fulfilled")throw x.reason;
 const status=u(results[0].value),output=u(results[1].value);
 if(!status.output_complete||!status.terminal_publication_confirmed)return {index,terminal:false,state:status.state};
 if(status.state!=="succeeded"||status.exit_code!==0||status.timed_out||status.cancelled)throw Error("native unsuccessful: preserve and inspect actual outcome separately");
 if(status.job_id!==job||output.job_id!==job)throw Error("native job binding");
 for(const[k,obj]of [["STATUS",status],["OUTPUT",output]]) {
  const textValue=JSON.stringify(obj)+"\n",p=await put(textValue);
  store(key+"_"+k,obj);store(key+"_"+k+"_TEXT",textValue);store(key+"_"+k+"_PIN",p);
  add(pre+"/H_"+k+".json",p,"original actual terminal "+k.toLowerCase());
 }
 const reads=await Promise.allSettled([
  tools.mcp__codex_apps__h_read_multiple_files({host:req.host,paths:["ROG_MANIFEST.json","source/ROG_OUTER.py","inputs/J1_REQUEST.json"].map(p=>cfg.root+"/"+p),max_file_bytes:65536,max_response_bytes:180000}),
  tools.mcp__codex_apps__h_file_info({host:req.host,path:cfg.root+"/source/ENVELOPE.json"})
 ]);
 for(const x of reads)if(x.status!=="fulfilled")throw x.reason;
 const files=u(reads[0].value),info=u(reads[1].value);
 store(key+"_SOURCE_NATIVE_READ",files);store(key+"_CFG_NATIVE_INFO",info);
 const mfFile=files.files.find(f=>f.path===cfg.root+"/ROG_MANIFEST.json");
 const mfText=mfFile.content??mfFile.text,mf=JSON.parse(mfText),hf=JSON.parse(output.stdout.text);
 if(I.pinText(mfText).git_blob!==hf.manifest.git_blob||I.pinText(mfText).sha256!==hf.manifest.sha256)throw Error("whole original manifest");
 store(key+"_MANIFEST_TEXT",mfText);
 const made=eval("("+load("J1_FORMATTER_STEP_V2_TEXT")+")")(load("J1_STEP0_REQUEST_TEXT"),load("J1_CLOSED_RECORDS"),I);
 if(made.index!==index||made.nativeRequestText!==rt)throw Error("independent chronological request");
 const q=JSON.parse(made.scienceText),base=B.pinBytes(B.b64decode(load("binary_base64_"+q.current_sha256)));
 if(base.sha256!==q.current_sha256)throw Error("entire original input checkpoint");
 const pc={schema:"hepta.lossless-j1-reception.v1",slot_index:index,root:cfg.root,base,
  files:[...mf.files,hf.result,{path:"ROG_MANIFEST.json",...I.pinText(mfText)}]};
 const pt=JSON.stringify(pc)+"\n",pp=I.pinText(pt);
 const pack={...load("J1_STEP4_LOSSLESS_REQUEST"),args:["-I","-B","-c",load("R24_LOSSLESS_PACK_SOURCE_TEXT"),pp.sha256],
  idempotency_key:"ndu-j1-lossless-originals-v1-"+pp.sha256.slice(0,24),stdin:pt};
 store(key+"_LOSSLESS_REQUEST",pack);store(key+"_LOSSLESS_CFG_TEXT",pt);
 add(pre+"/lossless/H_REQUEST.json",await put(JSON.stringify(pack,null,2)+"\n"),"read-only unchanged original transport");
 const pl=u(await tools.mcp__codex_apps__h_process_start(pack)),plt=JSON.stringify(pl,null,2)+"\n",plp=await put(plt);
 store(key+"_LOSSLESS_LAUNCH",pl);store(key+"_LOSSLESS_LAUNCH_TEXT",plt);
 add(pre+"/lossless/H_LAUNCH.json",plp,"original lossless transport launch");
 return {index,terminal:true,native_job:job,pack_job:pl.job.id,pack_reused:pl.reused,pack_launch:plp};
}