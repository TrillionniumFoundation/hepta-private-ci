{
  "schema": "hepta.root.prompt-cleanup-static-reception.v1",
  "base_ref": "438c7fc660d24a3487bf0b822e180a5695b70abf",
  "source_package": "8acdf9875de3ecdc2ce1046f94b39b4dfbb1f563",
  "patch_blob": "c0ff2c708e79820bd0617b4e1fda0fefcdcac2a6",
  "checks": [
    {
      "path": "codex-rs/hepta-agentd/src/prompt_runtime.rs",
      "fresh_equal_original": true,
      "forward_exact": true,
      "inverse_exact": true,
      "before_git": "c94b0503ffe74b12c832d635214bc3cc7cf88bb8",
      "after_git": "369042468d8c3dfb96b74e8376504775a7dd2f47"
    },
    {
      "path": "codex-rs/hepta-agentd/src/prompt_runtime_tests.rs",
      "fresh_equal_original": true,
      "forward_exact": true,
      "inverse_exact": true,
      "before_git": "e47c02a692de23d56e4c60cf44190dc1d71a53d3",
      "after_git": "82611aacf804db6a82cb8cf215550054a75f689f"
    }
  ],
  "added": 94,
  "deleted": 2,
  "all_original_tests_unchanged_prefix": true,
  "byte_verification": {
    "normal_host": "mac",
    "job_id": "1a28b4dc0a5-774e-66e8",
    "normal_terminal": "succeeded",
    "records": 36,
    "all_match": true,
    "data_only": true
  },
  "semantic_read": "Full patch, new80-line durable fixture, peer37, contract36, original clear_turn/commit_state/prepare/dispatch/terminal validation context. Full14-file audit is separate agent scope, not ROOT reread.",
  "candidate_executed": false,
  "compiled": false,
  "tested": false
}
