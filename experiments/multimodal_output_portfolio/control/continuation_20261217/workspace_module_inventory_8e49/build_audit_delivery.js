// Metadata-only audit assembly. No Cargo, candidate import, build or experiment.
const fs = require('fs');
const cp = require('child_process');
const crypto = require('crypto');
const path = require('path');
const dir = __dirname;
const repo = '/tmp/hepta-ndu-20261217-checkout';
const ref = '8e49e8b6d8ce994d898e19e336b2aa9c6884374c';
const read = name => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
const write = (name, value) => fs.writeFileSync(path.join(dir, name), JSON.stringify(value, null, 2) + '\n');
const digest = (algorithm, raw) => crypto.createHash(algorithm).update(raw).digest('hex');
const identity = raw => ({bytes: raw.length, sha256: digest('sha256', raw), git_blob: digest('sha1', Buffer.concat([Buffer.from('blob ' + raw.length + '\0'), raw]))});
const derived = read('derived_files.json');
const manifests = read('cargo_inventory.json');
const entries = read('module_entry_surface.json');
const registry = read('module_registry_crosswalk.json');
const fileByPath = new Map(derived.files.map(f => [f.path, f]));
const getRaw = sha => cp.execFileSync('git', ['show', sha], {cwd: repo, maxBuffer: 4 << 20});
const lineCount = raw => {const s = raw.toString('utf8'); return s.split('\n').length - Number(s.endsWith('\n'));};
const source = (f, scope) => {const raw = getRaw(f.sha); const id = identity(raw); if(id.git_blob !== f.sha) throw Error(f.path + ' identity'); return {path:f.path, ...id, line_count:lineCount(raw), ...scope};};
const fullShas = fs.readFileSync(path.join(dir, 'full_read_sources.txt'), 'utf8').trim().split('\n');
const full = fullShas.map((sha, i) => {
  const rows = derived.files.filter(f => f.sha === sha);
  if(rows.length !== 1) throw Error('ambiguous or missing full read ' + sha);
  return source(rows[0], {id:'S' + String(i+1).padStart(2,'0'), reviewer:'repo_audit', read_scope:'full_file_semantic_read', source_kind:/\.(rs|py)$/.test(rows[0].path)?'code':'document'});
});
const partialSpecs = [
  ['codex-rs/hepta-plasticity/src/generator_v3.rs', [[1,746]], 'Entire production body read; cfg(test) body after this range not read.'],
  ['codex-rs/hepta-agentd/src/runtime.rs', [[62,125]], 'Actual owner composition excerpt, not the complete daemon.'],
  ['codex-rs/hepta-bellman-operator/src/dataset_bound.rs', [[60,128]], 'Verified world-model ingress and forwarding, not the complete wrapper file.'],
  ['codex-rs/hepta-shadow-qualification/src/lane_e_closure_tests.rs', [[395,455]], 'Actual qualification consumer excerpt; no test execution.']
];
const partial = partialSpecs.map(([p,ranges,note])=>source(fileByPath.get(p),{reviewer:'repo_audit',read_scope:'selected_ranges',ranges,note}));
const delegatedShas = ['84a4e816121e2534a000906ba3a2c56993284bf1','d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22','556313af114ccfcc3e1215f4da8cd20529f9ae24','e5d070ea8162e98353961aa133636c5d965bbfdc','31948d161bbbb548f05da562518762b66b537b2c'];
const delegated = delegatedShas.map(sha=>source(derived.files.find(f=>f.sha===sha),{reviewer:'control_theory',read_scope:'full_file_semantic_read_by_named_agent',review_blob:'ad183d3547bff5b65045700b718bb39a16bbfd16',repo_audit_independently_full_read:fullShas.includes(sha)}));
const ledger = {schema:'fixed-main-actual-reading-ledger-v1',fixed_main:ref,counts:{repo_audit_full_files:full.length,repo_audit_full_code:full.filter(x=>x.source_kind==='code').length,repo_audit_full_documents:full.filter(x=>x.source_kind==='document').length,full_file_bytes:full.reduce((s,x)=>s+x.bytes,0),full_file_lines:full.reduce((s,x)=>s+x.line_count,0),partial_files:partial.length,delegated_full_files:delegated.length,delegated_additional_unique_files:delegated.filter(x=>!x.repo_audit_independently_full_read).length},full,partial,delegated,prior_scope_reused:[{blob:'ca2c92e42ef01f7ef232cef249a8b52be4662063',scope:'Old 54-source modality-order search and selected boundary audit, not 54 new full reads.'},{blob:'56beb24610350a14a2ec8f6321d7e3d9ac24527d',scope:'Old 20-source integration audit with its original full/partial scopes; not re-counted here.'},{blob:'604314097167e3cc44d45ef6b2efc9b7e531d4f1',scope:'MAIN_AND_PROGRAM_STATUS snapshot, separate research results and fixed-main audit.'},{blob:'e013dcc0d7bf4118f61612c75f9d7319f7d0f0c5',scope:'Independent status review restricted to its HIA/natural-asset-admission sections; not blanket review of this new audit.'}],execution:{metadata_hashing:true,tomllib_manifest_parse:true,Cargo:false,Rust_AST:false,build:false,test:false,fit:false,candidate_import:false,scientific:false,H:false,refs:false}};
write('source_reading_ledger.json',ledger);
const hepta=manifests.manifests.filter(m=>m.hepta_member);
const heptaNames=new Set(hepta.map(m=>m.package.name));
const rows=hepta.map(m=>{const prefix=m.manifest.slice(0,-'Cargo.toml'.length);return {package:m.package.name,manifest:m.manifest,manifest_blob:m.git_blob,rust_file_count:m.rust_file_count_under_prefix,entry_files:m.entry_path_candidates.map(e=>e.path),declared_hepta_dependencies:[...new Set(m.dependencies.filter(d=>heptaNames.has(d.package)).map(d=>d.package))].sort(),full_read_paths:full.filter(f=>f.path.startsWith(prefix)).map(f=>f.path),partial_read_paths:partial.filter(f=>f.path.startsWith(prefix)).map(f=>f.path),delegated_full_paths:delegated.filter(f=>f.path.startsWith(prefix)).map(f=>f.path)};});
const registryFlags=registry.modules.reduce((a,x)=>{if(x.production_implementation)a.push(x.module);return a;},[]);
const summary={schema:'fixed-main-workspace-coverage-summary-v1',fixed_main:ref,root_tree:derived.derivation.root_tree,scope:'Complete manifest/path metadata; selected semantic reads. Not a whole-file audit of every module or resolved feature/call graph.',counts:{fixed_file_paths:derived.files.length,all_Cargo_manifests:manifests.manifests.length,workspace_members:manifests.counts.workspace_members,hepta_workspace_members:hepta.length,declared_dependency_edges:manifests.counts.declared_dependency_edges,rust_paths_under_hepta_members:hepta.reduce((s,m)=>s+m.rust_file_count_under_prefix,0),entry_files:entries.entries.length,lexical_module_declarations:entries.entries.reduce((s,e)=>s+e.modules.length,0),registry_modules:registry.modules.length,registry_production_true:registryFlags,actual_semantic_reading:ledger.counts},hepta_members:rows,registry_semantics:'All forty roots are recorded present. Registry readiness flags and path presence are declarations/metadata, not independently established runtime activation or production acceptance.',registry_inconsistency:{module:'cognitive.store',flag:true,narrative:'The same row says production_implementation remains false until exact candidate execution and external bootstrap evidence are current.'},mechanical_source_files:['derived_files.json','cargo_inventory.json','module_entry_surface.json','module_registry_crosswalk.json','related_nonworkspace_paths.json'],external_repo_boundary:'The separate Hepta repository HIA compiler audit is not silently included in this hepta-private-ci fixed tree.'};
write('workspace_coverage_summary.json',summary);
const canonicalPaths=JSON.stringify(derived.files.map(f=>[f.path,f.mode,f.sha]).sort((a,b)=>a[0].localeCompare(b[0],'en')))+'\n';
fs.writeFileSync(path.join(dir,'fixed_file_index.json'),canonicalPaths);
write('fixed_tree_derivation.json',{schema:'fixed-tree-reconstruction-v1',original_inventory_blob:derived.original_inventory_blob,derivation:derived.derivation,complete_result_file_count:derived.files.length,complete_index_identity:identity(Buffer.from(canonicalPaths)),all_directory_shas_claimed:false,current_total_file_bytes_claimed:false,method:'Apply the complete 22-file compare delta (six added, no removals/renames) to the old complete ce719 path/blob inventory. Preserve exact current blobs; do not copy old aggregate byte or directory counts onto the new head.'});
const compactManifests=JSON.stringify(manifests)+'\n';fs.writeFileSync(path.join(dir,'cargo_inventory.compact.json'),compactManifests);
const compactEntries=JSON.stringify(entries)+'\n';fs.writeFileSync(path.join(dir,'module_entry_surface.compact.json'),compactEntries);
const table=['# 52 个 Hepta workspace crate：完整声明盘点','', '固定 ref：`'+ref+'`。依赖为 Cargo 声明的去重 Hepta 包名，保留 build/dev/target 原边见 JSON；不是实际动态调用图。全文栏只计本轮 repo_audit，另外的 control_theory 全读见账本。','', '| Crate | Rust 路径 | 入口数 | 本轮全文 / 部分文件 | 声明 Hepta 依赖 |','|---|---:|---:|---|---|'];
for(const r of rows)table.push('| `'+r.manifest.replace('/Cargo.toml','')+'` | '+r.rust_file_count+' | '+r.entry_files.length+' | '+r.full_read_paths.length+' / '+r.partial_read_paths.length+' | '+(r.declared_hepta_dependencies.map(x=>x.replace('codex-hepta-','')).join(', ')||'无')+' |');
table.push('','未列为全文的 crate 仍已完成 manifest 身份、包/feature/target/dependency 元数据和入口声明盘点，不能据此称其全部源文件已审。','');fs.writeFileSync(path.join(dir,'WORKSPACE_CRATE_INDEX_ZH.md'),table.join('\n'));
const refs=full.map(f=>'['+f.id+']: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/'+ref+'/'+f.path).join('\n')+'\n';fs.writeFileSync(path.join(dir,'source_references.md'),refs);
console.log(JSON.stringify({reading:ledger.counts,inventory:summary.counts,compact_manifests_bytes:Buffer.byteLength(compactManifests),compact_entries_bytes:Buffer.byteLength(compactEntries),file_index_bytes:Buffer.byteLength(canonicalPaths)}));
