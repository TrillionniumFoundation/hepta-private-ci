function checkR2LosslessSource(x,I){
"use strict";
const checks=[],need=(v,m)=>{if(!v)throw Error(m);checks.push(m);};
const delta=JSON.parse(x.delta),same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
for(const key of["packer","restore","builder"]){
need(I.pinText(x["old_"+key]).git_blob===delta.before[key]&&
I.pinText(x[key]).git_blob===delta.after[key].git_blob,"whole pinned "+key);
let s=x["old_"+key];
for(const e of delta.edits[key]){need(s.split(e.before).length-1===e.count,"all expected forward occurrences "+key);s=e.all?s.split(e.before).join(e.after):s.replace(e.before,e.after);}
need(s===x[key],"whole forward "+key);
for(const e of delta.edits[key].slice().reverse()){need(s.split(e.after).length-1===e.count,"all expected inverse occurrences "+key);s=e.all?s.split(e.after).join(e.before):s.replace(e.after,e.before);}
need(s===x["old_"+key],"whole inverse "+key);
}
need(I.pinText(x.decoder).git_blob==="1f7fd883c99822917f67fd5785273376147ba699","same previously actual qualified full linear-base64 DEFLATE/Adler decoder");
function pydef(s,n){const lines=s.split("\n"),i=lines.findIndex(x=>x.startsWith("def "+n+"("));need(i>=0,"real helper "+n);let j=i+1;while(j<lines.length&&(lines[j]===""||/^[ \t]/.test(lines[j])))j++;return lines.slice(i,j).join("\n");}
for(const n of["pin","read","write"])need(pydef(x.packer,n)===pydef(x.old_packer,n),"unchanged whole original "+n);
for(const t of['len(frame)<=16777216','zlib.compress(frame,9)','zlib.decompress(packed)==frame',
'encoded[j:j+60000]','s.st_size==expected["bytes"]<=4194304','sys.stdin.buffer.read(32769)',
'assert read(root/"inputs"/"CURRENT.f32",c["base"])==base'])need(x.packer.includes(t)&&x.old_packer.includes(t),"unchanged limit/readback "+t);
const build=eval("("+x.builder+")"),restore=eval("("+x.restore+")");need(typeof restore==="function","valid JS restore syntax");
const roots=[],rows=[],outer=I.pinText("{}\n"),base={bytes:3308492,sha256:"0".repeat(64),git_blob:"0".repeat(40)};
for(let i=0;i<24;i++){
const j=i%12,f=i<12?Math.floor(j/6):1-Math.floor(j/6),p=Math.floor(j/2)%3,a=j%2;
const phase=i<12?"probe_train":"pool_train",root="/home/qian-qi/HeptaRuntimeTasks/"+(i<12?"ndu-r2-probe-v1-":"ndu-r2-pool-v1-")+String(j).padStart(2,"0");
const m={schema:"hepta-r2-rog-phase-output-manifest-v1",phase,owning_task:root.split("/").at(-1),
allocation_family:["adaptive_vertex","simultaneous_dyadic16"][f],result:outer,files:[]};
const mt=JSON.stringify(m),got=build(i,mt,outer,base,I);
need(got.root===root&&got.phase===phase&&same(got.indices,{family:f,price:p,arm:a,probe_id:j}),"fixed probe/counterfamily mapping "+i);
need(!roots.includes(root)&&got.source_file_count===2,"unique bounded structural frame "+i);roots.push(root);rows.push({slot_index:i,...got.indices,phase,root});
if(i===0)for(const[name,change]of[["wrong family",m=>{m.allocation_family="simultaneous_dyadic16";}],["wrong phase",m=>{m.phase="pool_train";}],
["wrong task",m=>{m.owning_task+="-wrong";}],["path escape",m=>{m.files=[{path:"../escape",...outer}];}]]){
const bad=JSON.parse(mt);change(bad);let rejected=false;try{build(i,JSON.stringify(bad),outer,base,I);}catch(_){rejected=true;}
need(rejected,"explicit synthetic metadata rejection "+name);
}
}
for(const i of[-1,24,0.5]){let rejected=false;try{build(i,"{}",outer,base,I);}catch(_){rejected=true;}need(rejected,"finite index rejection "+i);}
return{schema:"hepta.r2.lossless-source-check.v1",passed:true,checks:checks.length,check_names:checks,
input_pins:Object.fromEntries(Object.entries(x).map(([k,v])=>[k,I.pinText(v)])),routes:rows,
all24_roots_unique:true,all_complete_source_deltas_bidirectional:true,
original_raw_read_hash_byteplanes_zlib_chunk_algorithms_unchanged:true,
synthetic_mapping_only:true,actual_R2_bytes_replayed:false,native_python_runs:0,model_runs:0,H_calls:0,refs_changed:0};
}
