return function verify(input, materials, pinText) {
  let checks = 0;
  const require = (ok, message) => { checks++; if (!ok) throw Error(message); };
  const get = pin => {
    require(pin && typeof pin.git_blob === "string", "missing expected pin");
    const content = materials[pin.git_blob];
    require(typeof content === "string", "missing complete material " + pin.git_blob);
    const actual = pinText(content);
    require(actual.bytes === pin.bytes, "byte size " + pin.git_blob);
    require(actual.sha256 === pin.sha256, "SHA256 " + pin.git_blob);
    require(actual.git_blob === pin.git_blob, "Git blob " + pin.git_blob);
    return content;
  };
  const targets = JSON.parse(get(input.targets)).targets;
  require(targets.length === 5, "five explicit targets");
  const patch = get(input.patch);
  const chunks = patch.split(/(?=^diff --git )/m).filter(Boolean);
  require(chunks.length === targets.length, "one section per target");
  const seen = new Set(), records = [];
  for (const chunk of chunks) {
    const text = chunk.split("\n");
    require(text.pop() === "", "patch final newline");
    const header = /^diff --git a\/(.+) b\/(.+)$/.exec(text.shift());
    require(!!header && header[1] === header[2], "exact path header");
    const path = header[1], target = targets.find(t => t.repo_path === path);
    require(!!target && !seen.has(path), "unique known target");
    seen.add(path);
    const oldContent = target.preimage === null ? "" : get(target.preimage);
    const newContent = get(target.postimage);
    require(oldContent === "" || oldContent.endsWith("\n"), "original final newline");
    require(newContent.endsWith("\n"), "postimage final newline");
    const original = oldContent === "" ? [] : oldContent.slice(0, -1).split("\n");
    const output = [];
    let position = 0, index = 0, hunks = 0;
    while (index < text.length && !text[index].startsWith("--- ")) index++;
    require(text[index++] === (target.preimage ? "--- a/" + path : "--- /dev/null"), "old header");
    require(text[index++] === "+++ b/" + path, "new header");
    while (index < text.length) {
      const h = /^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(text[index++]);
      require(!!h, "bounded exact hunk");
      const oldStart = Number(h[1]), oldCount = Number(h[2]);
      const newStart = Number(h[3]), newCount = Number(h[4]);
      const start = oldCount === 0 ? oldStart : oldStart - 1;
      require(start >= position && start <= original.length, "monotone original offset");
      output.push(...original.slice(position, start)); position = start;
      require(newStart === (newCount ? output.length + 1 : output.length), "new hunk offset");
      let consumed = 0, produced = 0;
      while (index < text.length && !text[index].startsWith("@@ ")) {
        const line = text[index++], kind = line[0], body = line.slice(1);
        require(kind === " " || kind === "-" || kind === "+", "unified line kind");
        if (kind !== "+") {
          require(position < original.length && original[position] === body, "literal preimage line");
          position++; consumed++;
        }
        if (kind !== "-") { output.push(body); produced++; }
      }
      require(consumed === oldCount && produced === newCount, "both hunk counts");
      hunks++;
    }
    output.push(...original.slice(position));
    require(output.join("\n") + "\n" === newContent, "complete independently reconstructed postimage");
    require(target.kind === "new" ? target.current_new_path_absence_verified === true : target.current_preimage_verified === true, "current fixed-ref precondition");
    records.push({path, hunks, bytes:target.postimage.bytes, git_blob:target.postimage.git_blob});
  }
  require(seen.size === 5, "complete target set");
  const named = path => get(targets.find(t => t.repo_path === path).postimage);
  const cargo = named("codex-rs/ext/agent/Cargo.toml");
  require(/^test = true$/m.test(cargo), "actual library unit discovery enabled");
  require(/^doctest = false$/m.test(cargo), "doctest unchanged");
  const lockTarget = targets.find(t => t.repo_path === "codex-rs/Cargo.lock");
  const before = get(lockTarget.preimage), after = get(lockTarget.postimage);
  const delta = JSON.parse(get(input.lock_delta));
  require(before.slice(delta.start_offset, delta.end_offset) === delta.before, "original package block");
  require(after === before.slice(0, delta.start_offset) + delta.after + before.slice(delta.end_offset), "no other Cargo lock changes");
  require(delta.after === delta.before.replace(' "codex-core",\n', ' "codex-core",\n "codex-extension-api",\n').replace(' "tokio",\n', ' "tokio",\n "tracing",\n'), "only two existing dependency names");
  const unit = named("codex-rs/ext/agent/src/initial_submission_tests.rs");
  const integration = named("codex-rs/ext/agent/tests/agent_lifecycle_tests.rs");
  const names = [...unit.matchAll(/^async fn ([a-z0-9_]+)\(/gm), ...integration.matchAll(/^async fn ([a-z0-9_]+)\(/gm)].map(m => m[1]);
  require(JSON.stringify(names) === JSON.stringify(input.expected_new_test_names), "three literal regression names");
  require((unit.match(/#\[tokio::test/g)||[]).length + (integration.match(/#\[tokio::test/g)||[]).length === 3, "three real Tokio test attributes");
  const oldTest = get(input.original_test);
  require((oldTest.match(/#\[tokio::test/g)||[]).length === 1, "original one test preserved");
  require(get(input.original_nextest) === materials[input.original_nextest.git_blob], "original nextest byte identity retained");
  const comparator = JSON.parse(get(input.current_compare));
  require(comparator.base_commit.sha === input.fixed_source_commit && comparator.head === input.compatible_main, "fixed comparison identities");
  require(comparator.files.length === 8 && comparator.files.every(f => !seen.has(f.filename)), "changed main paths exclude target set");
  return {schema:"agent-runner-static-metadata-result-v1",status:"passed",checks,targets:records,new_test_names:names,expected_crate_test_count:4,project_tests_run:0,project_source_evaluated:false,compilation_performed:false,source_or_ref_applied:false,module_bazel_lock_generated:false,remaining_gate:"ROOT original fmt/fix/clippy/just test and real bazel-lock-update"};
};
