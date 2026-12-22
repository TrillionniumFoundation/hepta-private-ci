function checkR24SupplementUpstream(input,I) {
"use strict";
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m);};
const commit="6b584091a0170eb488fe89754179b6ab44860be1",root="f2838c6c7dbc2ae50e1502f455155b61063d030e";
const base="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24";
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const rawNames=["root","experiments","multimodal_output_portfolio","control","continuation","root_r24_direct","root_dotcargo"];
const trees={};
const bytesCompare=(a,b)=>{const x=I.utf8(a),y=I.utf8(b);for(let j=0;j<Math.min(x.length,y.length);j++)if(x[j]!==y[j])return x[j]-y[j];return x.length-y.length;};
function treeSha(entries) {
 const sorted=entries.slice().sort((a,b)=>bytesCompare(a.path+(a.type==="tree"?"/":""),b.path+(b.type==="tree"?"/":"")));
 const chunks=sorted.map(e=>{
  need(typeof e.path==="string"&&e.path.length>0&&!e.path.includes("/")&&!e.path.includes("\0"),"direct ordinary tree name");
  need(["100644","100755","040000"].includes(e.mode)&&e.type===(e.mode==="040000"?"tree":"blob")&&/^[0-9a-f]{40}$/.test(e.sha),"actual ordinary entry mode/type/identity");
  const a=I.utf8((e.mode==="040000"?"40000":e.mode)+" "+e.path+"\0");
  const b=Uint8Array.from(e.sha.match(/../g).map(v=>parseInt(v,16))),c=new Uint8Array(a.length+b.length);c.set(a);c.set(b,a.length);return c;
 });
 need(new Set(entries.map(e=>e.path)).size===entries.length,"unique complete immediate tree entries");
 const size=chunks.reduce((n,b)=>n+b.length,0),head=I.utf8("tree "+size+"\0"),out=new Uint8Array(head.length+size);
 out.set(head);let p=head.length;for(const b of chunks){out.set(b,p);p+=b.length;}return I.sha1(out);
}
for(const name of rawNames){
 need(typeof input[name]==="string","whole raw tree response "+name);
 const t=JSON.parse(input[name]);need(t.truncated===false&&Array.isArray(t.tree),"bounded tree response "+name);
 need(treeSha(t.tree)===t.sha,"reconstructed complete Git tree object "+name);trees[name]=t;
}
const c=JSON.parse(input.commit);need(c.sha===commit&&c.tree.sha===root&&trees.root.sha===root,"fixed actual commit and root relationship");
const chain=[["root","experiments","experiments"],["experiments","multimodal_output_portfolio","multimodal_output_portfolio"],
 ["multimodal_output_portfolio","control","control"],["control","continuation_20261217","continuation"],["continuation","root_r24","root_r24_direct"],
 ["root",".cargo","root_dotcargo"]];
const links=chain.map(([a,name,b])=>{const e=trees[a].tree.find(x=>x.path===name);
 need(e&&e.type==="tree"&&e.mode==="040000"&&e.sha===trees[b].sha,"actual exact parent membership "+name);
 return{parent:a,name,child:b,sha:e.sha};});
const rec=JSON.parse(input.root_r24_recursive);need(rec.sha===trees.root_r24_direct.sha&&rec.truncated===false&&Array.isArray(rec.tree)&&rec.tree.length<=5000,"bounded full root_r24 recursive response");
const entries=new Map();for(const e of rec.tree){need(typeof e.path==="string"&&e.path.split("/").every(v=>v&&v!=="."&&v!=="..")&&!entries.has(e.path),"whole unique recursive path");entries.set(e.path,e);}
const directories=new Map([["",{sha:rec.sha,children:[]}]]);
for(const e of rec.tree)if(e.type==="tree")directories.set(e.path,{sha:e.sha,children:[]});
for(const e of rec.tree){const p=e.path.lastIndexOf("/"),parent=p<0?"":e.path.slice(0,p),name=e.path.slice(p+1);
 need(directories.has(parent),"every recursive parent is present");directories.get(parent).children.push({...e,path:name});}
