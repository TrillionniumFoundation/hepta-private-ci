function receiveJ2ColdLossless(input,I,zlibSource){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const same=(a,b)=>JSON.stringify(sorted(a))===JSON.stringify(sorted(b));
const req=JSON.parse(input.request),cfg=JSON.parse(req.stdin),cfgPin=I.pinText(req.stdin);
need(I.pinText(req.args[3]).git_blob==="2f7cdd1fb5f9225a9737f1a9dc2f7ca2e04795fd","fixed read-only cold packer");
need(I.pinText(zlibSource).git_blob==="7d8fa84c79ae71ece3411608737778ba93cfece0","bounded wrapper with unchanged qualified DEFLATE body");
need(req.args.length===5&&same(req.args.slice(0,3),["-I","-B","-c"])&&req.args[4]===cfgPin.sha256,"whole literal bounded transport input");
need(req.host==="rog"&&req.cpu_quota_percent===100&&req.memory_max_bytes===536870912&&req.nice===15&&req.timeout_seconds===60,"requested transport profile; not actual H attestation");
const line=req.args[3].split("\n").find(x=>x.startsWith("ROUTES=json.loads("));
need(!!line&&line.endsWith(")"),"fixed source route table");
const routes=JSON.parse(JSON.parse(line.slice("ROUTES=json.loads(".length,-1))),i=cfg.route_index;
need(Number.isInteger(i)&&i>=0&&i<4&&cfg.schema==="hepta.lossless-j2-cold-reception.v1","fixed four-route cold configuration");
const row=routes[i],suffix=String(i).padStart(2,"0")+"-"+cfgPin.sha256.slice(0,16);
need(cfg.route===row.route&&cfg.root===row.root&&same(cfg.cold_native_request,row.cold_native_request),"original cold identity and root");
need(req.idempotency_key==="ndu-j2-cold-lossless-route"+suffix,"original unique transport key");
const out="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-j2-cold-lossless-route"+suffix;
function bytesPin(b){const prefix=I.utf8("blob "+b.length+"\0"),all=new Uint8Array(prefix.length+b.length);all.set(prefix);all.set(b,prefix.length);return{bytes:b.length,sha256:I.sha256(b),git_blob:I.sha1(all)};}
function expect(pin,record,cap){
 need(record&&Number.isInteger(record.bytes)&&record.bytes>=0&&record.bytes<=cap&&
 /^[0-9a-f]{64}$/.test(record.sha256)&&/^[0-9a-f]{40}$/.test(record.git_blob),"complete bounded pin");
 need(same(pin,{bytes:record.bytes,sha256:record.sha256,git_blob:record.git_blob}),"whole original bytes equal declared pin");
}
need(input.receiptExpected.path===out+"/RECEIPT.json","receipt location from actual stdout descriptor");
expect(I.pinText(input.receipt),input.receiptExpected,4194304);
const r=JSON.parse(input.receipt);
need(r.schema===cfg.schema&&r.route_index===i&&r.status==="LOSSLESS_TRANSPORT_READY"&&
r.all_original_sources_unchanged===true&&r.native_zlib_roundtrip_equal===true&&
r.scientific_runs===0&&r.source_or_registration_changes===0&&r.git_ref_changes===0,"transport receipt scope");
need(Array.isArray(input.chunks)&&Array.isArray(r.chunks)&&input.chunks.length===r.chunks.length&&r.chunks.length>0&&r.chunks.length<=400,"complete finite chunk list");
let total=0;
for(let j=0;j<r.chunks.length;j++){
 const t=input.chunks[j],p=r.chunks[j];
 need(typeof t==="string"&&/^[A-Za-z0-9+/=]*$/.test(t)&&t.length>0&&t.length<=60000&&
 (j===r.chunks.length-1||t.length===60000),"exact ordered canonical chunk bytes");
 need(p.path===out+"/chunk-"+String(j).padStart(4,"0")+".b64","exact contiguous chunk location");
 expect(I.pinText(t),p,60000);total+=t.length;
}
need(total<=Math.ceil((17<<20)/3)*4,"complete encoded aggregate cap");
const encoded=input.chunks.join("");expect(I.pinText(encoded),r.base64,Math.ceil((17<<20)/3)*4);
const decoded=eval("("+zlibSource+")")(encoded,16777216,I);
expect(bytesPin(decoded.compressed),r.zlib,17<<20);expect(bytesPin(decoded.raw),r.frame,16777216);
const data=decoded.raw,magic=I.utf8("HEPTA-J2-ORIGINALS-V1\n");
need(data.length>=magic.length+8&&magic.every((v,j)=>data[j]===v),"same original lossless frame magic");
const view=new DataView(data.buffer,data.byteOffset,data.byteLength),headerSize=view.getUint32(magic.length,true),high=view.getUint32(magic.length+4,true);
need(high===0&&headerSize>0&&headerSize<=32768&&magic.length+8+headerSize<=data.length,"complete bounded little-endian header");
let pos=magic.length+8,headerText="";const hb=data.subarray(pos,pos+headerSize);pos+=headerSize;
need(hb.every(v=>v<128),"canonical ASCII header");for(const v of hb)headerText+=String.fromCharCode(v);
const h=JSON.parse(headerText);
need(headerText===JSON.stringify(sorted(h))+"\n","exact canonical header frame");
need(same(Object.keys(h).sort(),["cold_native_request","files","route","route_index","schema","source_root"])&&
h.schema===cfg.schema&&h.route_index===i&&h.route===row.route&&h.source_root===row.root&&
same(h.cold_native_request,row.cold_native_request),"whole frame route and original cold request");
need(same(h.files,r.source_files)&&h.files.length===9&&cfg.files.length===2,"complete nine original file list");
const allowed=["ROG_RESULT.json","ROG_MANIFEST.json","J2_COLD_CHILD.stdout","J2_COLD_CHILD.stderr",
"work/hepta-input-attestation.json","work/hepta-process-resources.json","work/J2_COLD_MEDIA_0.bin",
"work/J2_COLD_MEDIA_1.bin","work/J2_COLD_RESULT.json"];
need(new Set(h.files.map(x=>x.path)).size===9&&same(h.files.map(x=>x.path).sort(),allowed.sort()),"only fixed nine complete originals");
need(same(h.files.slice(0,2),cfg.files),"ROOT pinned actual outer and manifest first");
const files={};
for(const p of h.files){
 need(Number.isInteger(p.bytes)&&p.bytes>=0&&p.bytes<=4194304&&pos+p.bytes<=data.length,"bounded whole file section");
 const raw=data.slice(pos,pos+p.bytes);pos+=p.bytes;const pin=bytesPin(raw);expect(pin,p,4194304);files[p.path]={raw,pin};
}
need(pos===data.length,"all original bytes consumed, no trailing or missing files");
function ascii(path){const a=files[path].raw;need(a.every(v=>v<128),"canonical native JSON bytes");let t="";for(const v of a)t+=String.fromCharCode(v);return t;}
const manifest=JSON.parse(ascii("ROG_MANIFEST.json")),outer=JSON.parse(ascii("ROG_RESULT.json"));
need(manifest.schema==="hepta-j2-cold-rog-output-manifest-v1"&&outer.schema==="hepta-j2-cold-rog-run-v1"&&
manifest.route===row.route&&outer.route===row.route&&manifest.owning_task===row.owning_task&&
manifest.run_nonce===row.run_nonce&&same(outer.envelope,row.envelope),"actual manifest and outer cold provenance");
need(same(manifest.result,h.files[0])&&manifest.files.length===7,"manifest binds original whole outer and seven outputs");
for(let j=0;j<7;j++){
 const v=manifest.files[j],p=h.files[j+2];
 need(v.path===p.path&&same({path:v.path,bytes:v.bytes,sha256:v.sha256,git_blob:v.git_blob},p),"every full output matches actual manifest in original order");
}
return{summary:{schema:"hepta.j2.cold-lossless-whole-reception.v1",passed:true,checks,route_index:i,route:row.route,
transport_request:I.pinText(input.request),transport_receipt:I.pinText(input.receipt),configuration:cfgPin,
cold_native_request:row.cold_native_request,source_root:row.root,transport_output_root:out,
frame:bytesPin(data),zlib:bytesPin(decoded.compressed),base64:I.pinText(encoded),
adler32:decoded.adler32,deflate_blocks:decoded.blocks,chunks:r.chunks.length,all_original_files:h.files,
all_nine_full_original_bytes_verified:true,all_seven_output_bytes_match_manifest:true,
H_terminal_verified_here:false,native_file_stability_attestation_verified_here:false,
scientific_qualification_computed_here:false,scientific_model_calls_here:0,
next:"Use complete cold science H original records and these exact nine originals in the frozen ae930... verifier; ROOT separately verifies the lossless transport H terminal."},files};
}
