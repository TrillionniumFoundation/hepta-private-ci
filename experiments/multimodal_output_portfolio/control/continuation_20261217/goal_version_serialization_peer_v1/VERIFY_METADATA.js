return function verify(input, materials, pinText) {
  let checks = 0;
  const need = (ok, msg) => { checks++; if (!ok) throw Error(msg); };
  const get = pin => {
    need(pin && typeof pin.git_blob === "string", "missing pin");
    const s = materials[pin.git_blob];
    need(typeof s === "string", "missing full text " + pin.git_blob);
    const a = pinText(s);
    for (const k of ["bytes", "sha256", "git_blob"])
      need(a[k] === pin[k], "identity " + pin.git_blob + " " + k);
    return s;
  };
  const payload = Object.fromEntries(input.author_payloads.map(p => [p.path, {pin:p, text:get(p)}]));
  const targets = JSON.parse(payload["TARGETS.json"].text).targets;
  need(targets.length === 8, "eight targets");
  need(new Set(targets.map(t => t.path)).size === 8, "unique target paths");
  const tree = JSON.parse(get(input.fixed_catalog));
  const catalog = new Map(tree.entries.map(e => [e.path, e]));
  const targetByPath = new Map(targets.map(t => [t.path, t]));
  for (const t of targets) {
    need(payload["proposed/" + t.path].text === get(t.postimage), "postimage pin " + t.path);
    if (t.preimage) {
      const original = catalog.get(t.path);
      need(original && original.sha === t.preimage.git_blob && original.size === t.preimage.bytes,
        "fixed catalog preimage " + t.path);
      need(payload["preimages/" + t.path].text === get(t.preimage), "preimage pin " + t.path);
    } else {
      need(!catalog.has(t.path), "new target absent from fixed catalog");
    }
  }
  const lines = s => {
    need(s.length === 0 || s.endsWith("\n"), "exact LF-terminated source");
    return s.length ? s.slice(0, -1).split("\n") : [];
  };
  function parse(text) {
    const blocks = text.split(/(?=^diff --git )/m).filter(Boolean);
    return blocks.map(block => {
      const ls = lines(block), head = /^diff --git a\/(.+) b\/(.+)$/.exec(ls[0]);
      need(!!head && head[1] === head[2], "same-path diff header");
      const path = head[1], target = targetByPath.get(path);
      need(!!target, "patch path in exact targets");
      const first = ls.findIndex(x => x.startsWith("@@ "));
      need(first >= 4, "complete patch header");
      need(ls.includes("--- " + (target.preimage ? "a/" + path : "/dev/null")), "old diff path");
      need(ls.includes("+++ b/" + path), "new diff path");
      const hs = []; let i = first;
      while (i < ls.length) {
        const m = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$/.exec(ls[i++]);
        need(!!m, "hunk header");
        const h = {oldStart:+m[1], oldCount:m[2] === undefined ? 1 : +m[2],
          newStart:+m[3], newCount:m[4] === undefined ? 1 : +m[4], body:[]};
        while (i < ls.length && !ls[i].startsWith("@@ ")) {
          need(/^[ +\-]/.test(ls[i]), "exact supported hunk line");
          h.body.push(ls[i++]);
        }
        need(h.body.filter(x => x[0] !== "+").length === h.oldCount, "old hunk count");
        need(h.body.filter(x => x[0] !== "-").length === h.newCount, "new hunk count");
        hs.push(h);
      }
      return {path, block, hunks:hs};
    });
  }
  function apply(original, file, reverse) {
    const src = lines(original), out = []; let cursor = 0;
    for (const h of file.hunks) {
      const os = reverse ? h.newStart : h.oldStart;
      const oc = reverse ? h.newCount : h.oldCount;
      const ns = reverse ? h.oldStart : h.newStart;
      const nc = reverse ? h.oldCount : h.newCount;
      const begin = oc === 0 ? os : os - 1;
      need(begin >= cursor && begin <= src.length, "ordered exact source offset");
      out.push(...src.slice(cursor, begin)); cursor = begin;
      need(out.length === (nc === 0 ? ns : ns - 1), "exact output offset");
      for (const row of h.body) {
        const tag = reverse ? (row[0] === "+" ? "-" : row[0] === "-" ? "+" : " ") : row[0];
        const body = row.slice(1);
        if (tag !== "+") {
          need(cursor < src.length && src[cursor] === body, "preimage hunk content " + file.path);
          cursor++;
        }
        if (tag !== "-") out.push(body);
      }
    }
    out.push(...src.slice(cursor));
    return out.length ? out.join("\n") + "\n" : "";
  }
  const combined = parse(payload["PRODUCTION_AND_TESTS.patch"].text);
  need(combined.length === 8 && new Set(combined.map(f => f.path)).size === 8, "combined exact eight files");
  const combinedMap = new Map(combined.map(f => [f.path, f]));
  const ordered = input.ordered_patches.flatMap(name => parse(payload[name].text));
  need(ordered.length === 8 && new Set(ordered.map(f => f.path)).size === 8, "ordered disjoint complete patch set");
  const patchResults = [];
  for (const f of ordered) {
    const t = targetByPath.get(f.path);
    need(combinedMap.get(f.path).block === f.block, "combined/ordered exact file patch");
    const before = t.preimage ? get(t.preimage) : "", after = get(t.postimage);
    need(apply(before, f, false) === after, "exact forward " + f.path);
    need(apply(after, f, true) === before, "exact reverse " + f.path);
    const added = f.hunks.reduce((n,h) => n+h.body.filter(x=>x[0]==="+").length,0);
    const removed = f.hunks.reduce((n,h) => n+h.body.filter(x=>x[0]==="-").length,0);
    need(added === t.added_lines && removed === t.removed_lines, "declared target delta");
    patchResults.push({path:f.path,preimage:t.preimage,postimage:t.postimage,added,removed});
  }
  const before = path => payload["preimages/" + path].text;
  const after = path => payload["proposed/" + path].text;
  const state = "codex-rs/state/src/runtime/goals.rs";
  need(before(state).split("#[cfg(test)]")[1] === after(state).split("#[cfg(test)]")[1],
    "state test section unchanged");
  const backend = "codex-rs/ext/goal/tests/goal_extension_backend.rs";
  const module = '#[path = "goal_extension_backend/goal_version_updates_tests.rs"]\nmod goal_version_updates_tests;\n\n';
  need(after(backend).split(module).length === 2, "one nested module");
  need(after(backend).replace(module, "") === before(backend), "existing backend tests unchanged");
  const accountingTests = "codex-rs/ext/goal/tests/accounting.rs";
  need(after(accountingTests).startsWith(before(accountingTests)), "existing accounting tests unchanged");
  const stateRegion = s => s.slice(s.indexOf("    pub async fn update_thread_goal("),
    s.indexOf("    pub async fn delete_thread_goal("));
  const oldRegion = stateRegion(before(state)), newRegion = stateRegion(after(state));
  const sql = s => Array.from(s.matchAll(/r#"([\s\S]*?)"#/g), m=>m[1].trimEnd());
  const oldSql = sql(oldRegion), newSql = sql(newRegion);
  need(oldSql.length === 5 && newSql.length === 5, "five modified UPDATE SQL statements");
  for (let i=0;i<5;i++) {
    need(newSql[i].includes("\nRETURNING\n"), "new RETURNING suffix");
    need(newSql[i].slice(0,newSql[i].indexOf("\nRETURNING\n")) === oldSql[i],
      "original SQL predicates and SET unchanged");
  }
  const binds = s => Array.from(s.matchAll(/^\s*\.bind\((.*)\)$/gm), m=>m[1]);
  need(JSON.stringify(binds(oldRegion)) === JSON.stringify(binds(newRegion)), "all UPDATE bind lines unchanged");
  const ctx = Object.fromEntries(input.context_sources.map(p=>[p.path,{pin:p,text:get(p)}]));
  const crate = tree.entries.filter(e=>e.type==="blob" && e.path.startsWith("codex-rs/ext/goal/src/"));
  need(crate.length === 12, "fixed complete goal crate source set");
  const constructors = [], includes = [];
  for (const e of crate) {
    const t = targetByPath.get(e.path);
    const s = t ? after(e.path) : ctx[e.path].text;
    const originalPin = t ? t.preimage : ctx[e.path].pin;
    need(originalPin.git_blob === e.sha && originalPin.bytes === e.size, "crate closure exact original " + e.path);
    s.split("\n").forEach((line,i) => {
      if (/GoalToolExecutor::(?:get|create|update)\s*\(/.test(line))
        constructors.push({path:e.path,line:i+1,text:line.trim()});
      if (/\binclude!\s*\(/.test(line)) includes.push({path:e.path,line:i+1});
    });
  }
  need(constructors.length === 3 && constructors.every(x=>x.path==="codex-rs/ext/goal/src/extension.rs"),
    "all three actual factory calls");
  need(includes.length === 0, "no executable include in goal crate closure");
  for(const kind of ["get","create","update"])
    need(after("codex-rs/ext/goal/src/extension.rs").includes("GoalToolExecutor::"+kind+"(\n                Arc::clone(&runtime),"),
      "same runtime actual factory " + kind);
  need(after("codex-rs/ext/goal/src/tool.rs").includes("pub(crate) struct GoalToolExecutor"), "crate-private executor");
  need(ctx["codex-rs/ext/goal/src/lib.rs"].text.includes("mod tool;") &&
    !ctx["codex-rs/ext/goal/src/lib.rs"].text.includes("pub mod tool;"), "private tool module");
  const newTests = after("codex-rs/ext/goal/tests/goal_extension_backend/goal_version_updates_tests.rs");
  const count = (s,re) => Array.from(s.matchAll(re)).length;
  need(count(newTests,/#\[tokio::test\]/g) === 3, "three new installed extension tests");
  need(count(after(accountingTests),/#\[test\]/g) - count(before(accountingTests),/#\[test\]/g) === 2,
    "two new direct accounting tests");
  need(ctx["codex-rs/ext/goal/Cargo.toml"].text.includes("test = false"), "existing lib unit-test flag retained");
  need(ctx["codex-rs/ext/goal/BUILD.bazel"].text.includes('integration_compile_data_extra = ["src/accounting.rs"]'),
    "existing direct accounting source build wiring");
  need(ctx["defs.bzl"].text.includes('native.glob(["tests/*.rs"], allow_empty = True)') &&
    ctx["defs.bzl"].text.includes('compile_data = native.glob(["tests/**"], allow_empty = True)'),
    "existing integration/nested source build wiring");
  return {schema:"hepta.goal-version-serialization.peer-metadata-result.v1",
    status:"PASS_METADATA_ONLY",checks,targets:patchResults,constructor_calls:constructors,
    modified_update_sql_count:5,new_test_functions:5,
    no_project_execution:true,rust_tests_executed:0,sqlite_executed:0,h_calls:0,ref_writes:0,
    new_semantic_audit_coverage:0,
    limits:["This verifies identities and literal patch/source relationships, not Rust compilation or behavior.",
      "Same-ID revision effects and unconditional Unchanged idle cleanup are reviewed residual boundaries, not verified away."]};
};
