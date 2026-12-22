function buildPublicStateCreditNative(I, x) {
  const need = (ok, message) => { if (!ok) throw Error("bridge native builder: " + message); };
  const pin = value => I.pinText(value);
  const fixed = {
    bridge: "c19865ade11778f6abe0d8effffe8ee2c1da9923",
    tests: "02b08c04ef7274869ccc1b74b9fbf6b9bd173ff1",
    model: "281650ab9c84f747bf87d44b771c5837e12ae51b",
    codec: "1e6ede5207f0a41ab642e5d551460e025e1b5f97",
    control: "49444e16d3ffc427de77034e2fd7dacffdd98419",
    delta: "b7983e0519d06bfa2ab6cac7cc76dda6250596e8",
    carrier: "e84fa394b581f5e3199a478ceed8681fcb2e20af",
    worker: "d3f1e9c023e6d45938c42589bcdb941842ba9141",
    prior_input: "7c301c6f37bf23da91294039d2ee7d9054f05253",
    backend: "de82dac344ab7c3901805649e3dcb077f34a7a2b",
    python_info: "95eb4ad0a2b9d8a14754cc76a1070b3b2e780af1",
  };
  for (const [name, sha] of Object.entries(fixed)) {
    need(typeof x[name] === "string" && pin(x[name]).git_blob === sha, "whole " + name);
  }
  need(Object.keys(x).length === Object.keys(fixed).length, "exact builder inputs");
  const root = "/home/qian-qi/HeptaRuntimeTasks/ndu-public-state-credit-native-v1";
  const prefix = "experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/public_state_encoder_bridge/";
  const prior = JSON.parse(x.prior_input);
  const records = x.backend.trim().split("\n").map(line => JSON.parse(line));
  need(records.length === 2, "whole original two-line runtime observation");
  const backend = records[1];
  need(backend.collection_complete === true && backend.python === "3.12.3" &&
    backend.torch === "2.14.1+cpu" && backend.torch_git_version === "5c4886908584029761b579af026dcfb627c84070" &&
    backend.torch_config_sha256 === "cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc" &&
    Object.keys(backend.query_errors).length === 0 && backend.identity_files.length === 12 &&
    backend.uniform_error_bridge_proved === false, "qualified runtime observation, no error bridge");
  const info = JSON.parse(x.python_info);
  need(info.path === backend.python_file.path && info.size === backend.python_file.bytes &&
    info.sha256 === backend.python_file.sha256, "prior independent regular Python identity");
  const row = (path, content, more={}) => ({path, ...pin(content), content, ...more});
  const baseline = [
    row(prefix+"source_dependencies/neural_media_codecs.py",x.codec),
    row(prefix+"source_dependencies/neural_media_model.py",x.model),
  ];
  const payloads = [
    row(prefix+"public_state_encoder_bridge.py",x.bridge,{new:true}),
    row(prefix+"test_public_state_encoder_bridge.py",x.tests,{new:true}),
  ];
  const control = row(payloads[0].path,x.control,{new:false,before:pin(x.bridge)});
  const expected = arm => [...baseline,...payloads].map(r => ({
    path:r.path,...pin(arm==="control" && r.path===control.path ? x.control : r.content)
  }));
  const cls = "test_public_state_encoder_bridge.PublicStateAndCreditTests.";
  const methods = [
    "test_payload_is_retained_beyond_latent",
    "test_plant_context_and_budget_are_retained",
    "test_private_sign_is_not_a_state_coordinate",
    "test_cached_or_disconnected_tape_is_rejected",
    "test_actual_fusion_credit_composes_once",
  ].map(s=>cls+s);
  const input = {
    schema:"hepta.public-state-credit.native-input.v1",
    root,
    source_delivery:"cb107079c106bf3205796f3cc885c700461cd31e",
    source_peer:"12d7081fd6bbdbb04f851ef93adfc1eebe200903",
    limits:{
      work_seconds:180,publication_seconds:200,H_timeout_seconds:210,
      child_wall_seconds:45,worker_publication_seconds:40,
      child_cpu_soft:45,child_cpu_hard:46,child_address_space_bytes:1073741824,
      H_memory_max_bytes:536870912,child_file_size:16777216,child_open_files:256,
      H_cpu_quota_percent:100,H_nice:15,
    },
    carrier_source:pin(x.carrier),
    worker:{...pin(x.worker),content:x.worker},
    baseline_sources:baseline,
    payloads,
    negative_control:control,
    negative_control_delta:{...pin(x.delta),content:x.delta},
    expected_sources:{control:expected("control"),after:expected("after")},
    support:prior.support,
    fixed_tools:{...prior.fixed_tools,
      "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustfmt":
        prior.compiler_tools["/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustfmt"]},
    formatter_uv:prior.formatter_uv,
    torch_python:{path:info.path,bytes:info.size,sha256:info.sha256,
      mode:info.metadata.mode,uid:info.metadata.uid,gid:info.metadata.gid},
    runtime_files:backend.identity_files,
    runtime_expected:{
      python:backend.python,torch:backend.torch,torch_git_version:backend.torch_git_version,
      torch_config_sha256:backend.torch_config_sha256,torch_threads:[1,1],
      torch_root:backend.torch_root,default_dtype:backend.queries.default_dtype,
      cpu_autocast:backend.queries.autocast_cpu_enabled,inference_mode:false,grad_enabled:true,
    },
    prior_actual_runtime:{
      bounded_probe:"6bafb11743d2216576a93b53a6736a0044066cc8",
      complete_identity_observation:pin(x.backend),regular_python_file_info:pin(x.python_info),
      scope:"Existing observed on-disk CPU runtime only; no uniform floating-point error or loaded-mapping attestation.",
    },
    python_modules:{
      neural_media_codecs:baseline[0].path,
      neural_media_model:baseline[1].path,
      public_state_encoder_bridge:payloads[0].path,
      test_public_state_encoder_bridge:payloads[1].path,
    },
    python_all_ids:[...methods].sort(),
    python_plans:{
      old_positive:{tests:[methods[2],methods[4]],expected_exit_code:0},
      old_negative:{tests:[methods[0],methods[1],methods[3]],expected_exit_code:1},
      after:{tests:methods,expected_exit_code:0},
    },
    failure_trace_witnesses:[
      "self.assertNotEqual(left.key(), right.key())",
      "self.assertNotEqual(root.key(), child.key())",
    ],
    subtest_reasons:["cache leaf","wrong expansion bytes","unused parameter"],
    scope:{
      real_initial_runs_only_in:"test_actual_fusion_credit_composes_once",
      fixture:"Existing prepared sparse adapter and synthetic unit parameter; no pretrained encoder.",
      synthetic_negative_control:true,historical_product_counterexample:false,
      foundation_encoder_calls:0,foundation_encoder_parameter_vjps:0,R3_runs:0,
      optimizer_calls:0,dependency_installations:0,model_cli_runs:0,
      leaf_cache_cotangent_is_encoder_parameter_credit:false,
      same_frozen_R3_study_modified:false,
    },
    formatter_contract:{
      order:"tests then actual just fmt; no post-format tests",
      expected_selected_paths:[],expected_excluded_changed_paths:payloads.map(r=>r.path).sort(),
      owning_python_formatter_claim:false,
    },
  };
  const inputText=JSON.stringify(input,null,2)+"\n";
  need(pin(inputText).bytes<=1024*1024,"whole bounded stdin");
  const request={
    host:"rog",executable:"/usr/bin/python3",
    args:["-I","-B","-c",x.carrier,pin(inputText).sha256],cwd:"/",
    env:{PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"},
    cpu_quota_percent:100,memory_max_bytes:536870912,nice:15,timeout_seconds:210,
    stdin:inputText,
    idempotency_key:"ndu-public-state-credit-native-v1-"+pin(x.carrier).sha256.slice(0,12)+"-"+pin(inputText).sha256.slice(0,12),
  };
  return {input, inputText, request, requestText:JSON.stringify(request,null,2)+"\n"};
}