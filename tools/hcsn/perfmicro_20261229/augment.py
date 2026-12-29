"""Insert clock samples only in existing private test modules."""
AUTH='hepta-agentd/src/authbus_dispatch_tests.rs'
OWNER='hepta-agentd/src/objective_published_commit_tests.rs'
TERMINAL='hepta-agentd/src/objective_published_terminal_tests.rs'
CARGO='hepta-agentd/Cargo.toml'
SAMPLE='hepta-agentd/src/objective_published_sample_tests.rs'
CALL='crate::authbus_dispatch::tests::study_interval'
NEW='''
pub(crate) fn study_interval(name:&str){
    #[cfg(target_os="linux")]
    if std::env::var_os("HEPTA_OWNER_SCHEDULER").is_some() {
        let t=rustix::time::clock_gettime(rustix::time::ClockId::ProcessCPUTime);
        let n=u64::try_from(t.tv_sec).unwrap()*1_000_000_000+u64::try_from(t.tv_nsec).unwrap();
        println!("SUBPOINT {name} {n}");
    }
    #[cfg(not(target_os="linux"))]
    let _=name;
}
'''
DEV='''
[target.'cfg(target_os = "linux")'.dev-dependencies]
rustix = { workspace = true, features = ["time"] }
'''
MARKS={
    AUTH:[
        ('        let frontier =\n            match empty_schema::actor','fleet'),
        ('        let checkpoint = serde_json::json!','copy'),
        ('        let cognitive =\n            codex_hepta_cognitive_store::DurableCognitiveStore::open','registry'),
        ('        state.attach_cognitive_store(Arc::new(cognitive)).unwrap();','actor_db'),
        ('        let host = TextIngress::open(\n            fixture.state.identity(),','trust'),
        ('        assert!(fixture.state.authbus.set(Arc::new(host)).is_ok());','ingress'),
    ],
    OWNER:[
        ('    let runner = published_committed::runner','preflight'),
        ('    let evaluated = Arc::new(Mutex::new(Vec::new()));','runner'),
        ('        let mut run = published_committed::open(','verify_record'),
        ('        if case == Case::Substituted {\n            run.inputs.objective_envelope.locale','requested'),
        ('                let (mut policy, writer, retained) = policy::sign_for_terminal(','selected'),
        ('                assert!(sink.lock().unwrap().replace((writer, retained)).is_none());','signed'),
        ('    // Report the control error first.','admitted'),
    ],
    TERMINAL:[
        ('    let dispatched = control(','witness'),
        ('    let memory_owner = Arc::new(','install'),
        ('    let access = CognitiveAccess::agent_private(memory_owner.owner_agent_id().clone());','sensor_db'),
        ('    let memory = memory_owner','source'),
        ('    let grant = SharedExperienceGrantV1 {','remember'),
        ('    let observation = NativeTerminalObservationV1 {','spawned'),
        ('    let binding = prepared.binding();','bound'),
        ('    let mut altered = packet.clone();','auth_pair'),
        ('    let bound = binding.clone();','bad_sig_checked'),
        ('    let snapshot = sink.with_writer(|w| w.snapshot()).unwrap().unwrap();','append'),
    ],
}

def apply(name,raw):
    if name==CARGO:
        assert DEV.splitlines()[1] not in raw
        return raw+DEV
    previous=raw
    for token,point in MARKS[name]:
        assert raw.count(token)==1,(token,raw.count(token))
        prefix=token[:len(token)-len(token.lstrip())]
        raw=raw.replace(token,prefix+CALL+'("'+point+'");\n'+token)
    assert ''.join(s for s in raw.splitlines(keepends=True) if CALL not in s)==previous
    return raw+(NEW if name==AUTH else '')
