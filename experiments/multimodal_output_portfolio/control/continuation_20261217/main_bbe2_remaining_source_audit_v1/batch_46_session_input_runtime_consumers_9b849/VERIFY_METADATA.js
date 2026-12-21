"use strict";
/* Metadata-only B46 receiver. Raw Rust/Python sources are opaque text.
 * No import, AST, source execution, H/native call, project test, or Git ref.
 * pinText is the separately frozen ordinary file-integrity helper.
 */
function verifyBatch46(input, blobs, pinText) {
  let checks = 0;
  const need = (condition, label) => {
    checks += 1;
    if (!condition) throw new Error("metadata check " + checks + ": " + label);
  };
  const seenPins = new Map();
  function admitted(pin) {
    need(pin && /^[0-9a-f]{40}$/.test(pin.git_blob), "Git identity");
    need(Number.isSafeInteger(pin.bytes) && pin.bytes >= 0, "byte count");
    need(/^[0-9a-f]{64}$/.test(pin.sha256), "SHA256 identity");
    const text = blobs[pin.git_blob];
    need(typeof text === "string", "full text available " + pin.git_blob);
    const actual = seenPins.get(pin.git_blob) || pinText(text);
    seenPins.set(pin.git_blob, actual);
    need(actual.bytes === pin.bytes && actual.sha256 === pin.sha256 &&
      actual.git_blob === pin.git_blob, "full bytes/hash/Git match " + pin.git_blob);
    return text;
  }
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const ident = x => ({path:x.path,git_blob:x.git_blob,bytes:x.bytes});
  const key = x => x.path + "\0" + x.git_blob + "\0" + x.bytes;
  function index(rows, property, label) {
    need(Array.isArray(rows), label + " array");
    const m = new Map();
    for (const r of rows) {
      need(r && typeof r[property] === "string", label + " key");
      need(!m.has(r[property]), label + " unique " + r[property]);
      m.set(r[property],r);
    }
    return m;
  }
  const docs = {};
  for (const p of input.documents) {
    need(!Object.hasOwn(docs,p.filename), "document unique");
    docs[p.filename] = admitted(p);
  }
  const external = {};
  for (const [k,p] of Object.entries(input.external))
    external[k] = JSON.parse(admitted(p));
  const get = name => {
    need(Object.hasOwn(docs,name), "document present " + name);
    return JSON.parse(docs[name]);
  };
  need(input.schema === "hepta-b46-metadata-input-v1", "input schema");
  need(input.project_source_execution === false && input.H_calls === 0 &&
    input.science_runs === 0 && input.ref_mutations === 0, "metadata-only boundary");
  need(input.source_commit === "9b849ab60cb26677831b3fcac409317093e9585e" &&
    input.source_tree === "87bc796d1993c52fb13ebd1a45edd7b0cc446af2", "fixed source");
  const tree = external.fixed_tree;
  need(tree.commit === input.source_commit && tree.root_tree === input.source_tree &&
    tree.complete === true, "fixed complete tree");
  const treeRows = tree.entries.filter(x=>x.type === "blob");
  const treeMap = index(treeRows,"path","fixed tree");
  need(treeRows.length === 12636, "fixed blob count");
  const manifest = get("SOURCE_IDENTITY_MANIFEST.json");
  const scope = get("FIXED_SCOPE_INPUT.json");
  const notes = get("SOURCE_READ_NOTES.json");
  const reads = get("COMPLETE_READ_LEDGER.json");
  const plan = get("RANGE_PLAN.final.json");
  const rejectedHistory = get("REJECTED_READ_HISTORY.json");
  const fetchLedger = get("SOURCE_FETCH_LEDGER.actual.json");
  const files = index(manifest.files,"path","manifest");
  const menu = index(scope.files,"path","scope");
  const noteMap = index(notes,"path","notes");
  const readMap = index(reads,"id","actual reads");
  const planMap = index(plan,"planned_id","range plan");
  const fetchMap = index(fetchLedger,"path","source fetch");
  const rawPins = index(input.sources,"path","raw inputs");
  need(files.size === 50 && menu.size === 50 && noteMap.size === 50 &&
    rawPins.size === 50 && fetchMap.size === 50, "fifty unique source paths");
  need(reads.length === 189 && plan.length === 189, "actual display and range counts");
  const split = text => text.match(/[^\n]*\n|[^\n]+$/g) || [];
  const sourceText = {}, lineLists = {};
  let totalBytes = 0, totalLines = 0;
  const classCounts = {};
  for (const [path,f] of files) {
    const t=treeMap.get(path), s=menu.get(path), n=noteMap.get(path), p=rawPins.get(path);
    need(t && t.sha === f.git_blob && t.size === f.bytes, "source in fixed tree");
    need(s && key(s) === key(f) && p && key(p) === key(f), "source/menu/input identity");
    const text = admitted(f);
    need(admitted(p) === text, "input source text");
    const lines = split(text);
    need(lines.length === f.lines, "source line count");
    sourceText[path] = text; lineLists[path] = lines;
    totalBytes += f.bytes; totalLines += lines.length;
    need(n && key(n) === key(f) && n.sha256 === f.sha256 && n.lines === f.lines,
      "whole-file note identity");
    need(n.semantic_read_complete === true && n.read_credit === 1 &&
      n.normal_fullfetch === true, "whole-file note credit");
    need(typeof n.semantic_summary_zh === "string" && n.semantic_summary_zh.length > 0 &&
      typeof n.product_chain_zh === "string" && n.product_chain_zh.length > 0,
      "semantic note and consumer statement present");
    classCounts[n.class] = (classCounts[n.class] || 0) + 1;
    const fr = fetchMap.get(path);
    need(fr && key(fr) === key(f) && fr.sha256 === f.sha256 && fr.normal_fullfetch === true,
      "normal source fetch record");
    const accepted = reads.filter(r=>r.path===path && r.read_credit===1)
      .sort((a,b)=>a.start_line-b.start_line);
    let next = 1, reconstructed = "";
    for (const r of accepted) {
      need(r.start_line === next, "complete ranges contiguous/no duplicate credit");
      next = r.end_line+1;
      reconstructed += lines.slice(r.start_line-1,r.end_line).join("");
    }
    need(next === f.lines+1 && reconstructed === text, "exact full-source range union");
    need(same(n.read_ids,accepted.map(r=>r.id)) &&
      same(n.read_ranges,accepted.map(r=>[r.start_line,r.end_line])), "note ranges exact");
  }
  need(totalBytes === 1293147 && totalLines === 34907 &&
    manifest.total_bytes === totalBytes && manifest.total_lines === totalLines,
    "source totals");
  need(classCounts.implementation_candidate === 38 &&
    classCounts.test_or_test_support_source === 12 &&
    Object.keys(classCounts).length === 2, "new semantic classes");
  let complete=0,rejected=0;
  for (const r of reads) {
    const p=planMap.get(r.planned_id);
    need(p && r.id === r.planned_id && r.path === p.path &&
      r.git_blob === p.git_blob && r.start_line === p.start_line &&
      r.end_line === p.end_line && r.range_bytes === p.range_bytes &&
      r.range_sha256 === p.range_sha256, "actual display equals fixed plan");
    const lines=lineLists[r.path], f=files.get(r.path);
    need(lines && r.git_blob === f.git_blob && r.start_line >= 1 &&
      r.start_line <= r.end_line && r.end_line <= lines.length, "range bounds/source");
    const rp = pinText(lines.slice(r.start_line-1,r.end_line).join(""));
    need(rp.bytes === r.range_bytes && rp.sha256 === r.range_sha256,
      "exact displayed source slice");
    need(r.complete_display_pending === false, "no pending display credit");
    if (r.read_credit === 1) {
      need(r.display_complete === true && r.display_rejected !== true, "accepted complete");
      complete += 1;
    } else {
      need(r.read_credit === 0 && r.display_complete === false &&
        r.display_rejected === true && typeof r.rejection_reason === "string",
        "actual rejected range zero credit");
      need(Array.isArray(r.replacement_ids) && r.replacement_ids.length === 1,
        "single exact whole-source replacement");
      const q=readMap.get(r.replacement_ids[0]);
      need(q && q.read_credit === 1 && q.path === r.path && q.git_blob === r.git_blob &&
        q.start_line === r.start_line && q.end_line === r.end_line &&
        q.range_bytes === r.range_bytes && q.range_sha256 === r.range_sha256,
        "replacement same source and range");
      rejected += 1;
    }
  }
  need(complete === 187 && rejected === 2, "full and rejected counts");
  need(same(rejectedHistory.whole_file_rejected,
    reads.filter(r=>r.read_credit===0)), "rejected history preserves raw records");
  const contextManifest=get("CONTEXT_SOURCE_MANIFEST.json");
  const contexts=get("CROSS_BATCH_CONTEXT_READS.json");
  const contextSources=index(contextManifest.files,"path","context sources");
  const contextInput=index(input.context_sources,"path","context inputs");
  need(contextSources.size === 5 && contextInput.size === 5 &&
    contexts.length === 18, "context menu");
  for(const [path,p] of contextSources) {
    need(p.current_batch_whole_file_credit === 0, "context no path credit");
    const q=contextInput.get(path);
    need(q && key(q) === key(p) && admitted(q) === admitted(p), "context exact full source");
    sourceText[path]=admitted(p);
    lineLists[path]=split(sourceText[path]);
  }
  const contextMap=index(contexts,"context_id","context display");
  let contextRejected=0,contextComplete=0;
  for(const r of contexts) {
    const text=lineLists[r.path].slice(r.start_line-1,r.end_line).join("");
    need(r.source_git === (files.get(r.path)||contextSources.get(r.path)).git_blob &&
      r.content === text, "context exact original source slice");
    const p=pinText(text);
    need(p.bytes===r.bytes && p.sha256===r.sha256 && p.git_blob===r.git_blob,
      "context slice identity");
    need(r.additional_path_credit === 0 && r.display_complete_pending === false,
      "context credit/pending boundary");
    if(r.display_rejected === true) {
      need(r.display_complete === false && typeof r.rejection_reason === "string",
        "context rejected original");
      const replacement=r.replacement_ids.map(id=>contextMap.get(id));
      let next=r.start_line, joined="";
      for(const q of replacement) {
        need(q && q.display_complete===true && q.path===r.path &&
          q.source_git===r.source_git && q.start_line===next, "context replacement order");
        next=q.end_line+1;joined+=q.content;
      }
      need(next===r.end_line+1 && joined===r.content, "context exact replacement union");
      contextRejected+=1;
    } else {
      need(r.display_complete===true, "context complete");contextComplete+=1;
    }
  }
  need(contextRejected===4 && contextComplete===14, "context display counts");
  const cov=get("CURRENT_COVERAGE.json"), prior=external.previous_B45_coverage;
  const formal=external.formal_B36_FIXED_COVERAGE, formalDD=external.formal_B36_DD25_COVERAGE;
  const all=index(cov.current_reviewed_files,"path","candidate coverage");
  const old=index(prior.current_reviewed_files,"path","previous coverage");
  const base=index(formal.current_reviewed_files,"path","formal fixed coverage");
  need(all.size===2293 && old.size===2243 && base.size===1793, "coverage sizes");
  for(const [path,r] of old) need(all.has(path) && key(all.get(path))===key(r),
    "all inherited path/blob identities unchanged");
  for(const [path,r] of base) need(old.has(path) && key(old.get(path))===key(r),
    "formal base contained exactly");
  for(const [path,r] of files) need(!old.has(path) && all.has(path) &&
    key(all.get(path))===key(r), "new paths unique in exact union");
  for(const [path,r] of all) {
    const t=treeMap.get(path);
    need(t && t.sha===r.git_blob && t.size===r.bytes, "entire candidate fixed tree");
  }
  need(cov.root_formally_accepted_at_delivery===1793 && cov.new_50_root_review_pending===true &&
    cov.current_reviewed_path_count===2293 && cov.same_blob_inherited_count===2243 &&
    cov.formal_inherited_count===1793 && cov.inherited_pending_root_count===450,
    "formal vs pending separation");
  need(cov.remaining_repository_unique_paths===12636-2293 &&
    cov.whole_repository_audit_complete===false && cov.repository_code_executed===false &&
    cov.tests_executed===false && cov.ref_updated===false, "remaining/execution boundaries");
  need(same(cov.new_full_read_files,notes), "new whole-file coverage equals notes");
  const pending=get("CLASSIFICATION_PENDING.json");
  need(pending.unresolved_classification_count===25 && pending.unresolved_paths.length===25 &&
    pending.new_unresolved_classification_count===0 && pending.exact_per_class_remaining===false &&
    same(pending.unresolved_paths,external.previous_B45_classification.unresolved_paths),
    "unresolved original classifications preserved");
  const dd=get("DD25_TRANSFER.json"), proof=external.dd25_tree_proof;
  need(proof.old_commit===input.source_commit && proof.new_commit===dd.source_commit &&
    proof.old_tree===input.source_tree && proof.new_tree===dd.source_tree &&
    proof.changed_leaf_blobs===4, "previously accepted tree-transition proof identity");
  need(dd.proof_git_blob===input.external.dd25_tree_proof.git_blob &&
    dd.formal_coverage_git_blob===input.external.formal_B36_DD25_COVERAGE.git_blob &&
    dd.formal_accepted===1795 && dd.ROOT_candidate_acceptance===false &&
    dd.current7e606_transfer===false, "DD25 proof reuse/formal boundary");
  need(same(dd.excluded_old_changed_blobs,
    external.previous_B45_DD25_transfer.excluded_old_changed_blobs) &&
    same(dd.included_original_accepted_DD25_changed_blobs,
    external.previous_B45_DD25_transfer.included_original_accepted_DD25_changed_blobs),
    "changed4 mapping preserved");
  const expectedDD=new Map([...all].map(([p,r])=>[p,ident(r)]));
  for(const r of dd.excluded_old_changed_blobs) {
    need(expectedDD.has(r.path) && key(expectedDD.get(r.path))===key(r),
      "old changed path excluded with exact identity");
    expectedDD.delete(r.path);
  }
  for(const r of dd.included_original_accepted_DD25_changed_blobs)
    expectedDD.set(r.path,ident(r));
  const actualDD=index(formalDD.current_reviewed_files.map(ident),"path","formal DD25");
  need(actualDD.size===1795, "formal DD25 size");
  for(const r of dd.same_blob_candidate_new_to_formal) {
    need(!actualDD.has(r.path), "DD25 addition unique");
    actualDD.set(r.path,ident(r));
  }
  need(actualDD.size===2293 && expectedDD.size===2293 &&
    dd.author_candidate_count===2293 && dd.fixed_candidate_count===2293 &&
    dd.same_blob_candidate_new_to_formal.length===498, "candidate DD25 exact size");
  for(const [path,r] of expectedDD)
    need(actualDD.has(path) && key(actualDD.get(path))===key(r), "candidate DD25 exact mapping");
  need(same(dd.this_batch_same_blob,manifest.files.map(ident)), "batch same-blob transfers");
  const next=get("NEXT_SCOPE_PLAN.json"), nextMap=index(next.files,"path","next scope");
  need(nextMap.size===50 && next.file_count===50 && next.total_bytes===620767 &&
    next.whole_file_semantic_credit_awarded===false, "next fixed unread menu");
  let nextBytes=0;
  for(const [path,r] of nextMap) {
    const t=treeMap.get(path);
    need(!all.has(path) && t && t.sha===r.git_blob && t.size===r.bytes,
      "next unread exact fixed source");
    nextBytes+=r.bytes;
  }
  need(nextBytes===620767, "next byte total");
  const boundaries=get("OBSERVATION_BOUNDARIES.json");
  need(boundaries.project_tests_run===0 && boundaries.H_calls===0 &&
    boundaries.ref_mutations===0 && boundaries.scientific_or_native_results_new===0 &&
    boundaries.local_exact===false && boundaries.whole_repository_complete===false,
    "observation boundaries retained");
  return {
    schema:"hepta-b46-author-metadata-result-v1",normal:true,checks,
    source_commit:input.source_commit,source_tree:input.source_tree,
    source_files:50,source_bytes:totalBytes,source_lines:totalLines,
    displayed_attempts:189,complete_segments:complete,rejected_segments:rejected,
    rejected_credit:0,pending_displays:0,
    context_attempts:18,context_complete:contextComplete,context_rejected:contextRejected,
    context_new_path_credit:0,source_fetches:50,
    inherited_candidate:2243,new_unique:50,fixed_candidate:2293,
    DD25_candidate:2293,formal_fixed:1793,formal_DD25_snapshot:1795,
    next_unread_files:50,next_unread_bytes:nextBytes,
    classification_unresolved:25,full_repository_complete:false,
    project_or_science_or_native_execution:false,H_calls:0,ref_mutations:0,
    author_metadata_only:true,independent_ROOT_acceptance:false,
    limitation:"Metadata consistency verifies exact bytes, actual recorded ranges and set identities; it does not independently establish semantic understanding or runtime correctness.",
    distinct_full_text_pins_verified:seenPins.size
  };
}

