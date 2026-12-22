{
  "schema": "hepta.finite-joint-gradient.actual-independent-peer.v1",
  "reviewer": "/root/actual_native_acceptance_r28",
  "conclusion": "PASS: the original actual finite joint-gradient function qualification is completely received and independently replayed. No additional model execution occurred.",
  "original_job": "1a29fa8971f-d253-d030",
  "full_raw_replay_map": "26c8f8482645a505dbd1eec599caaa95196c24ae",
  "retrieved_complete_pins": {
    "input": {
      "bytes": 261271,
      "sha256": "84df9eafbbda1130710ab03e6660d1e0ed131f057f5552dea886a4c680733172",
      "git_blob": "21d978330609508417bc52b1c2c5fbbb76034b0f"
    },
    "request": {
      "bytes": 315783,
      "sha256": "44491f78f2da0f56d17a93f95a857cecc83ed1babc9e683a81d6a71b564e9f8c",
      "git_blob": "bb841e87c09ec84cdd972dc8cee426d42456d76a"
    },
    "launch": {
      "bytes": 38327,
      "sha256": "94d73705d0b22f6e0f0b02d3cccac02db289582da1ab98ff0030ee8952c24d9a",
      "git_blob": "cebcf7b84b29fd93bbddf286c151883933a88b1c"
    },
    "status": {
      "bytes": 730,
      "sha256": "6473f4c88828ca028cd088d6135744db071700a1fd303c26ef1efbaaedfcca05",
      "git_blob": "5a95e770f8a90d55af1d9a7a8e14989089f23c4d"
    },
    "output": {
      "bytes": 1875,
      "sha256": "19f159f6e6b4bd218edbc8d7d1558a6d72c4fcca8c053bb3ed396f922e5bfe1f",
      "git_blob": "1f2eb8fad5bfe75ecbec7a227ff976658f74402b"
    },
    "result": {
      "bytes": 196843,
      "sha256": "bdf4afcfed6415ab53e8b5c78a83fdaada25443e44d7a19f429d327d138ae16f",
      "git_blob": "2dcb1310542c548b40b601a7cccc56028a06e893"
    },
    "manifest": {
      "bytes": 32521,
      "sha256": "4f0925676dbc29e90767b74f3b04b5504d13576feff76288169032b7e0db760e",
      "git_blob": "03e6521cde56a0491a5e4ffa8bbb2019fc3175b7"
    },
    "files": {
      "bytes": 1629637,
      "sha256": "bd33206a8a3a27daf401afd156f03e17a120d46818aca3413d5cefdac0eb9fa3",
      "git_blob": "d1bb3b5c8f95ec580711593cb525cacdef1e3cba"
    },
    "expected": {
      "bytes": 113585,
      "sha256": "facb0bdc65b23c961e29aa185c1e2616561cd6fa1586c36bd28214db8d1ba1c4",
      "git_blob": "2d308d3aae9b1235377eddaeba59f47f0a028c90"
    },
    "receiver": {
      "bytes": 30704,
      "sha256": "c78de66ca67525b84b3a01d76bcca201a2e2a827f52e3abc7d073b17e36d5508",
      "git_blob": "5a29c2fb50da9444582abfdd0610e0b1bfe6806f"
    }
  },
  "replayed_full_result": {
    "bytes": 113585,
    "sha256": "facb0bdc65b23c961e29aa185c1e2616561cd6fa1586c36bd28214db8d1ba1c4",
    "git_blob": "2d308d3aae9b1235377eddaeba59f47f0a028c90"
  },
  "replayed_full_result_identical_to_ROOT": true,
  "independent_replayer": {
    "bytes": 7005,
    "sha256": "8a1ebf4522e7731fc3b1f16c0e578f1816edd3efe1ac8213386de763bf403774",
    "git_blob": "ae09811283473124af3ca60a5ca756102ea41980"
  },
  "independent_replay_map": {
    "bytes": 2835,
    "sha256": "16356d7c86dd62503a99968a23e625dce3151b13a3455c486ba7a1a010df7782",
    "git_blob": "84d0ca5712c6c653c991e23bd548b972f66b8357"
  },
  "independent_semantic_result": {
    "bytes": 2674,
    "sha256": "0f40aac0973f3e3a8ac90c4c7c75361237bc0384aa97da9607bd92ea9d0fdde2",
    "git_blob": "e7268cb05ab441e99b17f9b5f8fa1c98b6a6e3d5"
  },
  "independent_semantic_checks": 336,
  "review": [
    "Read the complete30704B receiver, the complete13721B adapter,16492B actual tests and10253B worker; verified every complete embedded original source identity. Inspected the original model checkpoint guard and exact proxy_ce. The warning in test stderr comes from checkpoint's scalar bound check; the returned model graph is not substituted or detached by that guard.",
    "Independently retrieved all10 complete ordinary-Git inputs named by the root map, including1,629,637B file representation, then recomputed every full pin and byte-exact113585B acceptance. The recorded H launch is nonreused and the same original job has durable complete success0; original stdout/stderr hex, sizes and exact final manifest/result identities agree.",
    "Every122 manifest entry is covered:72 actual generated originals including RESULT and50 exact frozen-input reconstructions explicitly labelled. Whole24 original-codec media files are represented; eight unique values recur across the three fixture phases. No claim was made that reconstructed source copies were separately downloaded from H.",
    "Actual methods:2 positive controls pass;3 intentional probability-detach mutations produce only the exact prescribed AssertionError;5 after methods pass with zero skipped/error methods. This is a synthetic new-API mutation, not evidence of a historical product bug.",
    "All four combinations of one/two-decision budget and mean/cubic preference are complete. Each compares16 entire model tensors plus one3072-coordinate embedding input. The68 tensor pairs have zero reported maximum absolute difference and equal recorded complete native word identities; all nine model/input groups have nonzero credit.",
    "The independent numerical path derives conditional second-moment/cubic cotangents and reverses the actual finite DAG. Both paths compose through the same Torch model VJP. The result is not an independent implementation of all low-level model differentiation.",
    "The same STOP parameter is perturbed at both decision levels. All four frozen centered differences pass without changing thresholds; maximum error1.3007383792285054e-7 versus2e-5. Complete model/input snapshots and parameter restoration agree.",
    "Terminal payoffs are authentic Q32 quality values of a public fixed byte catalogue. They do not vary continuously with theta. Model parameters affect the exact finite law's allocation/conditional outcome probabilities and state transitions; the separate local dy+dp example checks-40/291 against missing-dp-104/291.",
    "The external-weight convention is exactly1/8 applied once to the differentiated objective. Graph objective fields are unscaled conditional values, not evidence that the mean and cubic arms have comparable scientific quality.",
    "One actual just fmt ran after methods. Its default selector selected zero paths and excluded the two changed experiments/Python paths. All original/tested/formatted sources agree, with empty diffs; no Python-language formatter or post-format retest is claimed."
  ],
  "memory": {
    "H_requested_memory_max_bytes": 536870912,
    "after_reported_peak_process_rss_bytes": 550883328,
    "after_worker_wall_seconds": 6.667087024077773,
    "carrier_wall_seconds_before_publication": 14.618360234890133,
    "assertion": "Report the requested H limit and observed process ru_maxrss separately. This review does not establish a maximum RSS<=512MiB, cgroup peak, or cause/enforcement diagnosis."
  },
  "scope": {
    "receiver_check_count": 4402980,
    "receiver_checks_are_not_scientific_samples": true,
    "model_parameters": 827123,
    "input_leaf_coordinates": 3072,
    "foundation_encoder_forward_calls": 0,
    "foundation_encoder_parameter_vjps": 0,
    "optimizer_calls": 0,
    "TRAIN_or_EVAL_cohort": false,
    "historical_checkpoint_or_theta_ball": false,
    "uniform_F32_error_bound": false,
    "scientific_quality_or_strong_baseline_advantage": false,
    "full_gradient_words_received": false,
    "full_gradient_words_compared_and_hashed_natively": true
  },
  "reviewer_effects": {
    "H": 0,
    "Python": 0,
    "scientific_jobs": 0,
    "refs": 0,
    "source_mutations": 0,
    "ordinary_immutable_Git_blobs": true
  }
}
