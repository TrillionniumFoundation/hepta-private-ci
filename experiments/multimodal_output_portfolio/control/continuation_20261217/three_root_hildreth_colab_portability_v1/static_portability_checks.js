function verifyPortability(data, identity) {
  "use strict";
  const out = [];
  const ck = (name, passed, observed = null) => {
    out.push({name, passed: passed === true, observed});
  };
  const eq = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const f = data.frozen, p = data.proposed;
  const idx = JSON.parse(p["SOURCE_AND_OBSERVATION_INDEX.json"]);
  const c = JSON.parse(p["COLAB_NATIVE_CONTRACT_PROPOSAL.json"]);
  const run = JSON.parse(f["RUN_BOUND.json"]);
  const bud = JSON.parse(f["BUDGET.json"]);
  const closure = JSON.parse(f["SOURCE_CLOSURE.json"]);
  const report = JSON.parse(data.observations.report);
  const collect = JSON.parse(data.observations.collect).result;
  const root = JSON.parse(data.observations.root_reception);
  const hist = JSON.parse(data.observations.historic_probe);
  for (const row of idx.source_and_contracts) {
    const got = identity(f[row.name]);
    ck("complete raw identity " + row.name,
       got.bytes === row.bytes && got.sha256 === row.sha256 &&
       got.git_blob === row.git_blob);
  }
  for (const row of idx.actual_and_historical_observations) {
    const got = identity(data.observations[row.role]);
    ck("complete observation identity " + row.role,
       got.bytes === row.bytes && got.sha256 === row.sha256 &&
       got.git_blob === row.git_blob);
  }
  ck("frozen delivery exact", eq(identity(data.delivery), idx.frozen_desktop_delivery));
  ck("historical router exact", identity(data.router).git_blob === idx.historical_router.git_blob &&
     identity(data.router).sha256 === idx.historical_router.sha256);
  ck("nine frozen sources", closure.sources.length === 9 &&
     closure.sources.reduce((a,x)=>a+x.bytes,0) === 169581);
  ck("nine immutable original roles", run.origin_originals.length === 9 &&
     new Set(run.origin_originals.map(x=>x.role)).size === 9);
  ck("origin raw byte sum", run.origin_originals.reduce((a,x)=>a+x.identity.bytes,0) === 187274);
  ck("same producer manifest/result", eq(c.producer_lineage.bank.manifest,run.bank_manifest) &&
     eq(c.producer_lineage.bank.result,run.bank_result) &&
     eq(c.producer_lineage.bank.producer_source_manifest,run.producer_source_manifest));
  ck("same producer sources", eq(c.producer_lineage.producer_sources,run.producer_sources));
  ck("same producer lock", eq(c.producer_lineage.producer_environment_lock,run.runtime_lock.identity));
  ck("all origin identities retained",
     eq(c.producer_lineage.preserve_exact_origin_roles,
        run.origin_originals.map(x=>({role:x.role,identity:x.identity}))));
  ck("same restoration history",eq(c.producer_lineage.preserve_runtime_restoration_history,run.runtime_restoration));
  ck("new execution lock unbound",c.future_candidate.execution_lock === null &&
     c.training_execution_environment.current_training_complete_distribution_lock === null);
  ck("all future run fields null",Object.values(c.future_candidate).every(x=>x === null));
  ck("no runnable future request",c.runnable === false &&
     c.dispatch_authorized_by_this_document === false &&
     c.frozen_desktop_package_modified === false);
  ck("new provenance does not rewrite producer",c.producer_lineage.relocated_original_bodies_must_remain_exact === true &&
     c.producer_lineage.old_restoration_is_current_colab_installation === false);
  ck("native Torch remains unknown",c.training_execution_environment.current_training_torch_build_identity === null);
  ck("CPU F32 and deterministic semantics retained",
     c.training_execution_environment.required_device === "cpu" &&
     c.training_execution_environment.dtype === "float32" &&
     c.training_execution_environment.intraop_threads === 1 &&
     c.training_execution_environment.interop_threads === 1 &&
     c.training_execution_environment.deterministic_algorithms === true);
  ck("no cross-build equality claim",c.training_execution_environment.cross_build_F32_bitwise_equivalence_claimed === false);
  ck("algorithm parameters unchanged",eq(c.science_preservation.fixed_algorithm_parameters,bud.algorithm_parameters));
  ck("limits unchanged",eq(c.resource_contract.required,run.limits));
  ck("outer hard budgets unchanged",eq(c.resource_contract.outer_request,bud.outer_request));
  ck("raw output caps unchanged",eq(c.output_transport.raw_scientific_contract,bud.outputs));
  ck("five exact retained sources",c.science_preservation.intended_exact_sources.length === 5 &&
     c.science_preservation.intended_exact_sources.every(x=>closure.sources.some(y=>eq(x,y))));
  ck("4x4 remains 16",c.science_preservation.fixed_work.arms === 4 &&
     c.science_preservation.fixed_work.rounds_per_arm === 4 &&
     c.science_preservation.fixed_work.proposals === 16);
  ck("canonical+extra heads",17024+768 === c.science_preservation.fixed_work.maximum_total_head_emissions);
  ck("no new encoder or repeat",c.science_preservation.fixed_work.new_encoder_forwards === 0 &&
     c.science_preservation.fixed_work.automatic_retries === 0 &&
     c.science_preservation.reuse_desktop_actual_as_cloud_result === false);
  ck("new resource observations null",
     ["remote_1GiB_owned_group_memory_limit","remote_CPU_quota","remote_current_affinity","remote_current_nice",
      "remote_inherited_RLIMITs_before_training","remote_group_ownership_and_terminal_cleanup"]
      .every(k=>c.resource_contract[k] === null));
  ck("resource equivalence unproved",c.resource_contract.equivalent_to_desktop_demonstrated === false);
  ck("cooperative sublimits remain cooperative",c.resource_contract.solver_CPU_4s_and_wall_8s_are_cooperative === true);
  ck("same clock",c.resource_contract.same_absolute_clock_including_new_control_overhead === true);
  ck("LP actual success fields only",report.passed === true &&
     report.checks_passed === 237 && report.checks_total === 237 &&
     report.independent_count_tables_checked === 2116 &&
     report.terminal_elimination_records_completed === 10);
  ck("LP effective process bounds retained",eq(c.current_normal_LP_evidence.effective_limits_for_LP_only,report.effective_limits));
  ck("LP is CPython 3.13.18 path",report.runtime.python.startsWith("3.13.18 ") &&
     report.runtime.executable === "/usr/bin/python3");
  ck("LP 256MiB is AS, not cgroup",eq(report.effective_limits.RLIMIT_AS,[268435456,268435456]) &&
     !Object.prototype.hasOwnProperty.call(report,"cgroup"));
  ck("LP final state collected",collect.state === "COLLECTED" &&
     collect.outcome.compute_succeeded === true && collect.outcome.provider_terminal_state === "succeeded");
  ck("LP owned bound runtime",collect.receipts.bind.owned_runtime === true &&
     collect.receipts.bind.owned_kernel === true && collect.receipts.bind.phase === "bound");
  ck("LP release observed",collect.receipts.release.phase === "released" &&
     collect.receipts.release.owned_runtime === true && collect.effects.release.status === "confirmed");
  ck("LP actual standard CPU spec",eq(collect.receipts.bind.actual_spec,
     {accelerator:"NONE",shape:"STANDARD",variant:"DEFAULT"}));
  ck("current router version distinguished",collect.router_version ===
     "0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+adoption-v1" &&
     idx.historical_router.current_deployment_byte_identity_verified === false);
  ck("actual profile no memory quota field",
     !Object.keys(collect.receipts.bind.actual_spec).some(k=>/memory|quota|cgroup/.test(k)));
  ck("normal network claim limited",collect.execution_configuration.network === "provider_default" &&
     c.current_normal_LP_evidence.offline_library_flags_are_not_network_isolation === true);
  ck("root LP reception exact reported scope",root.total_files === 16 && root.total_bytes === 156951 &&
     root.science_rerun_for_reception === false);
  ck("historical native metadata only",hist.package_ABI_verified === false &&
     hist.model_imported === false && hist.limits_changed === false &&
     hist.installed_metadata.torch.installed_metadata_version === "2.14.1+cu130");
  ck("historical 32MiB is not current bound",hist.rlimits.RLIMIT_FSIZE.every(x=>x.value === 33554432) &&
     c.output_transport.current_training_inherited_FSIZE_limit === null);
  ck("historical membership not sanitized",hist.cgroup_membership.text === "0::/../../jupyter-children\n" &&
     hist.cgroup_mount_memory_max.text.trim() === "max");
  ck("admission runtime exact Python/Torch lock",
     f["control/admit_training_inputs.py"].includes('platform.python_version() == "3.12.3"') &&
     f["control/admit_training_inputs.py"].includes('and actual["torch"] == "2.14.1+cpu"'));
  ck("admission same lock feeds producer bank",
     f["control/admit_training_inputs.py"].includes('need(ev("runtime_lock") == lock_raw') &&
     f["control/admit_training_inputs.py"].includes('root, snapshot, bank_info = bank(plan,lock_raw)'));
  ck("admission restoration tied to current runtime",
     f["control/admit_training_inputs.py"].includes('and restored["new_python"] == runtime_info["python_path"] == plan["python"]["path"]'));
  ck("parent original finite cgroup limit",
     f["control/run_training_parent.py"].includes('memory.isdecimal() and 0 < int(memory) <= 1 << 30') &&
     f["control/run_training_parent.py"].includes('".." not in Path(groups[0]).parts'));
  ck("parent actual CPU/FSIZE not hypothetical",
     f["control/run_training_parent.py"].includes('resource.setrlimit(resource.RLIMIT_CPU, (480, 481))') &&
     f["control/run_training_parent.py"].includes('resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))'));
  ck("worker build guard and threads",
     f["sources/neural_media_worker.py"].includes('torch.__version__ == "2.14.1+cpu"') &&
     f["sources/neural_media_worker.py"].includes('torch.set_num_interop_threads(1)'));
  ck("historical router rejects private input for Colab",
     data.router.includes('if provider == "colab" and (intent.get("kaggle_internet") or any(refs.values()) or intent.get("private_input_manifest_sha256")):') &&
     data.router.includes('raise RouterError("COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")'));
  ck("historical router source/artifact caps",
     data.router.includes('if len(payload) > 262144:') &&
     data.router.includes('if len(intent["artifacts"]) > 32'));
  ck("current normal IO remains unknown",c.input_transport.current_normal_Colab_mounted_input_support === null &&
     c.output_transport.current_normal_490_file_collection_supported === null);
  ck("raw roles before dedup exact",
     295+9+9+1+1 === c.input_transport.known_old_roles_before_content_dedup.files &&
     2767770+187274+169581+5961+2971 === c.input_transport.known_old_roles_before_content_dedup.bytes);
  ck("fixed checkpoint below old FSIZE without splitting",
     bud.outputs.full_checkpoint_bytes/17 === c.output_transport.expected_checkpoint_bytes &&
     3308492 < 4194304 && 4194304 < 33554432);
  ck("scientific files/caps unchanged",485+5 === 490 && bud.outputs.success_files === 490 &&
     bud.outputs.cap_sum_plus_parent_reserve === 100628620 &&
     bud.outputs.total_cap_bytes - bud.outputs.cap_sum_plus_parent_reserve === 34676);
  ck("packing unresolved rather than free",c.output_transport.archive_creation_budget_and_placement === null &&
     c.output_transport.archive_CPU_and_storage_are_not_free_or_in_the_old_34676B_headroom === true);
  ck("all six hard gaps retain unknown observations",c.hard_gaps.length === 6 &&
     c.hard_gaps.every(x=>x.observed === null));
  return {schema:"hepta.neural-media.colab-portability-static-checks.v1",
    scope:"Pure raw-text/hash/JSON arithmetic checks only; no candidate code evaluated, imported or parsed as AST; no H or science.",
    passed:out.every(x=>x.passed), total:out.length, checks:out};
}
