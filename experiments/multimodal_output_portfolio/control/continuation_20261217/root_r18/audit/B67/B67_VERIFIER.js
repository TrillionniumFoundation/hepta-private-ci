/* Static-only B67 verifier. Supply the exact normal Git objects.
 * This performs JavaScript integrity/identity/range/predicate checks.
 * It does not import/run Python, SQL, Rust, Git commands or native tests.
 * Hashes are used solely for ordinary content integrity/interoperability.
 */
function verifyB67(I, P) {
  const checks = [];
  function check(ok, id, detail) {
    checks.push({ id, passed: !!ok, ...(detail === undefined ? {} : { detail }) });
    if (!ok) throw Error("B67 verification failed: " + id);
  }
  function equal(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
  function canonical(v) {
    if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
    if (v && typeof v === "object") return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + canonical(v[k])).join(",") + "}";
    return JSON.stringify(v);
  }
  function bytesConcat(parts) {
    const n = parts.reduce((s, p) => s + p.length, 0), result = new Uint8Array(n);
    let offset = 0; for (const p of parts) { result.set(p, offset); offset += p.length; }
    return result;
  }
  function gitNameCompare(a, b) {
    const x = I.utf8(a.path + (a.type === "tree" ? "/" : ""));
    const y = I.utf8(b.path + (b.type === "tree" ? "/" : ""));
    for (let i = 0; i < Math.min(x.length,y.length); i++) if (x[i] !== y[i]) return x[i]-y[i];
    return x.length-y.length;
  }
  function treeHash(t) {
    const entries = [...t.tree].sort(gitNameCompare);
    const parts = entries.map(e => bytesConcat([
      I.utf8(e.mode.replace(/^0+/, "") + " " + e.path + "\0"),
      new Uint8Array(e.sha.match(/../g).map(h => parseInt(h,16)))
    ]));
    const raw = bytesConcat(parts);
    return I.sha1(bytesConcat([I.utf8("tree " + raw.length + "\0"), raw]));
  }
  check(P.scope.source_commit === "9b849ab60cb26677831b3fcac409317093e9585e", "fixed_commit");
  check(P.scope.source_tree === "87bc796d1993c52fb13ebd1a45edd7b0cc446af2", "fixed_tree");
  check(P.readset.file_count === 50 && P.scope.files.length === 50 && P.sources.length === 50, "fifty_records");
  check(P.readset.formal_new_coverage_awarded === 0, "no_self_awarded_formal_coverage");
  check(P.readset.H_calls === 0 && P.readset.native_runs === 0 && P.readset.ref_changes === 0, "no_native_or_ref_actions");
  check(new Set(P.scope.files.map(f=>f.path)).size === 50, "unique_scope_paths");
  check(new Set(P.scope.files.map(f=>f.git_blob)).size === 50, "unique_scope_blobs");
  check(P.exclusions.paths.length === 3293 && new Set(P.exclusions.paths).size === 3293, "exclusion_set_size");
  const excluded = new Set(P.exclusions.paths);
  const sources = new Map(P.sources.map(f=>[f.path,f]));
  const reads = new Map(P.readset.files.map(f=>[f.path,f]));
  check(reads.size === 50 && sources.size === 50, "unique_source_and_read_records");
  check(P.tree_evidence.trees.length === 7, "seven_direct_trees");
  const trees = new Map(P.tree_evidence.trees.map(t=>[t.path,t]));
  let entryCount = 0;
  for (const t of P.tree_evidence.trees) {
    check(t.truncated === false, "tree_untruncated:" + t.path);
    check(treeHash(t) === t.sha, "tree_object_bytes:" + t.path);
    check(new Set(t.tree.map(e=>e.path)).size === t.tree.length, "tree_unique_names:" + t.path);
    for (const e of t.tree) {
      check(!e.path.includes("/") && /^[0-9a-f]{40}$/.test(e.sha) && /^(040000|100644|100755|120000|160000)$/.test(e.mode), "tree_entry:" + t.path + "/" + e.path);
      entryCount++;
    }
    if (t.path) {
      const slash = t.path.lastIndexOf("/"), parent = slash < 0 ? "" : t.path.slice(0,slash), name = t.path.slice(slash+1);
      const entry = trees.get(parent).tree.find(e=>e.path === name);
      check(entry && entry.type === "tree" && entry.sha === t.sha, "tree_ancestry:" + t.path);
    }
  }
  check(entryCount === 142 && entryCount === P.tree_evidence.tree_entry_total, "tree_entry_total");
  check(trees.get("").sha === P.scope.source_tree, "root_tree_binding");
  check(P.tree_evidence.commit_metadata.sha === P.scope.source_commit && P.tree_evidence.commit_metadata.tree.sha === P.scope.source_tree, "normal_git_commit_metadata_binding");
  let bytes = 0, lines = 0, tests = 0, product = 0, sql = 0;
  for (const f of P.scope.files) {
    const s = sources.get(f.path), r = reads.get(f.path), id = f.path;
    check(!!s && !!r, "source_and_read_present:" + id);
    const pin = I.pinText(s.content);
    check(pin.git_blob === f.git_blob && pin.git_blob === r.git_blob, "source_blob:" + id);
    check(pin.bytes === f.bytes && pin.bytes === r.bytes, "source_bytes:" + id);
    check(pin.sha256 === r.sha256 && pin.sha256 === s.sha256, "source_sha256:" + id);
    check(s.normal_fullfetch === true, "normal_fullfetch_attestation:" + id);
    const count = s.content.length ? s.content.split("\n").length - (s.content.endsWith("\n") ? 1 : 0) : 0;
    check(count === r.line_count, "physical_lines:" + id);
    const coverage = new Uint8Array(count);
    check(Array.isArray(r.read_ranges) && r.read_ranges.length > 0, "ranges_present:" + id);
    for (const [lo,hi] of r.read_ranges) {
      check(Number.isInteger(lo) && Number.isInteger(hi) && lo >= 1 && hi <= count && lo <= hi, "range_valid:" + id + ":" + lo + "-" + hi);
      for(let i=lo-1;i<hi;i++) coverage[i]=1;
    }
    check(coverage.every(v=>v === 1), "full_range_union:" + id);
    check(r.semantic_read_complete === true && r.sourceconfirmed === true && r.nativeconfirmed === false && r.native_execution === 0, "honest_review_class:" + id);
    check(Array.isArray(r.conclusions) && r.conclusions.length >= 1, "per_file_semantics:" + id);
    check(!excluded.has(id), "not_previously_covered:" + id);
    const t = trees.get(f.tree_path), name = id.slice(f.tree_path.length+1), e = t.tree.find(x=>x.path===name);
    check(t.sha === f.tree_sha && e && e.type === "blob" && e.sha === f.git_blob && e.size === f.bytes && ["100644","100755"].includes(e.mode), "direct_source_tree_entry:" + id);
    bytes += pin.bytes; lines += count;
    if(id.endsWith(".sql"))sql++; else if(id.split("/").pop().startsWith("test_"))tests++; else product++;
  }
  check(bytes === 816948 && bytes === P.readset.source_bytes, "source_total_bytes");
  check(lines === 21259 && lines === P.readset.source_lines, "source_total_lines");
  check(product === 31 && tests === 18 && sql === 1, "source_classes");
  function source(n) { return sources.get("tools/hepta-engineering-control/" + n).content; }
  function contains(n, needle, id) { check(source(n).includes(needle), id); }
  contains("control_engineering_v2/git_security.py", "environment = dict(os.environ)", "git_inherits_environment");
  contains("control_engineering_v2/git_security.py", 'env=git_environment(),', "git_environment_used");
  check(!source("control_engineering_v2/git_security.py").includes("GIT_DIR") && !source("control_engineering_v2/git_security.py").includes("GIT_INDEX_FILE"), "git_selector_removal_absent_in_helper");
  contains("control_engineering_v2/control_plane.py", 'return " ".join(result.split()).lower()', "schema_whole_text_lower");
  const normal = s=>s.replace(/\bIF\s+NOT\s+EXISTS\b/gi,"").trim().split(/\s+/).join(" ").toLowerCase();
  const sql1 = "CREATE TABLE q(state TEXT CHECK(state IN ('active','released')))";
  const sql2 = "CREATE TABLE q(state TEXT CHECK(state IN ('ACTIVE','released')))";
  check(sql1 !== sql2 && normal(sql1) === normal(sql2), "finite_text_normalization_collision_not_SQL_execution");
  contains("control_engineering_v2/worker_lifecycle.py", '"skills": tuple(sorted(receipt.skills)),', "registration_sorts_skills");
  contains("control_engineering_v2/worker_lifecycle.py", '"skills": tuple(plan_worker.get("skills", ())),', "claim_retains_plan_skill_order");
  const profile = {workerId:"worker",workerSigningIdentity:"worker-key",skills:["zeta","alpha"],capacityUnits:2,allowedPaths:["src"]};
  const normalized = {...profile,skills:[...profile.skills].sort()};
  check(canonical(profile) !== canonical(normalized), "finite_skill_profile_mismatch_not_native_claim");
  contains("control_engineering_v2/sandbox_control.py", "checks_value = tuple(tuple(item) for item in checks)", "coordinator_eager_outer_inner");
  contains("control_engineering_v2/mutation_testing.py", "checks_value = tuple(tuple(item) for item in checks)", "mutation_eager_outer_inner");
  contains("control_engineering_v2/candidate.py", 'raw_checks = bounded_tuple(checks, MAX_CHECKS, "check_limit_exceeded")', "bounded_candidate_after_wrapper");
  contains("control_engineering_v2/candidate.py", "header = process.stdout.readline(MAX_GIT_OUTPUT_BYTES + 1)", "blocking_materialization_header");
  contains("control_engineering_v2/candidate.py", "return_code = process.wait(timeout=60)", "wait_deadline_only_after_stream");
  contains("control_engineering_v2/candidate.py", "remaining = envelope.wall_time_seconds - elapsed", "wall_checked_before_check");
  const tail = source("control_engineering_v2/candidate.py").split("        source_boundary_after = _source_boundary_digest(root)")[1];
  check(!!tail && !tail.includes("sandbox_time_budget_exceeded") && tail.includes("passed = len(results) == len(check_values)"), "no_final_budget_acceptance_guard");
  contains("control_engineering_v2/candidate.py", "# No candidate instruction ran; keep this a failed check.\n            return 127", "preexec_failure_reports127");
  contains("control_engineering_v2/mutation_testing.py", "killed.append(mutant.candidate_id)", "rejected_mutant_counted_killed");
  const modelReceipt = {passed:false,check_results:[["check",127]]};
  check(modelReceipt.passed !== true && !modelReceipt.check_results.every(([,c])=>Number.isInteger(c)&&c===0), "finite_mutation_rejection_predicate_not_program_execution");
  contains("control_engineering_v2/integration_controller.py", '"SELECT semantic_digest FROM orchestration_generations WHERE generation_id=?"', "publication_loads_digest_only");
  contains("control_engineering_v2/integration_controller.py", 'str(persisted["semantic_digest"]) != plan.base_schedule_digest', "publication_compares_caller_digest_field");
  const original=["a","b"], modified=["b","a"];
  check(!equal(original,modified) && equal(modified,modified) && equal([1,2],[1,2]), "finite_queue_self_consistency_witness_not_native_publication");
  check(P.findings.findings.length === 7 && P.findings.findings.every(f=>f.native_execution===0), "seven_static_findings_no_native_claim");
  return {
    schema:"hepta.audit.b67.static-verification.v1",
    execution_class:"pure_JS_integrity_ranges_source_assertions_and_finite_predicate_witnesses",
    actual_check_count:checks.length,
    passed:checks.every(c=>c.passed),
    source_files:50,source_bytes:bytes,source_lines:lines,
    direct_trees:7,recomputed_complete_tree_objects:7,tree_entries:entryCount,
    Python_SQL_Rust_native_tests_run:0,H_calls:0,ref_changes:0,formal_coverage_awarded:0,
    limits:["Hash/range checks corroborate identity and read bookkeeping; they do not replace the separate full semantic reads.","Finite text/profile/queue predicates are not Python, SQLite, subprocess or signature test passes.","No cryptographic weakness or hardness analysis was conducted."],
    checks
  };
}
