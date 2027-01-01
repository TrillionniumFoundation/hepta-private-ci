function hiaSerialArtifactsV1(W, B, state, clock, J, client) {
  const cap = {
    context_manifest: 65536, candidate_core: 1048576, candidate_diagnostics: 1048576,
    verification_receipt: 1048576, assumptions: 1048576, evidence: 2097152,
    native_image: 8388608, build_receipt: 1048576, build_object: 8388608,
    evaluation: 1048576, measurements: 8388608, ledger: 4194304, rejection_details: 1048576
  };
  function enroll(role, reference) {
    W.need(Object.prototype.hasOwnProperty.call(cap, role), "ARTIFACT_ROLE");
    W.reference(reference);
    const existing = state.artifacts.find(x => x.reference.id === reference.id);
    if (existing) {
      W.need(W.equal(existing.reference, reference), "ARTIFACT_ID_CHANGED");
      if (!existing.roles.includes(role)) existing.roles.push(role);
      existing.maximum_bytes = Math.min(existing.maximum_bytes, cap[role]);
      return existing;
    }
    W.need(state.artifacts.length < B.limits.artifacts, "ARTIFACT_COUNT_CAP");
    const item = {index: state.artifacts.length, roles: [role], reference: JSON.parse(JSON.stringify(reference)),
      maximum_bytes: cap[role], bytes: 0, pages: 0, complete: false, cursors: []};
    state.artifacts.push(item);
    return item;
  }
  function fromCall(row) {
    if (!row.changing) return;
    const response = load(B.cache_prefix + "call_" + row.index + "_domain_response");
    if (!response) return;
    if (response.error?.details_artifact) enroll("rejection_details", response.error.details_artifact);
    if (response.status !== "completed") return;
    const r = response.result;
    if (row.tool === "hia_context") enroll("context_manifest", r.manifest);
    if (row.tool === "hia_candidate") { enroll("candidate_core", r.candidate); enroll("candidate_diagnostics", r.diagnostics); }
    if (row.tool === "hia_verify") {
      enroll("verification_receipt", r.verification_receipt);
      W.need(Array.isArray(r.checks) && r.checks.length <= 8, "PROOF_CHECK_COUNT");
      for (const check of r.checks) { enroll("assumptions", check.assumptions_artifact); enroll("evidence", check.evidence_artifact); }
    }
    if (row.tool === "hia_emit") { enroll("native_image", r.native_artifact); enroll("build_receipt", r.build_receipt); }
    if (row.tool === "hia_evaluate") {
      enroll("evaluation", r.evaluation_receipt); enroll("measurements", r.measurements); enroll("ledger", r.full_cost_ledger);
    }
  }
  async function readOne(item) {
    let cursor = null, total = 0;
    const parts = [];
    J.keep("artifact_" + item.index + "_parts", parts);
    for (let page = 0; page < B.limits.artifact_pages; page++) {
      clock.observe();
      const args = {catalog_sha256: B.catalog_sha256, artifact: item.reference, max_bytes: 65536};
      if (cursor !== null) args.cursor = cursor;
      const r = await client.call("hia_read", args, false);
      W.need(W.equal(r.artifact, item.reference), "ARTIFACT_PAGE_IDENTITY");
      const bytes = r.encoding === "utf8" ? W.utf8(r.content) :
        r.encoding === "base64" ? W.unbase64(r.content, 65536) : null;
      W.need(bytes !== null && bytes.length <= 65536, "ARTIFACT_PAGE_ENCODING");
      W.need(r.next_cursor === null || typeof r.next_cursor === "string" &&
        r.next_cursor.length > 0 && r.next_cursor.length <= 512, "ARTIFACT_CURSOR_TYPE");
      W.need(r.next_cursor === null || bytes.length > 0, "ARTIFACT_PAGE_NO_PROGRESS");
      W.need(total + bytes.length <= item.maximum_bytes &&
        state.collected_artifact_bytes + bytes.length <= B.limits.collected_artifact_bytes, "ARTIFACT_BYTE_CAP");
      const part = {page, offset: total, bytes: bytes.length, sha256: W.sha256(bytes), data_base64: W.base64(bytes)};
      parts.push(part); item.pages++; item.bytes += bytes.length;
      state.collected_artifact_bytes += bytes.length; total += bytes.length;
      J.keep("artifact_" + item.index + "_parts", parts);
      await J.append("artifact_bytes", {artifact: item.index, reference: item.reference, ...part});
      if (r.next_cursor === null) { cursor = null; break; }
      W.need(!item.cursors.includes(r.next_cursor), "ARTIFACT_CURSOR_CYCLE");
      item.cursors.push(r.next_cursor); cursor = r.next_cursor;
    }
    W.need(cursor === null, "ARTIFACT_PAGE_LIMIT");
    const bytes = new Uint8Array(total);
    let at = 0;
    for (const part of parts) {
      const data = W.unbase64(part.data_base64, 65536);
      W.need(part.offset === at && data.length === part.bytes, "ARTIFACT_PART_ORDER");
      bytes.set(data, at); at += data.length;
    }
    W.need(at === total && W.sha256(bytes) === item.reference.sha256, "ARTIFACT_COMPLETE_SHA256");
    item.complete = true;
    J.keep("artifact_" + item.index + "_complete", {reference: item.reference, bytes: total, data_base64: W.base64(bytes)});
    await J.append("artifact_complete", item);
    if (item.roles.includes("build_receipt")) {
      const document = JSON.parse(W.textOf(bytes));
      J.keep("build_receipt_document", document);
      W.need(document.schema === "hepta.hia.agent.build.v1", "BUILD_RECEIPT_SCHEMA");
      W.need(W.equal(document.context, state.results.context.context) &&
        W.equal(document.candidate, state.results.candidate.candidate) &&
        W.equal(document.native_artifact, state.results.emit.native_artifact), "BUILD_RECEIPT_SUBJECT");
      W.need(document.output_kind === "shared" && document.codegen?.kind === "canonical" &&
        W.equal(document.codegen.lowering_profile, B.profiles.lowering), "BUILD_RECEIPT_CODEGEN");
      W.need(document.core_sha256 === B.core_sha256 && document.object_artifact?.sha256 === document.object_sha256 &&
        W.equal(document.object_artifact, document.native_build?.object_artifact), "BUILD_OBJECT_BINDING");
      enroll("build_object", document.object_artifact);
    }
    if (item.roles.includes("context_manifest")) {
      const document = JSON.parse(W.textOf(bytes));
      J.keep("context_manifest_document", document);
      W.need(document.schema === "hepta.hia.agent.context.v1" && document.catalog_sha256 === B.catalog_sha256 &&
        W.equal(document.installation, B.installation) && W.equal(document.workload, B.artifacts.workload) &&
        W.equal(document.objective, B.artifacts.objective), "CONTEXT_MANIFEST_BINDING");
      W.need(W.equal(document.budget, state.calls[0].arguments.budget), "CONTEXT_BUDGET_BINDING");
    }
    clock.observe();
  }
  async function collect() {
    const originalCalls = state.calls.filter(x => x.changing);
    for (const row of originalCalls) fromCall(row);
    for (let i = 0; i < state.artifacts.length; i++) {
      try { await readOne(state.artifacts[i]); }
      catch (primary) { J.first(primary, "artifact_" + i); state.artifacts[i].failed = true; break; }
    }
  }
  function checkBinding() {
    const result = state.results, native = state.artifacts.find(x => x.roles.includes("native_image"));
    W.need(result.context && result.emit && result.evaluate && native?.complete && native.bytes > 0, "POSTCHECK_INPUT_GAP");
    const needed = ["context_manifest", "candidate_core", "candidate_diagnostics", "verification_receipt",
      "assumptions", "evidence", "native_image", "build_receipt", "build_object", "evaluation", "measurements", "ledger"];
    W.need(needed.every(role => state.artifacts.some(x => x.complete && x.roles.includes(role))), "POSTCHECK_ARTIFACT_GAP");
    return {
      context: result.context.context, native_artifact: result.emit.native_artifact, native_artifact_bytes: native.bytes,
      workload_artifact: B.artifacts.workload, objective_artifact: B.artifacts.objective, core_sha256: B.core_sha256,
      preparation_sha256: B.preparation.sha256, measurements_artifact: result.evaluate.measurements,
      evaluation_artifact: result.evaluate.evaluation_receipt, ledger_artifact: result.evaluate.full_cost_ledger
    };
  }
  return {collect, checkBinding};
}