for(const [path,d]of directories)need(treeSha(d.children)===d.sha,"complete recursive tree reconstructed "+path);
const projection=e=>[e.path,e.mode,e.type,e.sha,e.type==="blob"?e.size:null];
need(eq(directories.get("").children.map(projection),trees.root_r24_direct.tree.map(projection)),"recursive root agrees with separately read immediate root_r24");
const ancestors=["root","experiments","multimodal_output_portfolio","control","continuation","root_r24_direct"];
const sensitive=["Cargo.toml","rustfmt.toml",".rustfmt.toml","rust-toolchain","rust-toolchain.toml"];
const absence=ancestors.map(name=>{
 for(const filename of sensitive)need(!trees[name].tree.some(e=>e.path===filename),"no standalone ancestor manifest/format/toolchain file "+name+"/"+filename);
 return{directory:name,absent:sensitive.slice(),cargo_directory_present:trees[name].tree.some(e=>e.path===".cargo"),
 agents:trees[name].tree.filter(e=>e.path==="AGENTS.md").map(e=>({git_blob:e.sha,bytes:e.size}))};
});
const newDirectories=["reference_head_rne","native_review_supplement"];
for(const name of newDirectories)need(!trees.root_r24_direct.tree.some(e=>e.path===name),"proposed directory absent at fixed parent "+name);
const cargoEntry=trees.root_dotcargo.tree.find(e=>e.path==="config.toml");
need(cargoEntry&&cargoEntry.sha==="997a73ad9294548674ff7c9dd8f2b0fb8e38c00f"&&I.pinText(input.root_cargo_config).git_blob===cargoEntry.sha,"whole actually present root Cargo env config");
need(input.root_cargo_config==="[env]\n# Let bundled SQLite use Linux's supported data-sync primitive without changing\n# FULL/WAL durability. The C compiler expands __linux__ only for Linux targets;\n# other targets keep SQLite's default synchronization paths.\n# Keep this value aligned with MODULE.bazel.\nLIBSQLITE3_FLAGS = { value = \"-DHAVE_FDATASYNC=__linux__\", force = false }\n","no hidden formatting setting in root Cargo env config");
need(I.pinText(input.format_source).git_blob==="4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb","actual formatter full source");
need(input.format_source.includes('    edition = "2021"\n')&&input.format_source.includes('    args = [\n        "rustfmt",\n        "--edition",\n        str(edition),\n        "--config",\n        "imports_granularity=Item,skip_children=true",\n    ]')&&
 input.format_source.includes('directory = manifest.parent if manifest is not None else source.parent'),"actual standalone format command and context");
const configs=rec.tree.filter(e=>/(^|\/)(Cargo.toml|rustfmt.toml|\.rustfmt.toml|rust-toolchain|rust-toolchain.toml|config.toml|config|AGENTS.md)$/.test(e.path)).map(e=>({path:base+"/"+e.path,type:e.type,git_blob:e.sha,bytes:e.size}));
return{schema:"hepta.R24.supplemental-format-upstream-context-check.v1",passed:true,checks,
 publication_parent:commit,root_tree:root,root_r24_tree:rec.sha,links,
 independently_reconstructed_tree_objects:rawNames.length+directories.size,recursive_entries:rec.tree.length,
 recursive_blobs:rec.tree.filter(e=>e.type==="blob").length,recursive_subtrees:directories.size-1,
 ancestor_absence:absence,proposed_new_directories_absent:newDirectories.map(x=>base+"/"+x),
 proposed_standalone_rust_paths:["reference_head.rs","reference_head_tests.rs"].map(x=>base+"/reference_head_rne/"+x),
 existing_context_files_inside_root_r24:configs,
 root_cargo_config_present:true,root_cargo_config_scope:"Only the exact reviewed LIBSQLITE3_FLAGS environment setting. It is not a Cargo manifest, rustfmt configuration, or toolchain override. No assertion of universal Cargo-config absence.",
 standalone_formatter_edition:"2021",production_compilation_edition_not_inferred:true,
 final_source_list_bound:false,root_must_bind_final_source_list_and_review_any_new_context_files:true,
 raw_pins:Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)])),
 H_calls:0,native_calls:0,ref_mutations:0,
 scope:"Complete original Git API tree bodies; actual membership plus byte-exact reconstruction of every relevant Git tree object, not merely truncated=false. No source file semantic coverage credit, new formatter execution, or final-list admission is claimed."};
}