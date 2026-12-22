{
  "schema": "hepta.R24.parameter-bounds.host-wrapper-source-review.v1",
  "status": "SOURCE_STATIC_COMPLETE_NATIVE_AND_PEER_PENDING",
  "diagnosis": {
    "bytes": 4848,
    "sha256": "3eb486d4a1e3f3881e3e283bcb214cb19b1399e8c3baa9f6828d1625e0db0efb",
    "git_blob": "440117ebc067e9bdbbd1c6bea098bd743a2db356",
    "normal_fullfetch": true
  },
  "prior_native_job": "1a29d7eda59-d253-9cc5",
  "prior_result": {
    "bytes": 45427,
    "sha256": "62f9e94d27078a5c52301baafd76999bbd74b50b12409f31bbe0e50f25e009b1",
    "git_blob": "516727a5204d0dd754c724bf504f4aebead53f5e"
  },
  "prior_manifest": {
    "bytes": 30924,
    "sha256": "0c4cbea8ba07567e08f0e7de8f32965aa32de1e52eafc6ecac1bd29bf7d19a62",
    "git_blob": "f81363ca649798aebe521195513bb5da92818c0a"
  },
  "decision": [
    "Preserve explicit target; use documented RUSTC_WRAPPER with empty RUSTC_WORKSPACE_WRAPPER. Only the pinned actual rustc is accepted; os.execv creates no extra compiler process.",
    "For crate invocations, add only missing linker=/usr/bin/cc and link-arg=-Wl,--threads=1. Existing target flags are not duplicated; conflicting linker/thread flags fail closed. Version queries are unchanged.",
    "Omitting --target alone may inherit build.target. Empty arrays merge in Cargo configuration and are not assumed to erase targets. No unstable feature, global configuration, permission or resource limit is changed.",
    "Private 0600 regular trace receives bounded complete argv records and fsync before exec. No symlinks/hardlinks; original 1 MiB read cap and 64-record success bound; no environment or credential logging.",
    "After actual Cargo success, require forwarding evidence for every qualified compiler artifact and specifically generic-array's host build script. Verify whole wrapper/trace again after original tests and fmt.",
    "A pre-exec forwarding record does not claim a per-compiler exit status. Cargo success, whole artifacts, actual linked tests and formatter gates remain mandatory."
  ],
  "unchanged": {
    "product_before": "263844f4dc23082ffa2d521ed281402c256db00a",
    "after": "36f1052b2618202890188e4b49d4ddd859a1b6d6",
    "control": "e6462dbbf096903cba6cc9a95373d1ea277f8bf1",
    "real_crate_files": 63,
    "real_crate_bytes": 689211,
    "original_lock_packages": 55,
    "old_positive": 1,
    "old_Rust101_semantic_negative": 2,
    "after_positive": 3,
    "filtered_per_method": 4,
    "ignored_per_method": 0,
    "resources": {
      "work_seconds": 180,
      "publication_seconds": 200,
      "H_timeout_seconds": 210,
      "child_wall_seconds": 30,
      "child_cpu_soft": 60,
      "child_cpu_hard": 61,
      "memory_bytes": 536870912,
      "child_file_size": 16777216,
      "child_open_files": 256,
      "H_cpu_quota_percent": 100,
      "H_nice": 15
    },
    "helpers": "19 inherited helpers and compile_rust/run_rust byte-identical",
    "formatter": "Actual just fmt after tests; whole tested source equality; no retest after fmt"
  },
  "static": {
    "checker": {
      "bytes": 12646,
      "sha256": "2889bb480f20da7fa5992933169a69cd6d7b410f60867a9f33f412d4406a7f8e",
      "git_blob": "5cccdc5acfe9b96dc4180460aa830423da1023d4"
    },
    "result": {
      "bytes": 9749,
      "sha256": "d7af10adb767ba7b2ca12e4d93a94fb45868aa931624075c976c57fc1054d852",
      "git_blob": "394561afb3fbe9d2d07f722279bc478c137203a7"
    },
    "checks": 385,
    "original": 282,
    "delta": 103,
    "patch": {
      "bytes": 16382,
      "sha256": "920adc7d338f46778aa76908490b68a78fd60ea30948863ccb15852b420ab653",
      "git_blob": "ffcb2877a98175e11d40ed7e2df635f3dffb7dbb"
    },
    "exact_patch_replay": [
      {
        "path": "native/parameter_request_bounds_carrier.py",
        "exact": true
      },
      {
        "path": "native/parameter_dependency_helper.py",
        "exact": true
      },
      {
        "path": "native/cargo_rustc_wrapper.py",
        "exact": true
      }
    ],
    "raw_inverse": "Both complete old source and original raw INPUT/H request reconstructed exactly except explicitly replaced new identity."
  },
  "pending": [
    "Independent source peer and ROOT-only one-shot new execution.",
    "All actual compile/test/fmt/reception gates; no new Python/Rust/H execution by this author.",
    "ROOT fresh-main comparison before canonical publication."
  ],
  "official_sources": [
    "https://doc.rust-lang.org/cargo/reference/config.html#buildrustflags",
    "https://doc.rust-lang.org/cargo/reference/environment-variables.html",
    "https://doc.rust-lang.org/cargo/reference/config.html#hierarchical-structure"
  ]
}
