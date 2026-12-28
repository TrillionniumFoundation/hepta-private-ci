"""Check a reviewed set of exact Agentd files, without starting services or supplying owners."""
from hashlib import sha256
from pathlib import Path
import json,re,sys

PINS={
    "baseline": {
        "src/main.rs": "00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319",
        "src/config.rs": "1b077f5a1876d1e1fab9874347ac19a6796c829becfe5b316c0801d5e079007a",
        "src/runtime.rs": "0035be24f409b2e00081b449419b65611f8523027bddc3f5d3f0795ed1abf462",
        "src/shared_terminal_runtime.rs": "269458ee7bf70ce8232f177a72dab8dc28a177e3d3ef5b525ba3e684920f2f8e",
        "src/objective_runtime.rs": "e4af7c80ead6152025df10e25032d26620f4fec85697ec46f683f952d6fc0780",
        "tests/support/native_capture_driver_host.rs": "41cf33d1e13896d024c77239d05951abb0613f60575de470f884a588284285d2"
    },
    "candidate": {
        "src/main.rs": "00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319",
        "src/config.rs": "97e232c7acf36316dbcc7709a0bd77dc0705dae3011bb4a0ed5cd7a3db415c20",
        "src/runtime.rs": "ad7a0bb0c9d4858573ecdc9d6cb6f00cd3471059196f2adb8daf9e9bff1df1f8",
        "src/learning_panel_host.rs": "33ec5638d85bca1b99c91b2ee5b1227ce46893912853197d1474b8fdaf28fece",
        "src/shared_terminal_runtime.rs": "e502193990426d294b63c376e286800a62a751ed81229a5895a5d1415b3df2ad",
        "src/objective_runtime.rs": "5298d60331482bf81c34c45f2bfa2b8f70f4ee7835f7855da9718f274a56d8e9",
        "tests/support/native_capture_driver_host.rs": "4c2c545130f4cd32301068a02beb0e63e46e3fbb6e7ff65ef63e58af0d34da1e",
        "tests/support/learning_fit_setup.rs": "8dddafb46d64a061a41b5e876ed2738528bf67e7a8fbd85693a2abd794a6dc0c",
        "tests/learning_runtime.rs": "0c07867f8161aa2bec2d13595557b3eaa790f3cdf1863204b2334704274962ab"
    }
}

FIELDS=("shared_terminal_bootstrap","intuition_policy_host","objective_input_owner",
        "intelligence_product_runner","intelligence_invocation_provider","plasticity_bootstrap")
FLAGS=("with_intelligence_product_runner","with_authbus_trust_file","with_authbus_checkpoint_file",
       "with_automation_effect_host_file","with_objective_profile_file","with_evidence_trust_file",
       "with_evidence_recovery_frontier_files","with_plasticity_runtime_bootstrap")


def verify(ok):
    if not ok:
        raise ValueError("source review required")


def lines(body,*need):
    result=[]
    offset=0
    for token in need:
        i=body.find(token,offset)
        verify(i>=0)
        result.append(body.count("\n",0,i)+1)
        offset=i+len(token)
    return result


def note(fn,config):
    # Only the reviewed single-level setters. Fail on a new delegation.
    start=config.index("fn "+fn+"(")
    end=config.index("\n    }",start)
    section=config[start:end]
    verify(not re.search(r"\.with_[a-z_]+\(",section))
    fields=re.findall(r"self\.(\w+)\s*=\s*",section)
    verify(1<=len(fields)<=2)
    return fields


