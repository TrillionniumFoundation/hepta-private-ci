async function hiaRendererSerialWindowV1(B) {
  const W = hiaSerialWireV1();
  W.need(B.schema === "hepta.hia-renderer.serial-window-binding.v1" &&
    B.run_id === "ndu-hia-renderer12-ca8ebade3ce1-v3-serial2", "FROZEN_BINDING");
  W.need(load(B.cache_prefix + "submitted") === undefined, "SERIAL_WINDOW_ALREADY_ATTEMPTED");
  const t0 = Date.now();
  W.need(Number.isSafeInteger(t0), "CLOCK_TYPE");
  const state = {
    schema: "hepta.hia-renderer.serial-window-state.v1", binding: B,
    clock: {kind: "orchestrator_wall_clock", start_ms: t0, last_ms: t0,
      science_deadline_ms: t0 + B.limits.science_ms, science_closed: false,
      collection_start_ms: null, collection_deadline_ms: null},
    counters: {effect_attempts: 0, effect_terminal_recovery_attempts: 0,
      artifact_read_attempts: 0, read_terminal_recovery_attempts: 0,
      process_wait_attempts: 0, process_read_attempts: 0,
      git_create_attempts: 0, git_readback_attempts: 0},
    journal: {frames: 0, raw_records: 0, serialized_bytes: 0, flushed_bytes: 0, blobs: [], unverified_blob: null,
      private_records: [], private_bytes: 0, private_incomplete: false},
    calls: [], results: {}, artifacts: [], collected_artifact_bytes: 0,
    primary: null, secondary: [], secondary_lost: 0, postcheck_binding: null,
    scientific_pass: false, independent_postcheck_executed: false, Library_complete: false
  };
  store(B.cache_prefix + "submitted", {run_id: B.run_id, start_ms: t0, maximum_windows: 1});
  store(B.cache_prefix + "state", state);
  const clock = hiaSerialClockV1(W, B, state), J = hiaSerialJournalV1(W, B, state, clock);
  const client = hiaSerialClientV1(W, B, state, clock, J);
  const artifacts = hiaSerialArtifactsV1(W, B, state, clock, J, client);
  const args = suffix => ({catalog_sha256: B.catalog_sha256, request_key: B.request_prefix + "-" + suffix});
  try {
    await J.append("independent_window_original_intent", {binding: B, original_window_unchanged: true}, true);
    const remaining = clock.science();
    const context = await client.call("hia_context", {
      ...args("context"), compiler_profile: B.profiles.compiler, target_profile: B.profiles.target,
      baseline_program: null, workload: B.artifacts.workload, objective: B.artifacts.objective,
      budget: {cost_policy: B.artifacts.cost_policy, max_candidates: 1, max_memory_bytes: "536870912",
        max_model_tokens: 0, max_native_wall_ms: 60000, max_total_wall_ms: remaining}
    }, true);
    state.results.context = context;
    W.named(context.context); W.reference(context.manifest);
    W.need(Object.keys(context.context).length === 2 && context.context.id !== B.old_context.id &&
      context.context.sha256 === context.manifest.sha256, "NEW_CONTEXT_BINDING");
    W.need(W.equal(context.compiler_profile, B.profiles.compiler) && W.equal(context.target_profile, B.profiles.target) &&
      context.resource_reservation_held === false && context.context_is_execution_authority === false, "CONTEXT_SCOPE");

    const candidate = await client.call("hia_candidate", {
      ...args("candidate"), context: context.context,
      change: {kind: "import", format: "hia-asm.v1", source: B.artifacts.source}
    }, true);
    state.results.candidate = candidate; W.reference(candidate.candidate); W.reference(candidate.diagnostics);
    W.need(candidate.candidate.id !== B.old_candidate.id && candidate.candidate.sha256 === B.core_sha256 &&
      candidate.base_program === null && candidate.core_admitted === true &&
      candidate.behavior_equivalence_proved === false && candidate.adopted === false, "EXACT_NEW_CANDIDATE");

    const verified = await client.call("hia_verify", {
      ...args("verify"), context: context.context, candidate: candidate.candidate, base_program: null,
      validation_profile: B.profiles.validation, subject: {kind: "core"}, claims: ["core_admission"]
    }, true);
    state.results.verify = verified; W.reference(verified.verification_receipt);
    W.need(W.equal(verified.candidate, candidate.candidate) && W.equal(verified.subject, {kind: "core"}) &&
      verified.adopted === false && Array.isArray(verified.checks) && verified.checks.length === 1, "CORE_CHECK_SCOPE");
    const proof = verified.checks[0];
    W.need(proof.claim === "core_admission" && proof.status === "proved" &&
      W.equal(proof.profile, B.profiles.validation) && W.equal(proof.checker?.installation, B.installation), "CORE_CHECK_IDENTITY");
    W.need(proof.subject?.kind === "core" && W.equal(proof.subject.context, context.context) &&
      W.equal(proof.subject.target_profile, B.profiles.target) && W.equal(proof.subject.candidate, candidate.candidate) &&
      proof.subject.candidate_core_sha256 === B.core_sha256 && proof.subject.base_program === null &&
      proof.subject.base_core_sha256 === null && proof.global_safety_proved === false &&
      proof.execution_authority_granted === false, "CORE_CHECK_SUBJECT");

    const emitted = await client.call("hia_emit", {
      ...args("emit"), context: context.context, candidate: candidate.candidate,
      backend_profile: B.profiles.backend, output_kind: "shared",
      codegen: {kind: "canonical", lowering_profile: B.profiles.lowering},
      verification_receipts: [verified.verification_receipt]
    }, true);
    state.results.emit = emitted; W.reference(emitted.native_artifact); W.reference(emitted.build_receipt);
    W.need(W.equal(emitted.candidate, candidate.candidate) && W.equal(emitted.backend_profile, B.profiles.backend) &&
      W.equal(emitted.target_profile, B.profiles.target) && emitted.codegen_backend === "hia-direct" &&
      emitted.llvm_codegen_used === false && emitted.external_assembler_used === false &&
      emitted.linker_used === true && emitted.native_execution_observed === false && emitted.adopted === false, "DIRECT_EMISSION_SCOPE");

    const evaluated = await client.call("hia_evaluate", {
      ...args("evaluate"), context: context.context,
      baseline_artifact: emitted.native_artifact, candidate_artifact: emitted.native_artifact,
      build_receipt: emitted.build_receipt, verification_receipts: [verified.verification_receipt]
    }, true);
    state.results.evaluate = evaluated;
    W.need(W.equal(evaluated.baseline_artifact, emitted.native_artifact) &&
      W.equal(evaluated.candidate_artifact, emitted.native_artifact) &&
      evaluated.report_complete === true && evaluated.termination_confirmed === true &&
      evaluated.adopted === false, "EVALUATION_BINDING");
    W.need(evaluated.planned_workload_complete === true && evaluated.outcome === "unchanged", "FINITE_WORKLOAD_NOT_COMPLETE");
  } catch (primary) { J.first(primary, "science_prefix"); }

  try {
    clock.collection();
    await artifacts.collect();
    if (state.primary === null) {
      state.postcheck_binding = artifacts.checkBinding();
      await J.append("unchanged_checker_input_binding", {
        checker_blob: B.original_checker_blob, binding: state.postcheck_binding,
        original_preparation: B.preparation, original_workload: B.workload_original,
        source_zip: B.prior.complete_prepare_zip_carrier,
        old_clock_must_not_be_reused_or_modified: true,
        checkpoint_deadline_ms: state.clock.collection_deadline_ms,
        checker_executed: false
      }, true);
    }
    clock.observe();
  } catch (primary) { J.first(primary, "original_collection"); }

  const scienceRows = state.calls.filter(row => row.changing);
  const timely = scienceRows.length === 5 && scienceRows.every(row => row.returned_before_science_deadline);
  const provisional = {
    schema: "hepta.hia-renderer.serial-original-carrier.v1", run_id: B.run_id, binding: B,
    status: state.primary === null && timely && state.postcheck_binding !== null ?
      "READY_FOR_UNCHANGED_INDEPENDENT_POSTCHECK" : "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS",
    original_window_retained: B.prior, old_actual_counts: B.prior_actual_counts,
    clock: state.clock, new_actual_tool_attempts: state.counters, calls: state.calls, results: state.results,
    artifacts: state.artifacts, collected_artifact_bytes: state.collected_artifact_bytes,
    raw_frames: {schema: "ordered public-projection NDJSON frames, exact concatenation in blob order", ...state.journal},
    first_failure: state.primary, secondary_failures: state.secondary, secondary_lost: state.secondary_lost,
    failure_retention_gaps: {primary_cache: state.primary_cache_lost === true,
      primary_diagnostic: state.primary_diagnostic_lost === true, state_cache: state.state_cache_lost === true},
    science_responses_all_returned_before_deadline: timely, postcheck_binding: state.postcheck_binding,
    planned_new_reference_entry_calls: 24, planned_new_native_entry_calls: 24,
    actual_new_reference_entry_calls: null, actual_new_native_entry_calls: null,
    new_preparation_calls: 0, new_oracle_calls: 0, new_hia_artifact_calls: 0, new_adoption_calls: 0,
    scientific_pass: false, independent_postcheck_executed: false,
    actual_native_raw_buffers_archived: false, external_costs_complete: false,
    Library_status: "NOT_YET_SAVED", provisional_delivery: true,
    client_timeout_is_worker_termination: false, automatic_scientific_retries: 0
  };
  try { J.keep("provisional_carrier", provisional); }
  catch (primary) {
    J.first(primary, "provisional_cache");
    provisional.first_failure = state.primary;
    provisional.status = "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS";
  }
  let receipt = null;
  try { receipt = await J.finish(provisional); clock.observe(); }
  catch (primary) { J.first(primary, "final_retention"); }
  try { J.keep("state", state); } catch (primary) { J.first(primary, "final_state_cache"); }
  const outcome = {run_id: B.run_id, complete_git_carrier: receipt,
    status: state.primary === null ? provisional.status : "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS",
    first_failure: state.primary, scientific_pass: false, independent_postcheck_executed: false,
    Library_complete: false, private_originals_complete: false,
    private_originals: provisional.private_originals ?? null, original_job_ids: state.calls.filter(row => row.changing && row.operation).map(row => row.operation),
    original_read_jobs: state.calls.filter(row => !row.changing && row.operation).length,
    actual_tool_attempts: state.counters, collection_deadline_ms: state.clock.collection_deadline_ms};
  try { J.keep("outcome", outcome); }
  catch (primary) {
    J.first(primary, "outcome_cache");
    outcome.first_failure = state.primary;
    outcome.status = "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS";
  }
  return outcome;
}
