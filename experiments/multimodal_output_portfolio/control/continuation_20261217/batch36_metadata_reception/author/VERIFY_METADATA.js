// Pure metadata verifier. Rust/Python source is inert text: no import, AST, compilation or execution.
// Caller supplies the already pinned ordinary file-integrity helper pinText.
function verifyB36Metadata(data, pinText) {
  let checks = 0;
  function need(ok, why) { checks += 1; if (!ok) throw new Error(why); }
  function eq(a,b) { return JSON.stringify(a) === JSON.stringify(b); }
  function unique(rows, field, label) {
    const m = new Map();
    for (const r of rows) { need(!m.has(r[field]), label + " duplicate " + r[field]); m.set(r[field], r); }
    return m;
  }
  function checkText(x, label) {
    need(x && typeof x.content === "string", label + " content");
    const p = pinText(x.content);
    need(p.bytes === x.bytes, label + " bytes");
    need(p.sha256 === x.sha256, label + " sha256");
    need(p.git_blob === x.git_blob, label + " git blob");
  }
  for (const [key,x] of Object.entries(data.inputs)) checkText(x, "input " + key);
  for (const [key,x] of Object.entries(data.docs)) {
    checkText(x, "doc " + key);
    need(x.normal_full_fetch === true && x.full_text_equal === true, "normal full readback " + key);
    need(x.local_exact === false && x.local_materialization_pending === true, "no invented local file " + key);
  }
  function input(name) { return JSON.parse(data.inputs[name].content); }
  function doc(name) { need(Boolean(data.docs[name]), "missing doc " + name); return JSON.parse(data.docs[name].content); }
  const fixedCommit = "9b849ab60cb26677831b3fcac409317093e9585e";
  const fixedTree = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
  const tree = input("fixed_tree"), prior = input("prior_coverage"), formal = input("formal_fixed_coverage");
  const livePrior = input("formal_dd25_coverage"), transition = input("dd25_tree_proof");
  const scope = input("scope"), snapshot = input("progress_6"), initialPlan = input("range_plan");
  need(tree.commit === fixedCommit && tree.root_tree === fixedTree && tree.complete === true, "fixed tree context");
  const full = unique(tree.entries, "path", "tree");
  const blobs = tree.entries.filter(x=>x.type === "blob");
  need(blobs.length === 12636 && tree.entries.filter(x=>x.type === "tree").length === 1671, "fixed tree population");
  need(scope.source_commit === fixedCommit && scope.source_tree === fixedTree && scope.files.length === 50, "fixed menu");
  need(snapshot.part === 6 && snapshot.scope_git_blob === data.inputs.scope.git_blob, "snapshot context");
  need(snapshot.notes.length === 50 && snapshot.reads.length === 104 && snapshot.rejected.length === 2, "snapshot population");
  need(data.inputs.progress_6.git_blob === "1093d86d8715834d7019dd2f220771013e491edd", "canonical semantic snapshot");
  const noteDoc = doc("SOURCE_READ_NOTES.json"), manifest = doc("SOURCE_IDENTITY_MANIFEST.json");
  const ledger = doc("COMPLETE_READ_LEDGER.json"), rejected = doc("REJECTED_READ_LEDGER.json");
  const supplement = doc("RANGE_PLAN.supplement.json");
  need(eq(ledger.rows, snapshot.reads), "preserve actual read rows");
  need(eq(rejected.rows, snapshot.rejected), "preserve actual rejected rows");
  need(eq(supplement.new_planned_ranges, snapshot.supplemental_ranges), "preserve replacement plan");
  need(initialPlan.length === 102 && supplement.new_planned_ranges.length === 2, "planned display counts");
  const plans = unique(initialPlan.concat(supplement.new_planned_ranges), "planned_id", "plan");
  const rows = unique(ledger.rows, "id", "read");
  const notes = unique(noteDoc.files, "path", "note");
  const originals = unique(snapshot.notes, "path", "snapshot note");
  const manifests = unique(manifest.files, "path", "manifest");
  const menu = unique(scope.files, "path", "menu");
  need(notes.size === 50 && manifests.size === 50 && Object.keys(data.sources).length === 50, "source map counts");
  const accepted = ledger.rows.filter(x=>x.read_credit === 1);
  const declined = ledger.rows.filter(x=>x.read_credit === 0);
  need(accepted.length === 102 && declined.length === 2, "accepted/rejected display counts");
  let totalBytes = 0, totalLines = 0, acceptedBytes = 0;
  const classCounts = {};
  for (const [path,n] of notes) {
    const s = data.sources[path], m = manifests.get(path), f = full.get(path), old = originals.get(path), planned = menu.get(path);
    need(Boolean(s && m && f && old && planned), "all identities " + path);
    checkText(s, "source " + path);
    need(f.type === "blob" && f.sha === s.git_blob && f.size === s.bytes, "fixed source tree " + path);
    need(n.git_blob === s.git_blob && n.sha256 === s.sha256 && n.bytes === s.bytes, "note identity " + path);
    need(m.git_blob === s.git_blob && m.sha256 === s.sha256 && m.bytes === s.bytes, "manifest identity " + path);
    need(planned.git_blob === s.git_blob && planned.bytes === s.bytes, "scope source identity " + path);
    need(n.semantic_read_complete === true && n.read_credit === 1, "source semantic status " + path);
    need(n.previous_unfrozen_report_not_extra_credit === true, "single credit " + path);
    need(n.local_exact === false && m.local_exact === false, "local truth " + path);
    need(n.hepta === false && m.hepta === false && !path.startsWith("codex-rs/hepta-"), "Hepta count " + path);
    need(n.semantic_summary_zh === old.semantic_summary_zh && eq(n.key_ranges, old.key_ranges), "preserve semantic note " + path);
    need(n.class === old.class && eq(n.read_ids, old.read_ids) && eq(n.read_ranges, old.read_ranges), "preserve note credit " + path);
    const lines = s.content.match(/[^\n]*\n|[^\n]+$/g) || [];
    need(lines.length === n.lines && n.lines === m.lines && n.lines === old.lines, "line count " + path);
    const rr = accepted.filter(x=>x.path === path).sort((a,b)=>a.start_line-b.start_line);
    let cursor = 1, joined = "";
    for (const r of rr) {
      need(r.start_line === cursor && r.end_line >= r.start_line, "contiguous accepted ranges " + path);
      need(r.display_complete === true && r.complete_display_pending === false, "complete displayed range " + r.id);
      need(r.git_blob === s.git_blob && r.evidence_origin === "new_normal_display_after_cache_loss", "read context " + r.id);
      const part = lines.slice(r.start_line-1, r.end_line).join(""), p = pinText(part);
      need(p.bytes === r.range_bytes && p.sha256 === r.range_sha256, "accepted substring identity " + r.id);
      joined += part; acceptedBytes += p.bytes; cursor = r.end_line + 1;
    }
    need(cursor === lines.length + 1 && joined === s.content, "full EOF coverage " + path);
    need(eq(rr.map(x=>x.id), n.read_ids) && eq(rr.map(x=>[x.start_line,x.end_line]), n.read_ranges), "note-to-read map " + path);
    totalBytes += s.bytes; totalLines += lines.length;
    classCounts[n.class] = (classCounts[n.class] || 0) + 1;
  }
  need(totalBytes === 418691 && totalLines === 11125 && acceptedBytes === totalBytes, "full source totals");
  need(eq(classCounts, {implementation_candidate:43,classification_pending_original_contract:2,test_or_test_support_source:5}), "known classes and pending");
  for (const r of ledger.rows) {
    const p = plans.get(r.id);
    need(Boolean(p) && r.id === r.planned_id, "display plan identity");
    for (const key of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])
      need(r[key] === p[key], "read matches planned " + key);
    need(r.complete_display_pending === false, "no pending display");
    need(r.read_credit === 0 || r.read_credit === 1, "credit binary");
    const ls = data.sources[r.path].content.match(/[^\n]*\n|[^\n]+$/g) || [];
    const q = pinText(ls.slice(r.start_line-1, r.end_line).join(""));
    need(q.bytes === r.range_bytes && q.sha256 === r.range_sha256, "all displayed slice metadata");
  }
  for (const r of rejected.rows) {
    const original = rows.get(r.id);
    need(eq(r, original), "rejected original row exact");
    need(r.read_credit === 0 && r.display_complete === false, "rejected zero credit");
    need(typeof r.reason === "string" && r.reason.includes("truncated"), "actual rejection reason");
    need(r.replacement_ids.length === 1, "replacement count");
    const replacement = rows.get(r.replacement_ids[0]);
    need(replacement && replacement.replaces === r.id && replacement.read_credit === 1 && replacement.display_complete === true, "completed replacement");
    for (const key of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])
      need(replacement[key] === r[key], "replacement exact range " + key);
  }
  const cov = doc("CURRENT_COVERAGE.json"), cls = doc("CLASSIFICATION_PENDING.json");
  const priorMap = unique(prior.current_reviewed_files, "path", "prior"), formalMap = unique(formal.current_reviewed_files,"path","formal");
  const currentMap = unique(cov.current_reviewed_files,"path","current");
  need(priorMap.size === 1743 && formalMap.size === 1643 && currentMap.size === 1793, "coverage populations");
  need(cov.source_commit === fixedCommit && cov.source_tree === fixedTree, "coverage fixed context");
  need(cov.root_formally_accepted_at_delivery === 1643 && cov.inherited_pending_root_count === 100, "formal/pending separation");
  need(cov.new_50_root_review_pending === true && cov.whole_repository_audit_complete === false, "not premature accepted/full repo");
  need(cov.prior_coverage_git_blob === data.inputs.prior_coverage.git_blob, "prior coverage pin");
  need(cov.prior_root_review_git_blob === data.inputs.formal_root_review.git_blob, "formal ROOT receipt pin");
  for (const [path,x] of priorMap) {
    need(eq(x,currentMap.get(path)), "preserve inherited full record " + path);
    const t=full.get(path); need(t && t.type==="blob" && t.sha===x.git_blob && t.size===x.bytes, "prior exact fixed blob " + path);
  }
  for (const [path,x] of formalMap) {
    const p=priorMap.get(path);
    need(p && p.git_blob===x.git_blob && p.bytes===x.bytes, "formal accepted subset " + path);
  }
  for (const [path,n] of notes) {
    need(!priorMap.has(path), "new path is distinct " + path);
    const x=currentMap.get(path);
    need(x && x.git_blob===n.git_blob && x.bytes===n.bytes, "new source union " + path);
  }
  need(cov.remaining_repository_unique_paths === 12636-currentMap.size && cls.exact_remaining_unique_paths === 10843, "exact remaining path count");
  need(cls.unresolved_classification_count === 2 && cls.further_unallocated_class_decrements === 2, "unallocated classes");
  const pending=cls.unresolved_paths.map(x=>x.path).sort();
  need(eq(pending,["qa/ndu-grounded-generation/capability_gate.py","qa/ndu-grounded-generation/cohort_firewall.py"]), "exact pending class paths");
  const rem={...prior.remaining_repository_class_counts};rem.implementation_candidate-=43;rem.test_or_test_support_source-=5;
  need(eq(rem,cov.remaining_repository_class_counts_partial) && eq(rem,cls.remaining_class_counts_after_only_48_known_decrements), "known-only class subtraction");
  need(Object.values(rem).reduce((a,b)=>a+b,0)===10845 && cov.unallocated_class_decrements===2, "partial class arithmetic");
  need(cov.exact_per_class_remaining===false && cls.claim_exact_per_class_remaining===false, "no invented exact classes");
  need(eq(cov.remaining_hepta_class_counts,prior.remaining_hepta_class_counts) && eq(cov.hepta_directory_counts,prior.hepta_directory_counts), "zero Hepta addition");
  const liveDoc=doc("DD25_TRANSFER_CANDIDATE.json"), changes=transition.levels.flatMap(x=>x.changed||[]).filter(x=>x.old.type==="blob");
  need(transition.old_commit===fixedCommit && transition.old_tree===fixedTree && transition.changed_leaf_blobs===4 && transition.new_or_removed_paths===0, "tree delta context");
  need(changes.length===4 && liveDoc.source_commit===transition.new_commit && liveDoc.source_tree===transition.new_tree, "live context");
  const changedMap=unique(changes,"path","changed");
  const liveMap=unique(livePrior.current_reviewed_files,"path","formal live");
  need(liveMap.size===1645 && livePrior.root_review_pending===false, "formal live accepted");
  for(const [path,x]of liveMap) {
    const c=changedMap.get(path),t=full.get(path);
    need(t && x.git_blob===(c?c.new.sha:t.sha) && x.bytes===(c?c.new.size:t.size), "live prior blob "+path);
  }
  const expectedTransfers=[...currentMap.values()].filter(x=>!formalMap.has(x.path));
  const transferMap=unique(liveDoc.new_same_blob_candidates,"path","candidate transfer");
  need(expectedTransfers.length===150 && transferMap.size===150, "live transfer count");
  for(const x of expectedTransfers) {
    const y=transferMap.get(x.path);need(y&&y.git_blob===x.git_blob&&y.bytes===x.bytes,"transfer identity");
    need(!changedMap.has(x.path)&&!liveMap.has(x.path),"unchanged distinct live transfer");
    liveMap.set(x.path,y);
  }
  need(liveMap.size===1795 && liveDoc.candidate_reviewed_path_count===1795 && liveDoc.root_formally_accepted_at_delivery===1645 && liveDoc.root_acceptance_pending===true,"live candidate/formal separation");
  const next=doc("NEXT_SCOPE_PLAN.json"), nextMap=unique(next.files,"path","next");
  need(nextMap.size===50 && next.source_commit===fixedCommit && next.source_tree===fixedTree && next.source_semantics_unread===true,"next scope");
  let nextBytes=0;
  for(const [path,x]of nextMap) {
    const t=full.get(path);need(t&&t.type==="blob"&&t.sha===x.git_blob&&t.size===x.bytes,"next fixed identity");
    need(!currentMap.has(path),"next not already read");nextBytes+=x.bytes;
  }
  need(nextBytes===378993 && next.total_bytes===378993,"next bytes");
  const patchDoc=doc("PATCH_IDENTITIES.json");
  need(patchDoc.changes.length===2 && patchDoc.patch_applied===false && patchDoc.project_source_executed===false,"static patch status");
  const patch=data.docs["MINIMAL_FIX.patch"].content.split("\n"); if(patch[patch.length-1]==="")patch.pop();
  let at=0,hunks=0,patched=0;
  while(at<patch.length) {
    const head=/^diff --git a\/(.+) b\/(.+)$/.exec(patch[at++]);need(head&&head[1]===head[2],"diff header");
    const path=head[1];need(patch[at++]==="--- a/"+path && patch[at++]==="+++ b/"+path,"diff filenames");
    const h=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(patch[at++]);need(h,"one explicit hunk");
    const original=data.sources[path].content.split("\n");need(original.pop()==="","source final newline");
    const begin=Number(h[1])-1;let cursor=begin,oldCount=0,newCount=0;const output=original.slice(0,begin);
    need(Number(h[3])-1===begin,"same pre-hunk position");
    while(at<patch.length&&!patch[at].startsWith("diff --git ")) {
      const line=patch[at++],kind=line.slice(0,1),body=line.slice(1);
      need(kind===" "||kind==="-"||kind==="+","ordinary patch line");
      if(kind!=="+" ){need(original[cursor]===body,"exact hunk preimage");cursor+=1;oldCount+=1;}
      if(kind!=="-"){output.push(body);newCount+=1;}
    }
    need(oldCount===Number(h[2])&&newCount===Number(h[4]),"hunk line counts");
    output.push(...original.slice(cursor));const post=output.join("\n")+"\n",name="proposed/"+path;
    need(data.docs[name] && post===data.docs[name].content,"postimage exact hunk reconstruction");
    const meta=patchDoc.changes.find(x=>x.path===path);
    need(meta&&meta.preimage.git_blob===data.sources[path].git_blob&&meta.postimage.git_blob===data.docs[name].git_blob,"patch identity mapping");
    hunks+=1;patched+=1;
  }
  need(hunks===2&&patched===2,"only two hunks");
  const p1="tools/hcsn/identified_content_r13_20261101/native/core.rs",p2="tools/hcsn/learned_native_r19_20261102/main.rs";
  need(data.docs["proposed/"+p1].content===data.sources[p1].content.replace("    if (mass - 1.0).abs() > MASS_TOLERANCE {","    if !mass.is_finite() || (mass - 1.0).abs() > MASS_TOLERANCE {"),"only finite aggregate guard");
  need(data.docs["proposed/"+p2].content===data.sources[p2].content.replace("        let p: Vec<_> = line.split_whitespace().collect();\n","        let p: Vec<_> = line.split_whitespace().collect();\n        ensure(!p.is_empty(), \"empty tape record\")?;\n"),"only empty-record Result guard");
  const applicable=tree.entries.filter(x=>x.type==="blob"&&x.path.endsWith("AGENTS.md")&&[p1,p2].some(p=>x.path==="AGENTS.md"||p.startsWith(x.path.slice(0,-"AGENTS.md".length))));
  need(applicable.length===1&&applicable[0].path==="AGENTS.md"&&applicable[0].sha===data.inputs.root_agents.git_blob,"exact root AGENTS applicability");
  need(cov.repository_code_executed===false&&cov.tests_executed===false&&cov.ref_updated===false,"execution boundaries");
  return {schema:"hepta-batch36-author-pure-metadata-validation-v1",passed:true,checks,source_files:50,source_bytes:totalBytes,source_lines:totalLines,accepted_complete_segments:102,rejected_zero_credit_segments:2,complete_replacements:2,formal_fixed_paths:1643,fixed_candidate_paths:1793,formal_dd25_paths:1645,dd25_candidate_paths:1795,unresolved_classification_count:2,next_files:50,next_bytes:378993,patch_hunks:2,postimages:2,metadata_only:true,semantic_judgment_automatically_proven:false,root_acceptance:false,source_or_science_execution:false,tests_executed:false,h_called:false,refs_updated:false,local_files_materialized:false};
}

