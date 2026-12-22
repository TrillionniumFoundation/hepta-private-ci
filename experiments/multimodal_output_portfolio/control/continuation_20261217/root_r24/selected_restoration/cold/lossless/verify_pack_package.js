function verifyJ2ColdLosslessPackage(input,I){
"use strict";let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
need(I.pinText(input.base).git_blob==="1d303f281e39efed7dd2c6b2708016008612d58a","accepted original lossless packer");
need(I.pinText(input.source).git_blob==="2f7cdd1fb5f9225a9737f1a9dc2f7ca2e04795fd","frozen cold packer");
need(I.pinText(input.builder).git_blob==="e533e3e2718d82632077827cb1a6f69a7dde80d8","frozen deterministic constructor");
let restored=input.source;for(const d of [...input.deltas].reverse()){
 need(restored.split(d.new).length===2,"unique reversible source delta");restored=restored.replace(d.new,d.old);
}need(restored===input.base&&input.deltas.length===9,"entire accepted source recovered exactly");
function section(s,a,b){const i=s.indexOf(a),j=s.indexOf(b,i+a.length);need(i>=0&&j>i,"full helper span");return s.slice(i,j);}
for(const [a,b] of [["def pin(b):","def read(p,expected):"],["def read(p,expected):","originals="],["def write(name,b):","chunks="]])
 need(section(input.source,a,b)===section(input.base,a,b),"full original helper bytes "+a);
need(input.source.includes('packed=zlib.compress(frame,9);assert zlib.decompress(packed)==frame')&&
input.source.includes('encoded[j:j+60000]')&&input.source.includes('range(0,len(encoded),60000)')&&
input.source.includes('assert len(frame)<=16777216'),"same whole-frame compression, roundtrip and chunk bounds");
need(input.source.includes('assert len(files)==9')&&input.source.includes('{x["path"] for x in files}==allowed')&&
input.source.includes('for r in files:assert read(root/r["path"],r)==originals[r["path"]]'),"all nine full inputs post-read without model reentry");
const line=input.source.split("\n").find(x=>x.startsWith("ROUTES=json.loads("));
need(!!line&&line.endsWith(")"),"fixed route table");
const rows=JSON.parse(JSON.parse(line.slice("ROUTES=json.loads(".length,-1)));
const expected=["30b2a91c3b71e6d3b4056e8798c6a4fe78effdd4","846632d5996138af4faef5bd65700874258a9dce","1429d3c2f5057d77b100837883cb975015a74a29","ad0b6f293e65630e68bad8b377e4854530dc88c8"];
need(rows.length===4&&input.coldRequests.length===4,"four frozen roots only");
for(let i=0;i<4;i++){
 const t=input.coldRequests[i],n=JSON.parse(t),c=JSON.parse(n.stdin);
 need(I.pinText(t).git_blob===expected[i]&&rows[i].cold_native_request.git_blob===expected[i],"entire actual frozen native request identity");
 need(rows[i].root===c.root&&rows[i].route===c.route&&rows[i].owning_task===c.owning_task&&rows[i].run_nonce===c.run_nonce,"route location and provenance from request");
 need(I.pinText(n.stdin).git_blob===rows[i].envelope.git_blob,"exact full envelope binding");
}
const make=eval("("+input.builder+")"),r=make(0,input.outerPin,input.manifestPin,input.source,input.coldRequests[0],I);
need(r.requestText===input.request&&r.configText===input.config,"full root0 request reconstruction");
need(r.request.args[0]==="-I"&&r.request.args[1]==="-B"&&r.request.args[2]==="-c"&&r.request.args[3]===input.source&&r.request.args[4]===I.pinText(input.config).sha256,"literal stdlib-only isolated source and input SHA");
need(r.request.timeout_seconds===60&&r.request.cpu_quota_percent===100&&r.request.memory_max_bytes===536870912&&r.request.nice===15,"bounded transport profile, not new science");
need(r.request.idempotency_key==="ndu-j2-cold-lossless-route00-f6ce2a4ce477ee5d","fixed unique root0 transport key");
need(r.config.files.length===2&&r.config.files[0].git_blob==="d5b0a4694b7e8e2f90e04650b5f6b9e91ea4ced4"&&
r.config.files[1].git_blob==="78cf9a3809211c248893a6e81d216cddfcf05ed3","ROOT supplied actual outer/manifest identities");
let rejected=0;
for(const f of [
()=>make(4,input.outerPin,input.manifestPin,input.source,input.coldRequests[0],I),
()=>make(0,{...input.outerPin,bytes:0},input.manifestPin,input.source,input.coldRequests[0],I),
()=>make(0,{...input.outerPin,sha256:"0"},input.manifestPin,input.source,input.coldRequests[0],I),
()=>make(0,{...input.outerPin,extra:true},input.manifestPin,input.source,input.coldRequests[0],I),
()=>make(0,input.outerPin,input.manifestPin,input.source+"\n",input.coldRequests[0],I),
()=>make(0,input.outerPin,input.manifestPin,input.source,input.coldRequests[1],I)]){
 let failed=false;try{f();}catch(_){failed=true;}need(failed,"synthetic constructor rejection");rejected++;
}
return{schema:"hepta.j2.cold-lossless-package-source-check.v1",passed:true,checks,synthetic_rejections:rejected,
base:I.pinText(input.base),source:I.pinText(input.source),builder:I.pinText(input.builder),request:I.pinText(input.request),config:I.pinText(input.config),
routes:rows.map((x,i)=>({i,route:x.route,root:x.root,request:x.cold_native_request.git_blob})),
helper_bodies_byte_identical:["pin","read","write"],exact_reversible_deltas:9,frame_magic_unchanged:"HEPTA-J2-ORIGINALS-V1\\n",whole_frame_cap:16777216,per_source_file_cap:4194304,base64_chunk_cap:60000,
root0_observation_basis:"Outer/manifest full pins supplied by ROOT from actual cold job1a29daf6bee-d253-a28c; this source gate does not claim their not-yet-fetched content or a new reception.",
source_files_opened_by_checker:0,models_run:0,H_dispatched:0,refs_changed:0,cold_scientific_verification_pending:true};
}