def flow(files,profile):
    candidate=profile=="candidate"
    main=files["src/main.rs"]
    config=files["src/config.rs"]
    runtime=files["src/runtime.rs"]
    obj=files["src/objective_runtime.rs"]
    terminal=files["src/shared_terminal_runtime.rs"]
    fixture=files["tests/support/native_capture_driver_host.rs"]
    marks={}
    marks["entry"]=lines(main,"AgentdConfig::from_process_environment()","while let Some(flag)",
                         "config.with_intelligence_product_runner(","config.with_plasticity_runtime_bootstrap(",
                         "codex_hepta_agentd::run(config, arg0_paths)")
    marks["load"]=lines(config,"fn from_process_environment()","Self::load(",
                         "config.with_cognitive_retrieval_mode(","pub fn load(")
    tracked=FIELDS+(("learning_runtime",) if candidate else ())
    if not candidate:
        verify("learning_runtime" not in config+runtime)
    marks["empty"]={k:lines(config,k+": None,")[0] for k in tracked}
    setters=re.findall(r"\.(with_\w+)\(",main)
    verify(tuple(setters)==FLAGS and "install_terminal_learning" not in main)
    graph={k:note(k,config) for k in setters+["with_cognitive_retrieval_mode"]}
    possible={x for names in graph.values() for x in names}
    verify(possible.intersection(tracked)=={"intelligence_product_runner","plasticity_bootstrap"})
    marks["shared"]=lines(config,"fn with_shared_terminal_runtime(","bootstrap.require_identity(",
                           "self.intuition_policy_host.as_ref()", "bootstrap.require_policy_host(",
                           "self.shared_terminal_bootstrap = Some(")
    marks["worker"]=lines(runtime,"config.take_shared_terminal_runtime()",
                          "config.intelligence_invocation_provider()","config.objective_input_owner()",
                          "if let Some(owner) = shared_terminal_runtime",'"shared-terminal-owner"')
    marks["observation"]=lines(obj,"compile_and_publish_objective_run_v1(",
                 "if let Some(owner) = agentd.objective_input_owner.get()", "owner.observe(",
                 ".start_canonical_intelligence(", "agentd.start_current_run_start_record(&record)")
    marks["fixture"]=lines(fixture,"AgentdConfig::load(","SharedTerminalRuntimeBootstrapV1::new(",
                            ".with_intuition_policy_host(", ".with_shared_terminal_runtime(",
                            "codex_hepta_agentd::run(")
    if candidate:
        marks["runner_pair"]=lines(config,"fn with_published_committed_intelligence_v1(",
                "InvocationSource::PublishedCommitted(","self.with_intelligence_product_runner(",
                ".with_invocation_source(source)","fn require_intelligence_composition(",
                "(true, false) => Err(","agentd.intelligence.startup.invocation_provider_required",
                "(false, true) => Err(","agentd.intelligence.startup.product_runner_required",
                "(false, false) | (true, true) => Ok(")
        marks["learning"]=lines(runtime,"config.require_intelligence_composition()?",
                    "config.take_learning_runtime()","if let Some(owner) = learning_runtime",'"learning-owner"')
        marks["terminal"]=lines(config,"fn install_terminal_learning(","self.require_empty_learning_runtime()?",
                    "self.shared_terminal_bootstrap.as_ref()","terminal.learning_channel()?",
                    "self.learning_runtime = Some(")
        marks["writer"]=lines(terminal,"fn learning_channel(",".with_writer(",
                    "AgentdLearningRuntimeV1::channel(","self.terminal.clone()")
        panel=files["src/learning_panel_host.rs"]
        marks["panel"]=lines(panel,"fn install(", "config.install_terminal_learning()?",
                *(f"let ({n}," for n in ("experience","dataset","training","evaluation","proposal","selection")),
                "fn take_pending_use(", "fn confirm_panel_use(", ".confirm_panel_use(")
        marks["test_handle"]=lines(files["tests/learning_runtime.rs"], "DriverHost::start_configured(",
                         "AgentdLearningRuntimeV1::channel(", "config.with_learning_runtime(")
        marks["test_fit"]=lines(files["tests/support/learning_fit_setup.rs"],
                   "config.install_terminal_learning()?", "ready.lane.bind(",
                   "ready.lane.drive(", "Progress::Pending(Stage::Evaluation)",
                   "responses::start_mock_server()", "host::DriverHost::start_configured(",
                   "install(&mut config", "config.install_terminal_learning(),",
                   '[(left, "read"), (right, "abstain")]')
    else:
        verify("require_intelligence_composition" not in config+runtime)
    fields=sorted(set(tracked)-possible)
    return dict(call_sites=marks,writes=graph,unconfigured=fields,paired_start_check=candidate)


def check(profile,files):
    verify(set(files)==set(PINS[profile]))
    for p,d in PINS[profile].items():
        verify(sha256(files[p].encode()).hexdigest()==d)
    return flow(files,profile)


def review(profile,files):
    original=check(profile,files)
    mods=[("src/main.rs","with_plasticity_runtime_bootstrap","with_shared_terminal_runtime"),
          ("src/config.rs","self.plasticity_bootstrap =","self.intuition_policy_host ="),
          ("src/config.rs","objective_input_owner: None","objective_input_owner: Some(owner)"),
          ("src/runtime.rs","config.take_shared_terminal_runtime()","None"),
          ("src/objective_runtime.rs","owner.observe(","owner.other("),
          ("tests/support/native_capture_driver_host.rs",".with_intuition_policy_host(",".other(")]
    if profile=="candidate":
        mods.extend([("src/runtime.rs","config.require_intelligence_composition()?","()"),
                     ("src/learning_panel_host.rs","let (training,","let (something,"),
                     ("src/shared_terminal_runtime.rs","self.terminal.clone()","other.clone()"),
                     ("tests/support/learning_fit_setup.rs","ready.lane.drive(","ready.lane.other(")])
    refused=0
    for fn,source,target in mods:
        verify(source in files[fn])
        modified=dict(files)
        modified[fn]=modified[fn].replace(source,target)
        try:
            # The structural checks must notice these examples even without the file digest.
            flow(modified,profile)
        except ValueError:
            refused+=1
        else:
            raise AssertionError(source)
    original["mutation_checks"]=refused
    original["profile"]=profile
    return original


if __name__=="__main__":
    name=sys.argv[1]
    if len(sys.argv)==3 and sys.argv[2]=="--snapshot":
        sources=json.loads(Path("reviewed.json").read_bytes())
    else:
        pkg=Path(sys.argv[2]) if len(sys.argv)==3 else Path(__file__).resolve().parents[2]/"codex-rs/hepta-agentd"
        sources={p:(pkg/p).read_bytes().decode() for p in PINS[name]}
    print(json.dumps(review(name,sources),sort_keys=True,separators=(",",":")))
