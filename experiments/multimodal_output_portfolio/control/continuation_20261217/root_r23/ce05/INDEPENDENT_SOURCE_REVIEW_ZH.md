{
  "schema": "hepta.CE05.independent-source-peer.v1",
  "verdict": "NO_BLOCKING_SOURCE_DEFECT_FOUND_FOR_ONE_BOUNDED_ROOT_QUALIFICATION",
  "source_only": true,
  "native_qualification_pending": true,
  "reviewer": "/root/native_review_r20",
  "delivery": {
    "bytes": 12341,
    "sha256": "36da277e03aec670ca1fb94a75f9e0ecc720120dd7b2603052e27954868c419a",
    "git_blob": "f85722e43dc576c8ed23fb47535ddec84cc14b39"
  },
  "carrier": {
    "bytes": 30907,
    "sha256": "7932681b7e47e55e6c7539ab189fd21e927a9b7e8cebbb26cfc871b4762afd3c",
    "git_blob": "5e78bd3dcdc5a11e98c8331b062baf09994433d7"
  },
  "input": {
    "bytes": 105214,
    "sha256": "3366d94a04302f4be18550b755d68d5bfa00b0563ef4aff6f001799cf7bb65aa",
    "git_blob": "aca76e3742747554bb4291e1b547b323c6eabfe7"
  },
  "request": {
    "bytes": 143730,
    "sha256": "8c98b8485b08f12c9c76fac7e7d0b1c79d91ec86d52c07f537bbc91b0114de15",
    "git_blob": "a3e24235f5685ebe8a52f833ccf8a31ccfb734ea"
  },
  "manual_and_identity_checks": [
    {
      "name": "only CE evaluation order changes",
      "passed": true
    },
    {
      "name": "full fetched postimages equal exact carrier payloads",
      "passed": true
    },
    {
      "name": "full fetched baseline modules equal carrier closure",
      "passed": true
    },
    {
      "name": "exact raw stdin preserved",
      "passed": true
    },
    {
      "name": "byte-identical already native-qualified strict parser",
      "passed": true
    },
    {
      "name": "qualified fixed executable fields identical",
      "passed": true
    },
    {
      "name": "independent full181 static result replay exact",
      "passed": true
    },
    {
      "name": "both product hunks exact complete replay",
      "passed": true
    },
    {
      "name": "JS finite uniform controls expose cancellation; no Rust claim",
      "passed": true
    },
    {
      "name": "equal-distribution acceptance counterexample in represented arithmetic",
      "passed": true
    }
  ],
  "author_static_reexecution": {
    "checks": 181,
    "entire_result_exact": true,
    "source": {
      "bytes": 12209,
      "sha256": "10d40b966f00e3ced5dfddcacb8055fb01c292258f3665b66a0dcebe8253a2aa",
      "git_blob": "d3e0ee2b4532f164b546fb3e5096685310d1310f"
    },
    "result": {
      "bytes": 1484,
      "sha256": "369bdabd619f0ee7818db9f7f54ab485f3f5814337ff798771fd5283f81fa0b3",
      "git_blob": "961a801345e37c1c8b95cc9b65d506f9f4efcb03"
    }
  },
  "product_patch_replay": [
    {
      "path": "tools/hcsn/qvi_sensitivity_20261221/training_common.rs",
      "additions": 1,
      "deletions": 1,
      "full_replay": true
    },
    {
      "path": "tools/hcsn/qvi_sensitivity_20261221/test_training_common_ce.rs",
      "additions": 66,
      "deletions": 0,
      "full_replay": true
    }
  ],
  "represented_JS_arithmetic": {
    "scope": "Source-level independent arithmetic demonstration only; not native Rust outcomes",
    "rows": [
      {
        "offset_f64_hex": "0000000000000000",
        "old": 2.302585092994046,
        "after": 2.302585092994046,
        "expected": 2.302585092994046,
        "absolute_old_error": 0
      },
      {
        "offset_f64_hex": "41d0000000000000",
        "old": 2.3025851249694824,
        "after": 2.302585092994046,
        "expected": 2.302585092994046,
        "absolute_old_error": 3.1975436520781386e-8
      },
      {
        "offset_f64_hex": "4350000000000000",
        "old": 4,
        "after": 2.302585092994046,
        "expected": 2.302585092994046,
        "absolute_old_error": 1.697414907005954
      },
      {
        "offset_f64_hex": "4360000000000000",
        "old": 0,
        "after": 2.302585092994046,
        "expected": 2.302585092994046,
        "absolute_old_error": 2.302585092994046
      },
      {
        "offset_f64_hex": "c360000000000000",
        "old": 4,
        "after": 2.302585092994046,
        "expected": 2.302585092994046,
        "absolute_old_error": 1.697414907005954
      }
    ],
    "old_false_acceptance": true
  },
  "scientific_review": [
    "The centered CE expression is algebraically equal to logsumexp(logits)-logits[label] for finite valid inputs and avoids adding a large shared offset back before cancellation. The softmax probabilities and gradient array are byte-identical source expressions.",
    "Tests compile the actual training_common.rs and actual hcsn_qvi.rs through Rust module paths; the CE function is not copied into a surrogate. Constants/types satisfy its parent imports. The test bodies call only the real cross_entropy and argmax helpers, with no Model::forward, fixture load, optimizer, model CLI, or data file.",
    "The ordinary uniform method checks three labels and every gradient coordinate. The offset method covers four exact powers-of-two shifts and three labels after repair; the old method will stop at its first assertion, so a native first failure does not mean all old shift iterations executed.",
    "The candidate-gate method first compares actual gradients and argmax for two uniform distributions, then tests the literal strict after < before -1e-10 condition. The old semantic failure must match its own sentinel.",
    "This fix covers the numerical function's domain. It does not prove these synthetic offsets are reachable from the frozen real model, nor prove historical persisted metrics were corrupted."
  ],
  "carrier_review": [
    "Fresh private root ndu-r22-ce05-native-v1; same fixed 1 CPU,512 MiB,nice15 and work180/publication200/H210 seconds. The existing child limits and bounded complete spool capture are preserved; no dependencies or settings are widened.",
    "Two real rustc --test compiles with exact three-method collections. Compilation or allocator failure cannot substitute for a CE counterexample.",
    "Exactly one old positive must exit0; two old semantic tests must each exit101 with one named test failed, zero ignored/measured, two filtered, and the required panic sentinel. All three after tests must each exit0 with one pass and the same zero-skip counts.",
    "Three new full stderr allocator confirmations are required: rustc --version plus the two compiles, each paired with actual rc0. The unchanged strict parser and exact interpreter reuse CE01 v4's actual35-case qualification; none are relabeled as new CE05 tests.",
    "All tests precede actual just fmt. The original formatter selects the two changed Rust files. All six tested source views and both payloads must remain exact; format-induced changes fail qualification, and no retest occurs after fmt.",
    "Actual tools, support files, source views and compiled binaries are checked again. Whole logs and originals remain in the private evidence manifest. Root must require actual terminal exit0 and complete durable output; product_gate_complete inside a prepublication result alone is insufficient."
  ],
  "source_seals": {
    "audited_commit": "22e9f7df460818ba9aaeadd0e08961ca1e81abda",
    "observed_main_commit": "428840f3ff7843c6b8b59541523be94ec9832ddb",
    "observation_is_not_future_lease": true,
    "historical_PROTOCOL_unchanged": true,
    "publish_requires_fresh_same_preimages_and_no_conflicting_test_path": true
  },
  "pending": [
    "ROOT-only native dispatch of the exact preserved request",
    "Actual old1/old2/after3 evidence and zero-skip/semantic witnesses",
    "Actual format0 with source bytes unchanged",
    "Whole original output acceptance and current-main preimage check before canonical publication"
  ],
  "reviewer_actions": {
    "H_calls": 0,
    "native_runs": 0,
    "Python_or_Rust_compiles": 0,
    "model_calls": 0,
    "dependency_installs": 0,
    "ref_mutations": 0
  }
}
