function verifyWarmActual(m,r,mf,expected,info,C,H,U) {
let checks=0;const need=(v,s)=>{checks++;if(!v)throw Error(s)},same=(a,b)=>C(a)===C(b),keys=(o,a)=>same(Object.keys(o).sort(),a.slice().sort());
const cmp=(a,b)=>{const x=Array.from(a),y=Array.from(b);for(let i=0;i<Math.min(x.length,y.length);i++){const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d}return x.length-y.length};
const base="/home/qian-qi/.cache/ndu-mm384-split-282018-v2";
need(m.schema==="hepta.minilm.warm-target-content.v1"&&r.schema==="hepta.minilm.warm-target-admission-result.v1","schema");
need(m.complete===true&&r.complete===true&&m.first_error===null&&r.first_error===null&&r.cleanup_errors.length===0,"complete");
need(keys(m.roots,["warm_target","warm_cache"])&&keys(m.common_second_pass_metadata,["warm_target","warm_cache"])&&m.metadata_is_sampled_not_atomic===true,"scope");
need(m.producer_content_passes===2n&&r.complete_content_passes===2n&&r.content_passes_required===2n&&r.passes.length===2&&same(m.producer_passes,r.passes),"passes");
need(same(m.source_inputs,r.source_before)&&same(r.source_before,r.source_after)&&same(m.prior_outputs,r.prior_before)&&same(r.prior_before,r.prior_after),"immutable_inputs");
need(r.Owner_calls===0n&&r.compiler_calls===0n&&r.model_calls===0n&&r.python_payload_compiles===2n&&r.pure_module_definition_execs===2n,"operations");
need(keys(r.source_before,Object.keys(expected.source_pins)),"source_set");
for(const[name,pin]of Object.entries(expected.source_pins)){const row=r.source_before[name];need(same(row.pin,pin)&&row.pin.bytes===row.metadata[6]&&row.metadata.length===9&&row.metadata.every(x=>typeof x==="bigint")&&(row.metadata[2]&61440n)===32768n&&row.metadata[5]===1n&&row.path===(name==="controller_python"?"/usr/bin/python3.12":base+"/source_v3/"+name),"source_pin:"+name)}
need(same(m.original_source_freeze,expected.source_pins["SOURCE_FREEZE.json"]),"freeze");
const oldNames=["MANIFEST.json","RESULT.json","commands/cargo_worker_host_lib.argv.json","commands/cargo_worker_host_lib.receipt.json","commands/cargo_worker_host_lib.stderr.bin","commands/cargo_worker_host_lib.stdin.bin","commands/cargo_worker_host_lib.stdout.bin"];
need(keys(r.prior_before,oldNames),"prior_set");
for(const name of oldNames){const a=r.prior_before[name];need(a.path===base+"/build_run_v2/"+name&&a.pin.bytes===a.metadata[6]&&a.metadata[5]===1n,"prior_row")}
const accepted=m.accepted_closed_build;
need(accepted.accepted_by_Root===true&&accepted.normal_publication==="cf88d41f493747bf78aed898228c9319fd2c8083","prior_publication");
need(accepted.H.host==="desktop"&&accepted.H.exit_code===1n&&accepted.H.timed_out===false&&accepted.H.cancelled===false&&["complete","durable","terminal_confirmed","stdout_eof","stderr_eof"].every(k=>accepted.H[k]===true),"prior_H1");
for(const[f,name]of [["manifest","MANIFEST.json"],["result","RESULT.json"],["owner_receipt","commands/cargo_worker_host_lib.receipt.json"]])need(same(accepted[f],r.prior_before[name].pin),"prior_pin");
let fileN=0n,dirN=0n,total=0n,entryBytes=0n,groupBytes=0n,last="",symlinks=0;
const inode=new Map(),dirids=new Set(),summary={};
for(const label of ["warm_target","warm_cache"]){
const root=m.roots[label],tree=new Map(),valid=p=>p==="."||p.length>0&&!p.startsWith("/")&&!p.endsWith("/")&&p.split("/").every(x=>x!==""&&x!=="."&&x!==".."&&!x.includes("\0"));
need(root.path===base+(label==="warm_target"?"/build_run_v2/target":"/cargo_home")&&root.complete===true,"root_path");
for(const[p,st]of Object.entries(root.directories)){
need(valid(p)&&U(p).length<=4096&&st.length===9&&st.every(x=>typeof x==="bigint")&&(st[2]&61440n)===16384n,"dir");
const id=st[0]+":"+st[1];need(!dirids.has(id),"dir_alias");dirids.add(id);tree.set(p,{files:[],dirs:[]});dirN++;entryBytes+=BigInt(U(C({[p]:st})+"\n").length);
}
const parent=p=>{const k=p.lastIndexOf("/");return k<0?".":p.slice(0,k)};
need(tree.has("."),"root_dir");
for(const p of Object.keys(root.directories))if(p!=="."){need(tree.has(parent(p)),"dir_parent");tree.get(parent(p)).dirs.push(p)}
let rootBytes=0n,visitedFiles=0,visitedDirs=0;
for(const[p,f]of Object.entries(root.files)){
const st=f.metadata;need(valid(p)&&p!=="."&&U(p).length<=4096&&!tree.has(p)&&tree.has(parent(p)),"file_path");
need(keys(f,["kind","metadata","pin"])&&keys(f.pin,["bytes","sha256"])&&st.length===9&&st.every(x=>typeof x==="bigint")&&st[5]>=1n&&st[6]>=0n,"file_schema");
need(f.pin.bytes===st[6]&&/^[0-9a-f]{64}$/.test(f.pin.sha256),"file_pin");
need(["regular","symlink"].includes(f.kind)&&(st[2]&61440n)===(f.kind==="regular"?32768n:40960n),"file_kind");
if(f.kind==="regular")need(st[6]<=512n*(1n<<20n),"file_cap");
else{symlinks++;need(label==="warm_cache"&&p==="git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE"&&st[5]===1n&&f.pin.bytes===10n&&f.pin.sha256===H(U("../LICENSE")),"fixed_symlink")}
tree.get(parent(p)).files.push(p);rootBytes+=st[6];fileN++;entryBytes+=BigInt(U(C({[p]:f})+"\n").length);
}
const rows=[];const walk=(p,depth)=>{
need(depth<=64,"depth");visitedDirs++;rows.push(C([p+"/",root.directories[p]])+"\n");
for(const f of tree.get(p).files.sort(cmp)){
const item=root.files[f];visitedFiles++;rows.push(C([f,item.metadata])+"\n");last=root.path+"/"+f;
if(item.kind==="regular"){const id=item.metadata[0]+":"+item.metadata[1];let g=inode.get(id);if(!g){g={metadata:item.metadata,pin:item.pin,names:[]};inode.set(id,g)}need(same(g.metadata,item.metadata)&&same(g.pin,item.pin),"inode_payload");g.names.push(label+"/"+f)}
}
for(const d of tree.get(p).dirs.sort(cmp))walk(d,depth+1);
};walk(".",0);
need(visitedFiles===Object.keys(root.files).length&&visitedDirs===Object.keys(root.directories).length,"complete_walk");
const digest=H(U(rows.join("")));need(digest===root.content_metadata_sha256,"metadata_hash");
for(const snap of [root.before,root.after,root.common_after,m.common_second_pass_metadata[label]]){
const row=snap.row;need(row.complete===true&&row.first_error===null&&row.cleanup_errors.length===0&&row.vanished===0n&&row.strict===true,"snapshot");
need(row.entries===BigInt(visitedFiles)&&row.directories===BigInt(visitedDirs)&&row.bytes===rootBytes&&row.metadata_sha256===digest,"snapshot_totals");
for(const k of ["root","strict","entries","directories","bytes","vanished","metadata_sha256","active_feature_sockets"])need(same(row[k],root.before.row[k]),"snapshot_equal");
}
for(const pass of r.passes)need(pass.metadata_sha256[label]===digest,"pass_digest");
summary[label]={files:visitedFiles,directories:visitedDirs,bytes:rootBytes,metadata_sha256:digest};total+=rootBytes;
}
const aliases=Object.create(null);
for(const[id,g]of inode){need(g.metadata[5]===BigInt(g.names.length),"all_link_names");if(g.names.length>1){aliases[id]=g;groupBytes+=BigInt(U(C({[id]:g})+"\n").length)}}
need(same(aliases,m.hardlink_groups)&&BigInt(inode.size)===m.inode_group_count&&BigInt(dirids.size)===m.directory_inode_count,"alias_counts");
need(fileN===m.entries&&fileN===m.files_completed&&dirN===m.directories&&total===m.logical_bytes&&entryBytes===m.manifest_entry_bytes&&groupBytes===m.hardlink_group_bytes&&last===m.last_started_path,"full_totals");
need(fileN<=100000n&&dirN<=30000n&&total<=12n*(1n<<30n)&&entryBytes<=48n*(1n<<20n)&&groupBytes<=8n*(1n<<20n),"inventory_caps");
const cache=m.roots.warm_cache.files,plan=expected.cache_plan,pairs=new Map(expected.pair_plan.pairs.map(x=>[x.primary,x]));
let oldBytes=0n,unknown=0;const observed=Object.create(null);
need(plan.count===2268n&&Object.keys(plan.files).length===2268&&pairs.size===10,"original_plan");
for(const[name,w]of Object.entries(plan.files)){
const f=cache[name];need(f&&f.kind==="regular"&&f.pin.sha256===w.sha256&&(w.bytes===null||f.pin.bytes===w.bytes),"original_file");if(w.bytes===null)unknown++;oldBytes+=f.pin.bytes;
if(f.metadata[5]===2n&&pairs.has(name)){const pair=pairs.get(name),b=cache[pair.alias];need(b&&b.kind==="regular"&&same(b.pin,f.pin)&&same(b.pin,pair.pin)&&same(b.metadata,f.metadata),"exact_pair");observed[name]={alias:pair.alias,pin:b.pin,metadata:b.metadata}}
else need(f.metadata[5]===1n,"original_single");
}
need(oldBytes===343508292n&&plan.total_bytes===oldBytes&&same(m.original_cache,{files:2268n,bytes:oldBytes,actual_two_name_pairs:observed,generated_names_are_also_fully_hashed:true}),"original_cache_join");
const lic=cache["git/checkouts/nucleo-425d994cd74b3654/4253de9/LICENSE"];
need(symlinks===1&&lic&&lic.kind==="regular"&&lic.pin.bytes===16725n&&lic.pin.sha256==="1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5","license_target");
need(r.content_bytes_twice===2n*total&&r.separate_future_preCargo_content_bytes===total&&r.three_pass_content_bytes_across_two_H===3n*total,"content_account");
for(const p of r.passes)need(p.complete===true&&p.entries===fileN&&p.directories===dirN&&p.logical_bytes===total,"pass_totals");
const io=r.io_before_result;
need(io.opens===io.closes&&io.walk_dir_opens===io.walk_dir_closes&&io.walk_scandir_opens===io.walk_scandir_closes&&io.walk_dir_live===0n&&io.cleanup_errors.length===0,"io_close");
need(io.requested_bytes<=28n*(1n<<30n)&&io.returned_bytes<=io.requested_bytes&&io.opens<=201000n&&io.read_calls<=500000n&&io.written_bytes<=128n*(1n<<20n),"io_caps");
need(keys(mf,["RESULT.json","TARGET_MANIFEST.json.gz"]),"MF_names");
for(const[name,row]of Object.entries(mf)){
const t=info[name],v=t.version.split(":").map(BigInt),st=[v[0],v[1],32768n|BigInt(t.mode),BigInt(t.metadata.uid),BigInt(t.metadata.gid),BigInt(t.metadata.link_count),v[2],v[3],v[4]];
need(same(row.metadata,st)&&row.pin.bytes===BigInt(t.size)&&row.pin.sha256===t.sha256&&row.path===t.path&&t.mode===384&&t.metadata.link_count===1,"MF_info");
}
need(same(r.target_manifest_gzip,mf["TARGET_MANIFEST.json.gz"])&&r.target_manifest_decoded.bytes===16425495n&&r.target_manifest_decoded.sha256==="2b831079b26185ff4dd8484414a64e6770cc11e45dfbfa3be7ced9e41c3a00a3","gzip_pins");
need(keys(r.written,["TARGET_MANIFEST.json.gz"])&&r.written["TARGET_MANIFEST.json.gz"].complete===true&&same(r.written["TARGET_MANIFEST.json.gz"].pin,mf["TARGET_MANIFEST.json.gz"].pin)&&same(r.written["TARGET_MANIFEST.json.gz"].metadata,mf["TARGET_MANIFEST.json.gz"].metadata),"written_prefix");
need(r.disk_after.last.aggregate_bytes-r.disk_before.last.aggregate_bytes===3302679n,"output_disk_delta");
need(r.source_publication==="14038e66fa1a0ebfa4c04ebdafea1374eb75b918"&&r.request_pin.bytes===30533n&&r.request_pin.sha256==="fd9b4b5cb036814106a1faac0e14e2eb9e3021dafe83e6fd4154450f8f81c5d1"&&r.old_target_path_unchanged===base+"/build_run_v2/target","request_source");
need(summary.warm_target.files===8&&summary.warm_target.directories===6&&summary.warm_target.bytes===354n&&Object.keys(m.roots.warm_target.files).every(x=>x==="CACHEDIR.TAG"||x.endsWith("/CACHEDIR.TAG")||x.endsWith("/.cargo-lock")||x.endsWith("/.cargo-build-lock")||x.endsWith("/.cargo-artifact-lock")),"current_empty_target");
for(const d of [r.disk_before,r.disk_after])need(d.last.complete===true&&d.last.first_error===null&&d.last.aggregate_bytes<=12n*(1n<<30n)&&d.sampled_not_atomic===true,"sampled_disk_bound");
return {complete:true,checks,summary,files:fileN,directories:dirN,logical_bytes:total,regular_inodes:inode.size,hardlink_groups:Object.keys(aliases).length,original_cache_files:2268,original_cache_bytes:oldBytes,previously_null_lengths:unknown,zero_new_Owner_compiler_model:true,target_compiler_artifacts_observed:0};
}
