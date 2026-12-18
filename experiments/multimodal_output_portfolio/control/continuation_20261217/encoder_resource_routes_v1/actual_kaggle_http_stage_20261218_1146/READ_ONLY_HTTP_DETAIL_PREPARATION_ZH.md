{
  "schema": "ordinary-kaggle-lossless-quota-diagnostic-preparation-v1",
  "status": "prepared_only_no_h_or_provider_call_by_this_agent",
  "original_root_report": {
    "h_job_id": "1a288ebf229-774e-51e1",
    "observed_window_utc": "2026-12-18T11:31:35Z/2026-12-18T11:31:38Z",
    "exit_code": 0,
    "stdout_bytes": 923,
    "elapsed_seconds": 2.893,
    "accounts": [
      "qiqian",
      "sunfo",
      "tomas"
    ],
    "authenticated": false,
    "ready": false,
    "blockers": [
      "HTTP_ERROR"
    ],
    "raw_original_read_by_this_agent": false,
    "raw_sha256": null
  },
  "argv": [
    "/home/qian-qi/.local/bin/hepta-kaggle-account",
    "qiqian",
    "batch",
    "quota"
  ],
  "normal_entrypoint_semantics": "Exactly the ordinary wrapper/account/mode/subcommand already called by base.Launcher.call during evaluate; no route or credential override.",
  "same_account_only": true,
  "invocations_max": 1,
  "normal_business_read_only": true,
  "ordinary_oauth_refresh_may_update_existing_auth_cache": true,
  "new_notebook_request_id": null,
  "new_scientific_request": false,
  "no_plan_or_submit": true,
  "normal_cli_http_timeout_seconds": 45,
  "existing_base_call_timeout_seconds": 90,
  "outer_h_limits": "ROOT binds approved ordinary management limits; no increase admitted here.",
  "required_original_evidence": [
    "argv",
    "H job identity",
    "raw stdout",
    "raw stderr",
    "exit or timeout",
    "complete/eof/durable metadata when available",
    "observation time"
  ],
  "adapter_error_fields": [
    "code",
    "message",
    "details.rpc_action",
    "details.http_status",
    "details.remote_effect_unknown",
    "details.api_error_code if present",
    "details.api_error_status if present",
    "details.required_permission if present",
    "details.denied_permission if present"
  ],
  "allowed_stage_interpretations": {
    "refresh": "Ordinary OAuth refresh before account confirmation; no notebook mutation implied.",
    "introspect": "Official token account introspection.",
    "quota": "GetAcceleratorQuotaStatistics; account may already have succeeded even if router authenticated remained false."
  },
  "compression_points": [
    "base.Launcher.call discards Kaggle details except the separately typed LOG_REPLACED cursor.",
    "Router.probe preserves only RouterError.code in blockers."
  ],
  "forbidden_inference": "authenticated=false from failed whole quota does not prove invalid credentials; HTTP_ERROR alone does not identify HTTP status or failed RPC.",
  "on_unknown": "Observe the same H identity only; no new launch or alternate entrypoint replay.",
  "on_denial": "Preserve diagnostics; no credential, route, profile or account rotation to obtain a different access result.",
  "actual_sources": [
    {
      "name": "ordinary_hepta-kaggle-account.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/ordinary_hepta-kaggle-account.txt",
      "bytes": 1076,
      "sha256": "38019d7c7fbdf23d07c22e81e40a8e5ea5a15c7cf90e919888e172ae2410d59b"
    },
    {
      "name": "ordinary_qiqian_tomas_launcher.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/ordinary_qiqian_tomas_launcher.py.txt",
      "bytes": 6490,
      "sha256": "ddcaeaea5f7d52c029962b0824ce6f8a29421af6d0a934964d3e40c620752bf2"
    },
    {
      "name": "ordinary_sunfo_launcher.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/ordinary_sunfo_launcher.py.txt",
      "bytes": 6500,
      "sha256": "8eafc6f286b23cb63616d259dc62b16d6f076b70e115a007ed2148c4e022f870"
    },
    {
      "name": "actual_qiqian_tomas_hepta_kaggle.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_qiqian_tomas_hepta_kaggle.py.txt",
      "bytes": 10637,
      "sha256": "a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de"
    },
    {
      "name": "actual_qiqian_tomas_kaggle_transport.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_qiqian_tomas_kaggle_transport.py.txt",
      "bytes": 24673,
      "sha256": "28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a"
    },
    {
      "name": "actual_sunfo_kaggle_transport.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_sunfo_kaggle_transport.py.txt",
      "bytes": 24998,
      "sha256": "54cf44baba15112b4cc6bc9b31d83bae2cbc1b9c0f7c4df0a5507368f04914e2"
    },
    {
      "name": "actual_qiqian_tomas_kaggle_create_only.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_qiqian_tomas_kaggle_create_only.py.txt",
      "bytes": 19000,
      "sha256": "cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1"
    },
    {
      "name": "actual_shared_kaggle_jobs.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_shared_kaggle_jobs.py.txt",
      "bytes": 66760,
      "sha256": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef"
    },
    {
      "name": "actual_qiqian_tomas_tool_contract.py.txt",
      "path": "/workspace/hepta-ndu-research/publication_queue/runtime_resource_read_20261218/actual_qiqian_tomas_tool_contract.py.txt",
      "bytes": 6177,
      "sha256": "5b6a7fe714fdd32506707651ee3a98d9e81846e3eaaab4db83bda13d5895f309"
    }
  ],
  "base_reference": {
    "git_blob": "7b440647992d6a19747b72552a3be602a9542584",
    "bytes": 115383,
    "sha256": "bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9"
  },
  "model_metadata_lookup": {
    "candidate": "google/embeddinggemma-2/transformers/embeddinggemma-2/1",
    "official_card": "https://www.kaggle.com/models/google/embeddinggemma-2",
    "search_result_ref": "turn954295730search0",
    "direct_open_ref": "turn991807350view0",
    "search_result_displays_version_1": true,
    "opened_page_readable_lines": 0,
    "asset_file_manifest_obtained": false,
    "numeric_model_id": null,
    "numeric_instance_id": null,
    "numeric_instance_version_id": null,
    "model_weights_downloaded": false,
    "hf_revision_equivalence_verified": false
  },
  "operations": {
    "h_calls": 0,
    "provider_calls": 0,
    "credential_or_db_file_reads": 0,
    "source_execution": 0,
    "installed_code_changes": 0,
    "git_tree_commit_ref_writes": 0
  }
}
