function reviewCe01LinkerDelta(oldInputRaw,newInputRaw,oldCarrier,newCarrier,oldWorker,newWorker,oldRequest,newRequest,failure,manifest,stderr,help,I){
 const checks=[];const ck=(name,ok,detail)=>checks.push({name,passed:!!ok,...(detail===undefined?{}:{detail})});
 function canon(x){if(Array.isArray(x))return x.map(canon);if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])]));return x;}const eq=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
 const oldRoot="/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v1",newRoot="/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v2";
 const flag='            "-C", "link-arg=-Wl,--threads=1",\n';
 ck("old reviewed carrier identity",I.pinText(oldCarrier).git_blob==="4d1cab1884aece10498d2c1fede0ff04c5b378f9");
 ck("old reviewed worker identity",I.pinText(oldWorker).git_blob==="4372f33e778329a3506c2b81866fad0d211f7ad1");
 ck("single added linker flag line",newCarrier.split(flag).length===2&&!oldCarrier.includes("link-arg=-Wl,--threads=1"));
 ck("carrier root changed exactly once",newCarrier.split(newRoot).length===2&&!newCarrier.includes(oldRoot));
 ck("carrier full inverse is old source",newCarrier.replace(flag,"").replace(newRoot,oldRoot)===oldCarrier);
 ck("worker full inverse is old source",newWorker.split(newRoot).length===2&&!newWorker.includes(oldRoot)&&newWorker.replace(newRoot,oldRoot)===oldWorker);
 const n=JSON.parse(newInputRaw),o=JSON.parse(oldInputRaw),cp=I.pinText(newCarrier),wp=I.pinText(newWorker);
 ck("new embedded worker exact",n.worker.content===newWorker&&["bytes","sha256","git_blob"].every(k=>n.worker[k]===wp[k]));
 ck("new carrier pin exact",["bytes","sha256","git_blob"].every(k=>n.carrier_source[k]===cp[k]));
 ck("new native root exact",n.root===newRoot);
 let inv=newInputRaw;ck("raw input two root occurrences",inv.split(newRoot).length===3);inv=inv.split(newRoot).join(oldRoot);
 for(const [next,previous] of [[wp.sha256,I.pinText(oldWorker).sha256],[wp.git_blob,I.pinText(oldWorker).git_blob],[cp.sha256,I.pinText(oldCarrier).sha256],[cp.git_blob,I.pinText(oldCarrier).git_blob]]){
   ck("single input identity replacement "+next,inv.split(next).length===2);inv=inv.replace(next,previous);
 }
 const nextSize='"bytes": '+cp.bytes+',',previousSize='"bytes": '+I.pinText(oldCarrier).bytes+',';
 ck("single carrier byte count replacement",inv.split(nextSize).length===2);inv=inv.replace(nextSize,previousSize);
 ck("entire raw input inverse reproduces reviewed v2",inv===oldInputRaw);
 for(const key of Object.keys(o).filter(x=>!["root","worker","carrier_source"].includes(x)))ck("unchanged exact input field "+key,eq(n[key],o[key]));
 const match=/"shifts"\s*:\s*\[([^\]]*)\]\s*\}\s*$/.exec(newInputRaw),tokens=match?match[1].split(",").map(x=>x.trim()):[];
 const exact=[1n<<30n,1n<<54n,1n<<55n,-(1n<<55n)];
 ck("exact raw integer shifts preserved",tokens.length===4&&tokens.every((x,i)=>/^-?\d+$/.test(x)&&BigInt(x)===exact[i]),tokens);
 ck("request raw stdin preserved",newRequest.stdin===newInputRaw);
 ck("exact v3 interpreter args",eq(newRequest.args,["-I","-B","-c",newCarrier,I.pinText(newInputRaw).sha256]));
 ck("unique v3 request identity",newRequest.idempotency_key==="ndu-r21-ce01-native-v3-dd1abd1f298c-a29158fc2371"&&newRequest.idempotency_key!==oldRequest.idempotency_key);
 for(const key of Object.keys(oldRequest).filter(x=>!["args","stdin","idempotency_key"].includes(x)))ck("unchanged request field "+key,eq(oldRequest[key],newRequest[key]));
 ck("no unexpected request fields",eq(Object.keys(newRequest).sort(),Object.keys(oldRequest).sort()));
 ck("failure exact v2 input and actual gate evidence",failure.input.sha256===I.pinText(oldInputRaw).sha256&&failure.input.bytes===I.pinText(oldInputRaw).bytes&&failure.exit_code===1&&failure.product_gate_complete===false&&failure.old4_confirmed===false&&failure.old6_semantic_confirmed===false&&failure.after10_confirmed===false&&failure.formatted_equal_tested===false);
 ck("failed at first Rust compilation",failure.commands.at(-1).label==="compile_control_data"&&failure.commands.at(-1).returncode===1&&failure.error.message==="actual Rust test crate compile");
 ck("no semantic test or fmt launched",failure.commands.every(x=>!x.label.startsWith("rust_")&&!x.label.startsWith("python_")&&x.label!=="required_fmt"));
 ck("failed child not timed out or truncated",failure.commands.every(x=>x.timed_out===false&&x.output_limit_exceeded===false&&x.issue===null));
 ck("compiler stderr bound to actual command",failure.commands.at(-1).stderr.git_blob===I.pinText(stderr).git_blob);
 ck("actual failure reached observed lld",stderr.includes('"-fuse-ld=lld"')&&stderr.includes("std::system_error")&&stderr.includes("Resource temporarily unavailable")&&stderr.includes("ld terminated with signal 6"));
 ck("failed manifest retained114 originals",manifest.files.length===114&&manifest.output_total_bytes===1134996&&manifest.product_gate_complete===false);
 ck("actual complete linker help supports bounded flag",help.includes("--threads=<value>")&&help.includes("'1' disables multi-threading")&&help.includes("By default all available hardware threads are used"));
 ck("linker help identity",I.pinText(help).git_blob==="6c0f263b6ffa46c5208a8d00da4f40c8e0ed06a8"&&I.pinText(help).bytes===28894);
 ck("resource ceilings retained",eq(n.limits,o.limits)&&!newCarrier.includes("RLIMIT_NPROC"));
 ck("4 source functions and4 tests identical",eq(n.payloads,o.payloads)&&n.payloads.length===8);
 return {schema:"hepta.R21.CE01.native-linker-delta-independent-checks.v1",mode:"source delta and complete supplied failure/help originals; no execution by reviewer",passed:checks.every(x=>x.passed),checks:checks.length,failed:checks.filter(x=>!x.passed),rows:checks,normalized_source_delta:{added:3,removed:2},raw_shift_tokens:tokens,new_root:newRoot,actual_tests_or_fmt_before_fix:0,source_tests_and_resource_envelope_unchanged:true};
}
