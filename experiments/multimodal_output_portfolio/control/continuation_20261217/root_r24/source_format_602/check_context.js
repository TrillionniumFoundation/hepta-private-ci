function checkR25SourceFmt602Context(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("602 source context: "+m);};
const commit="6028413cf808ede85d158aefda62c49f2387b5a3",root="a476c288ae3f411d52fd593dba6a17ebc0fc62f3";
const prefix="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24";
const pin=s=>I.pinText(s),p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const names=["root","experiments","multimodal_output_portfolio","control","continuation","root_r24","reference_head_rne","reference_head_rne_hia",".cargo","scripts","codex-rs","native_review_supplement","fmt_supplement"];
const pathByName={root:"",experiments:"experiments",multimodal_output_portfolio:"experiments/multimodal_output_portfolio",control:"experiments/multimodal_output_portfolio/control",continuation:"experiments/multimodal_output_portfolio/control/continuation_20261217",root_r24:prefix,reference_head_rne:prefix+"/reference_head_rne",reference_head_rne_hia:prefix+"/reference_head_rne/hia",".cargo":".cargo",scripts:"scripts","codex-rs":"codex-rs",native_review_supplement:prefix+"/native_review_supplement",fmt_supplement:prefix+"/native_review_supplement/fmt_supplement"};
need(pin(input.sourceList).git_blob==="f2d823459d3db51bc887e96127cb5c56dafdee1e","entire ROOT frozen 22-source list");
need(pin(input.templateRequest).git_blob==="bf32d31258c6a5e087a745f1e99d70d4d5fc5cca","unchanged actual donor request");
const original=JSON.parse(input.sourceList),list=JSON.parse(input.publicationList),template=JSON.parse(input.templateRequest),cfg=JSON.parse(template.stdin);
need(original.schema==="hepta.r25.fixed-source-format-list.v1"&&original.base_commit===commit&&Array.isArray(original.sources)&&original.sources.length===22&&original.source_bytes===402309,"original fixed list contract");
need(pin(input.addendum).git_blob==="996373cef19ef584456e1af48bb686e1e937bbc3","whole approved five-source plus HIA graph addendum");
const addendum=JSON.parse(input.addendum),formatNames=[["check_context.js","contextChecker"],["build_packet.js","packetBuilder"],["check_packet.js","staticChecker"]];
const expectedFiles=original.sources.map(r=>({...r,role:"Original ROOT 22-source publication list"})).concat(addendum.sources,formatNames.map(([name,key])=>({path:prefix+"/source_format_602/"+name,...pin(input[key]),role:"This formatting preparation or verification source; self-listed without a frozen-list cycle"})));
need(list.schema==="hepta.R24.source-format-input-list.v1"&&list.repository==="TrillionniumFoundation/hepta-private-ci"&&list.publication_parent===commit&&eq(list.files,expectedFiles)&&list.count===37&&list.total_bytes===expectedFiles.reduce((n,r)=>n+r.bytes,0),"entire exact extended publication list");
need(eq(list.original_ROOT_list,pin(input.sourceList))&&eq(list.addendum,pin(input.addendum)),"original list and supplemental graph identities preserved");
need(input.trees&&eq(Object.keys(input.trees).sort(),names.slice().sort()),"exact finite shallow tree set");
const compare=(a,b)=>{const x=I.utf8(a),y=I.utf8(b);for(let j=0;j<Math.min(x.length,y.length);j++)if(x[j]!==y[j])return x[j]-y[j];return x.length-y.length;};
function treeSha(entries){
 need(Array.isArray(entries)&&entries.length<=2000,"complete bounded direct tree");
 const sorted=entries.slice().sort((a,b)=>compare(a.path+(a.type==="tree"?"/":""),b.path+(b.type==="tree"?"/":"")));
 const chunks=sorted.map(e=>{
  need(typeof e.path==="string"&&e.path.length>0&&!e.path.includes("/")&&!e.path.includes("\0"),"ordinary direct tree name");
  need(["100644","100755","040000"].includes(e.mode)&&e.type===(e.mode==="040000"?"tree":"blob")&&/^[0-9a-f]{40}$/.test(e.sha),"ordinary actual tree entry");
  if(e.type==="blob")need(Number.isSafeInteger(e.size)&&e.size>=0,"actual blob size");
  const a=I.utf8((e.mode==="040000"?"40000":e.mode)+" "+e.path+"\0"),b=Uint8Array.from(e.sha.match(/../g).map(v=>parseInt(v,16))),c=new Uint8Array(a.length+b.length);c.set(a);c.set(b,a.length);return c;
 });
 need(new Set(entries.map(e=>e.path)).size===entries.length,"unique complete immediate entries");
 const size=chunks.reduce((n,b)=>n+b.length,0),header=I.utf8("tree "+size+"\0"),bytes=new Uint8Array(header.length+size);
 bytes.set(header);let at=header.length;for(const chunk of chunks){bytes.set(chunk,at);at+=chunk.length;}return I.sha1(bytes);
}
const trees={},directoryMap=new Map();
for(const name of names){
 need(typeof input.trees[name]==="string","whole original tree body "+name);
 const t=JSON.parse(input.trees[name]);need(t.truncated===false&&treeSha(t.tree)===t.sha,"complete Merkle tree "+name);
 trees[name]=t;directoryMap.set(pathByName[name],t);
}
const c=JSON.parse(input.commit);
need(c.sha===commit&&c.tree.sha===root&&trees.root.sha===root&&c.parents.length===1&&c.parents[0].sha==="6b584091a0170eb488fe89754179b6ab44860be1","actual fixed commit and root");
const links=[
 ["root","experiments","experiments"],["experiments","multimodal_output_portfolio","multimodal_output_portfolio"],
 ["multimodal_output_portfolio","control","control"],["control","continuation_20261217","continuation"],
 ["continuation","root_r24","root_r24"],["root_r24","reference_head_rne","reference_head_rne"],
 ["reference_head_rne","hia","reference_head_rne_hia"],["root",".cargo",".cargo"],["root","scripts","scripts"],["root","codex-rs","codex-rs"],
 ["root_r24","native_review_supplement","native_review_supplement"],["native_review_supplement","fmt_supplement","fmt_supplement"]
].map(([parent,name,child])=>{
 const e=trees[parent].tree.find(r=>r.path===name);need(e&&e.type==="tree"&&e.mode==="040000"&&e.sha===trees[child].sha,"actual parent-child link "+parent+"/"+name);
 return{parent:pathByName[parent],name,child:pathByName[child],sha:e.sha};
});
for(const name of ["reference_head_rne","native_review_supplement"]){
 const e=trees.root_r24.tree.find(r=>r.path===name);need(e&&e.type==="tree","formerly absent directory now actually present "+name);
}
const actualAncestors=names.filter(n=>["root","experiments","multimodal_output_portfolio","control","continuation","root_r24","reference_head_rne","reference_head_rne_hia"].includes(n));
const configNames=["Cargo.toml","rustfmt.toml",".rustfmt.toml","rust-toolchain","rust-toolchain.toml","pyproject.toml","ruff.toml",".ruff.toml"];
const ancestorContext=actualAncestors.map(name=>{
 const t=trees[name],configs=t.tree.filter(e=>configNames.includes(e.path)),agents=t.tree.filter(e=>e.path==="AGENTS.md");
 need(configs.length===0,"no omitted formatter/compiler config in actual source ancestor "+name);
 need(agents.length===(name==="root"?1:0),"no omitted nested AGENTS "+name);
 return{path:pathByName[name],tree:t.sha,checked_absent:configNames.slice(),agents:agents.map(e=>({path:e.path,git_blob:e.sha,bytes:e.size})),dotcargo_present:t.tree.some(e=>e.path===".cargo")};
});
need(trees[".cargo"].tree.length===1&&trees[".cargo"].tree[0].path==="config.toml"&&trees[".cargo"].tree[0].sha==="997a73ad9294548674ff7c9dd8f2b0fb8e38c00f"&&pin(input.rootCargoConfig).git_blob==="997a73ad9294548674ff7c9dd8f2b0fb8e38c00f","actual root Cargo env configuration");
need(input.rootCargoConfig==="[env]\n# Let bundled SQLite use Linux's supported data-sync primitive without changing\n# FULL/WAL durability. The C compiler expands __linux__ only for Linux targets;\n# other targets keep SQLite's default synchronization paths.\n# Keep this value aligned with MODULE.bazel.\nLIBSQLITE3_FLAGS = { value = \"-DHAVE_FDATASYNC=__linux__\", force = false }\n","root Cargo config does not contain formatter/edition settings");
const support=cfg.support.map(row=>{
 const split=row.path.lastIndexOf("/"),directory=split<0?"":row.path.slice(0,split),name=row.path.slice(split+1),t=directoryMap.get(directory);
 need(t,"support parent tree present");const e=t.tree.find(r=>r.path===name);
 need(e&&e.type==="blob"&&e.mode==="100644"&&e.sha===row.git_blob&&e.size===row.bytes&&eq(pin(row.content),p(row)),"whole exact support at fixed commit "+row.path);
 return{path:row.path,...p(row)};
});
need(eq(support.map(r=>r.path),["AGENTS.md","justfile","scripts/format.py","scripts/just-shell.py","codex-rs/rust-toolchain.toml"]),"actual five-file formatter closure");
const formatter=cfg.support.find(r=>r.path==="scripts/format.py").content;
need(pin(formatter).git_blob==="4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb"&&formatter.includes('(("sdk/python",), python_sdk_formatter_group)')&&formatter.includes('(("scripts", ".github"), python_scripts_formatter_group)')&&formatter.includes('if "justfile" in paths:')&&formatter.includes('selected = {path for path in paths if path.endswith(".rs")}'),"frozen actual default selector source");
need(input.contents&&typeof input.contents==="object"&&!Array.isArray(input.contents),"complete selected source content map");
const inheritedDefinitions=[["carrier.py","carrier"],["build_packet.js","builder"],["receive_actual.js","receiver"],["check_sources.js","genericChecker"]];
const inheritedFormatterSources=inheritedDefinitions.map(([name,key])=>{
 const e=trees.fmt_supplement.tree.find(r=>r.path===name);
 need(e&&e.type==="blob"&&e.sha===pin(input[key]).git_blob&&e.size===pin(input[key]).bytes,"whole inherited generic source at actual parent "+name);
 return{path:pathByName.fmt_supplement+"/"+name,...pin(input[key])};
});
const missingExpected=[
 [prefix+"/r2_shared_audio",17],[prefix+"/reference_head_rne/hia/native",10],[prefix+"/native_review",3],
 [prefix+"/reference_head_rne/hia/build_reference_core.js",1],[prefix+"/reference_head_rne/hia/core_consumer.js",1],
 [prefix+"/reference_head_rne/hia/check_reference_core.js",1],[prefix+"/reference_head_rne/hia/discovery",1],[prefix+"/source_format_602",3]
];
const records=[],seen=new Set();
for(const row of list.files){
 need(typeof row.path==="string"&&row.path.startsWith(prefix+"/")&&!seen.has(row.path)&&row.path.split("/").every(x=>x&&x!=="."&&x!==".."&&x!==".git")&&!/[\\\x00-\x1f\x7f]/.test(row.path),"unique safe publication path");
 seen.add(row.path);need(/\.(js|py)$/.test(row.path)&&Number.isSafeInteger(row.bytes)&&row.bytes>0&&row.bytes<=2*1024*1024&&eq(pin(input.contents[row.git_blob]),p(row)),"full JS/Python original identity "+row.path);
 const components=row.path.split("/");let directory="",firstMissing=null;
 for(let at=0;at<components.length;at++){
  const t=directoryMap.get(directory);need(t,"every existing parent actually read "+directory);
  const e=t.tree.find(r=>r.path===components[at]);
  if(!e){firstMissing=directory?directory+"/"+components[at]:components[at];break;}
  need(e.type==="tree"&&at<components.length-1,"new publication path must not overwrite existing leaf");
  directory=directory?directory+"/"+components[at]:components[at];
 }
 need(missingExpected.some(([path])=>path===firstMissing),"actual specifically absent publication path or source-family directory");
 records.push({path:row.path,...p(row),status_at_fixed_commit:"absent",first_missing:firstMissing});
}
need(records.reduce((n,r)=>n+r.bytes,0)===list.total_bytes,"whole selected byte denominator");
const absentGroups=missingExpected.map(([path,count])=>{const actual=records.filter(r=>r.first_missing===path).length;need(actual===count,"exact absent family membership "+path);return{path,source_count:actual};});
need(list.files.filter(r=>r.path.endsWith(".js")).length===30&&list.files.filter(r=>r.path.endsWith(".py")).length===7,"complete fixed language split");
need(pin(input.actualSourceBinding).git_blob==="b9eb5956b5b9b5a997404c86f7c9010f0e94e423","complete existing actual HIA source binding");
const actualBinding=JSON.parse(input.actualSourceBinding);
need(actualBinding.decision==="BYTE_IDENTICAL_TO_ACTUAL_TESTED_SOURCE_CONFIRMED"&&actualBinding.post_format_retest===false&&actualBinding.source_bindings.length===3,"preserved prior qualification scope");
for(const row of addendum.excluded_actual_formatted_sources){
 const b=actualBinding.source_bindings.find(r=>r.path===row.original_runtime_path);
 need(b&&eq(p(row),p(b.whole_source))&&!seen.has(row.publication_path)&&!list.files.some(r=>r.git_blob===row.git_blob),"already qualified original source excluded from current formatting batch");
}
return{schema:"hepta.r25.source-format-602-context-check.v1",passed:true,checks,publication_parent:commit,root_tree:root,root_r24_tree:trees.root_r24.sha,
 whole_shallow_tree_objects:names.length,whole_immediate_entries:names.reduce((n,k)=>n+trees[k].tree.length,0),links,ancestor_context:ancestorContext,
 formerly_absent_now_present:["reference_head_rne","native_review_supplement"].map(name=>({path:prefix+"/"+name,tree:trees.root_r24.tree.find(e=>e.path===name).sha})),
 first_missing_paths:absentGroups,source_records:records,support,inherited_formatter_sources:inheritedFormatterSources,source_count:list.count,source_bytes:list.total_bytes,languages:{javascript:30,python:7,rust:0},
 expected_default_selected_paths:[],expected_default_excluded_paths:list.files.map(r=>r.path),
 default_selector_scope:"All 37 are excluded by the actual unchanged default selector; actual just fmt still required. No JS/Python language-format, model execution, HIA rerun or repository semantic coverage is claimed.",
 root_cargo_scope:"Existing exact root Cargo config has only LIBSQLITE3_FLAGS; it is not copied as a new formatting rule or used to infer production compilation.",
 raw_pins:{source_list:pin(input.sourceList),publication_list:pin(input.publicationList),addendum:pin(input.addendum),actual_source_binding:pin(input.actualSourceBinding),commit:pin(input.commit),trees:Object.fromEntries(names.map(k=>[k,pin(input.trees[k])])),template_request:pin(input.templateRequest),root_cargo_config:pin(input.rootCargoConfig)},
 H_calls:0,native_calls:0,ref_mutations:0};
}
