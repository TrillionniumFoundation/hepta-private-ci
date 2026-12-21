function compareInputs(oldText, newText) {
  const old = JSON.parse(oldText), now = JSON.parse(newText);
  const differences = [];
  function walk(a,b,path) {
    if (JSON.stringify(a) === JSON.stringify(b)) return;
    if (a !== null && b !== null && typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) {
      for (const k of [...new Set([...Object.keys(a),...Object.keys(b)])].sort()) walk(a[k],b[k],path ? path+"."+k : k);
    } else differences.push({path, old:a === undefined ? null : a, new:b === undefined ? null : b, old_present:a !== undefined,new_present:b !== undefined});
  }
  walk(old,now,"");
  const unchanged = ["menu","budget","runtime","selection","checkpoint","original_bundle","bank_root","bank_manifest","bank_root_normal","baseline_assessment","baseline_trees","anchor_provenance","train_ids","eval_ids"];
  for(const key of unchanged) if(JSON.stringify(old[key]) !== JSON.stringify(now[key])) throw Error("changed fixed field "+key);
  const sourceRows = Object.keys(now.sources).map(name => {
    const a = old.sources[name], b = now.sources[name];
    const changed = name === "signed_kappa_restoration.py" || name === "run_signed_kappa_restoration.py";
    if(!a || b.path !== now.task_root+"/source/"+name) throw Error("bad source identity "+name);
    if(!changed && (a.bytes!==b.bytes||a.sha256!==b.sha256||a.git_blob!==b.git_blob)) throw Error("changed inherited source "+name);
    return {name, scientific_source_changed:changed, new_bytes:b.bytes, git_blob:b.git_blob, sha256_declared_in_input:b.sha256};
  });
  const a = old.native_reuse_binding, b=now.native_reuse_binding;
  if(a.bytes!==b.bytes||a.sha256!==b.sha256||a.git_blob!==b.git_blob) throw Error("native binding changed");
  const phaseTotal=Object.values(now.implementation.phase_entries).reduce((a,b)=>a+b,0);
  if(phaseTotal!==214 || now.implementation.complete_boundary_events!==phaseTotal*2 || now.implementation.boundary_event_capacity!==512) throw Error("phase counts");
  return {normal:true,kind:"JSON and literal source identity metadata only", unchanged_sections:unchanged,
    unchanged_inherited_sources:10,source_rows:sourceRows,native_binding_same_bytes:true,
    phase_spans:phaseTotal,boundary_events:phaseTotal*2,observer_snapshot_calls_on_complete_normal_path:phaseTotal*2+2,
    full_differences:differences,scientific_execution:0,source_imports:0,H_calls:0,ref_writes:0};
}
