function(I,C){
"use strict";
const ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1";
const INPUT="25717ba4464f24b24e8f32ddc62bd5b393d2a2e4";
const CARRIER="e6ed191ce4d2500a906c0b11afd23c82c3d0b98f";
const REQUEST="b3647e02f0fac1b771e8df319de3ce95313b8b61";
function pin(x){return{bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
function same(a,b){return a.bytes===b.bytes&&a.sha256===b.sha256&&a.git_blob===b.git_blob;}
function ordinary(s){return typeof s==="string"&&s!==""&&!s.startsWith("/")&&!s.includes("\\")&&!s.split("/").some(x=>x===""||x==="."||x==="..");}
function prepare(t){
 let checks=0;function need(x,m){checks++;if(!x)throw Error("HIA reception plan: "+m);}
 need(I.pinText(t.input).git_blob===INPUT&&I.pinText(t.carrier).git_blob===CARRIER&&I.pinText(t.request).git_blob===REQUEST,"whole fixed input/carrier/request");
 const cfg=JSON.parse(t.input),request=JSON.parse(t.request),bundle=JSON.parse(cfg.source_bundle.content);
 need(request.stdin===t.input&&request.args[4]===t.carrier&&cfg.root===ROOT,"original request binding");
 need(Array.isArray(t.source_parts)&&t.source_parts.length===6,"six whole source part inputs");
 const known=new Map();
 function add(path,bytes,origin){need(ordinary(path)&&!known.has(path),"unique known path");known.set(path,{bytes,pin:C.pin(bytes,I),origin});}
 add("INPUT.json",I.utf8(t.input),"complete fixed INPUT raw bytes");
 add("CARRIER.py",I.utf8(t.carrier),"complete actual -c source bound by REQUEST");
 add("COMPILER_MANIFEST.json",I.utf8(cfg.source_bundle.content),"INPUT.source_bundle.content");
 for(let i=0;i<6;i++){
  const raw=t.source_parts[i],row=bundle.packs[i];
  need(same(I.pinText(raw),row),"complete source part "+i);
  add("source-packs/"+row.name,I.utf8(raw),"whole immutable source part "+i);
  const part=JSON.parse(raw);need(part.part_index===i&&part.part_count===6,"part order");
  for(let j=0;j<part.files.length;j++){
   const f=part.files[j],bytes=I.utf8(f.content);need(same(C.pin(bytes,I),f),"whole source file");
   add("compiler/"+f.path,bytes,"source part "+i+" files["+j+"].content");
  }
 }
 for(let i=0;i<cfg.support.length;i++){const row=cfg.support[i],bytes=I.utf8(row.content);need(same(C.pin(bytes,I),row),"fixed support");for(const arm of["original","after"])add(arm+"/"+row.path,bytes,"INPUT.support["+i+"].content");}
 for(let i=0;i<cfg.files.length;i++){
  const row=cfg.files[i],bytes=row.encoding==="utf-8"?I.utf8(row.content):C.decode(row.content);need(same(C.pin(bytes,I),row),"fixed head input");
  for(const arm of["original","tested","after","formatted"])add(arm+"/"+row.path,bytes,"INPUT.files["+i+"].content decoded as "+row.encoding);
 }
 return{cfg,bundle,known,checks};
}
function plan(t){
 const q=prepare(t),r=JSON.parse(t.result),m=JSON.parse(t.manifest);let checks=q.checks;
 function need(x,n){checks++;if(!x)throw Error("HIA reception plan: "+n);}
 need(r.schema==="hepta.hia.reference-head.native-result.v1"&&m.schema==="hepta.hia.reference-head.native-manifest.v1","actual matching schemas");
 need(same(r.input,I.pinText(t.input)),"actual result input binding");
 need(Array.isArray(m.files)&&m.files.length>0&&m.files.length<=768,"finite complete actual manifest");
 const seen=new Set(),rows=[];
 for(const row of m.files){
  need(ordinary(row.path)&&!seen.has(row.path),"unique safe actual artifact");
  need(Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=16777216&&/^[0-9a-f]{40}$/.test(row.git_blob)&&/^[0-9a-f]{64}$/.test(row.sha256),"complete artifact extent and pins");
  seen.add(row.path);const known=q.known.get(row.path);
  if(row.path==="RESULT.json"){need(same(row,I.pinText(t.result)),"whole already received RESULT");rows.push({path:row.path,...pin(row),mode:"already_received_complete_actual",origin:"t.result"});}
  else if(known&&same(row,known.pin))rows.push({path:row.path,...pin(row),mode:"reconstructed_known_input_copy",origin:known.origin});
  else if(row.path==="run/reference-head.so"&&row.bytes>1048576)rows.push({path:row.path,...pin(row),mode:"native_only_whole_hash_plus_required_file_info",origin:"actual linked ELF retained at runtime; ROOT whole bytes not asserted"});
  else rows.push({path:row.path,...pin(row),mode:"must_receive_complete_actual_bytes",known_input_differs:!!known});
 }
 need(seen.has("RESULT.json")&&seen.has("ARCHIVE_INDEX.json"),"actual result/index retained");
 need(m.archive.path==="EVIDENCE.zip"&&m.archive.bytes<=100663296&&m.archive.entry_count===m.files.length&&m.archive.all_entry_bytes_independently_read_back===true,"bounded native full archive preservation");
 const actualResponses=rows.filter(x=>/^run\/response-[0-3]\.bin$/.test(x.path));
 for(const x of actualResponses)need(x.mode==="must_receive_complete_actual_bytes","response bytes never reconstructed from oracle");
 if(r.native_execution_complete===true)need(actualResponses.length===4&&actualResponses.every(x=>x.bytes===12292),"successful task retains four full actual responses");
 return{schema:"hepta.hia.reference-head.actual-reception-plan.v1",checks,root:ROOT,
 result:I.pinText(t.result),manifest:I.pinText(t.manifest),input:I.pinText(t.input),request:I.pinText(t.request),
 carrier_declared_success:r.native_execution_complete===true,accepted:false,files:rows,
 required_whole_files:rows.filter(x=>x.mode==="must_receive_complete_actual_bytes").map(x=>x.path),
 known_reconstruction_files:rows.filter(x=>x.mode==="reconstructed_known_input_copy").length,
 archive:{...m.archive,mode:"native_only_whole_hash_plus_required_file_info"},
 external_required:["complete unique original H launch","complete authoritative H terminal plus explicit location","complete exact H stdout/stderr with byte counts and EOF","all required actual files in this plan","native H file_info for EVIDENCE.zip and any large ELF marked native-only"],
 scope:"This is a finite reception plan, not native acceptance. It also preserves failed partial runs. Identical known input copies are explicitly reconstructed, never claimed to have been separately fetched. Actual responses, execution logs, verification/build/call records and new object/text are always full actual originals."};
}
function knownCopies(t,paths){
 const q=prepare(t),out={};
 for(const path of paths){if(!q.known.has(path))throw Error("not a known input copy: "+path);const x=q.known.get(path);out[path]={encoding:"base64",content:C.encode(x.bytes)+"\n",pin:x.pin,provenance:"reconstructed_known_input_copy",origin:x.origin};}
 return out;
}
return{plan,knownCopies};
}