//! Four original producers and eight independent cold consumer processes.
//! Native work exists only in the producer branch, with frozen f0 transport.
use super::*;
use serde_json::Value;
use serde_json::json;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::process::ExitStatusExt;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

const LIBRARY_SHA: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";
const BRIDGE_SHA: &str = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38";
const CASES: [(&str, u8, i32, &str); 4] = [
    ("sparse_low", 1, MEM_Q24 / 2, "action.read.alternate"),
    ("sparse_high", 3, MEM_Q24 / 2, "action.read"),
    ("mem_low", 2, MEM_Q24 / 4, "action.read.alternate"),
    ("mem_high", 2, 3 * MEM_Q24 / 4, "action.read"),
];

#[path = "intelligence_mem_native_port_fixture.rs"]
mod native_port;
use native_port::NativeMemPort;
#[path = "intelligence_sparse_mem_native_records.rs"]
mod records;
use records::*;
#[path = "intelligence_sparse_mem_clock_fixture.rs"]
mod clock;
use clock::*;

struct ClockTrace {
    file: std::fs::File,
    records: usize,
    domain: Option<Value>,
}
impl ClockTrace {
    fn new(path: &Path) -> Self {
        Self {
            file: OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(path)
                .expect("new clock trace"),
            records: 0,
            domain: None,
        }
    }
    fn sample(&mut self, phase: &str) -> crate::AgentdSparseMemClockSampleV1 {
        let (sample, mut record) = actual_clock_record();
        let object = record.as_object_mut().expect("clock record");
        object.insert("phase".to_owned(), json!(phase));
        object.insert("call".to_owned(), json!(self.records + 1));
        self.file
            .write_all(&serde_json::to_vec(&record).expect("clock JSON"))
            .expect("clock bytes");
        self.file.write_all(b"\n").expect("clock newline");
        self.file.sync_data().expect("clock trace sync");
        if let Some(domain) = &self.domain {
            assert_eq!(domain, &record["domain"]);
        }
        self.domain = Some(record["domain"].clone());
        self.records += 1;
        sample
    }
}

fn producer(path: &Path, name: &str, observation: u8, mem_value: i32) {
    let bridge =
        PathBuf::from(std::env::var_os("HEPTA_COMPOSITE_BRIDGE").expect("explicit bridge"));
    let library =
        PathBuf::from(std::env::var_os("HEPTA_COMPOSITE_LIBRARY").expect("explicit library"));
    let mut native = NativeMemPort::new(&bridge, &library, &path.join("NATIVE.jsonl"))
        .expect("frozen original native artifacts");
    let value = two_actions();
    let input = canonical_input(&value);
    let template = codex_hepta_intuition::canonical_calibrated_request_digest_v1(
        &value.inputs.intuition_request,
    )
    .expect("template");
    let (_, query) = produce(path, &value, observation, mem_value, &mut native);
    assert_eq!(
        (native.attempts, native.calls, native.known_not_started),
        (5, 5, 0)
    );
    let (observed, raw_clock_reading) = actual_clock_record();
    let lower = raw_clock_reading["lower_bound_micros"]
        .as_u64()
        .expect("producer floor endpoint");
    let deadline = lower
        .checked_add(READ_DEADLINE)
        .expect("conservative original deadline");
    let clock_record = raw_clock_reading["domain"].clone();
    assert_eq!(clock_record["epoch"], observed.epoch.to_string());
    let use_ = crate::AgentdSparseMemReadUseV1::new(
        &input,
        &value.inputs.intuition_request,
        query.clone(),
        observed.epoch,
        deadline,
    )
    .expect("original read-use");
    write_json(&path.join("QUERY.json"), &query_json(&query));
    let owner = owner_bytes(path);
    write_json(
        &path.join("PRODUCER.json"),
        &json!({
            "case":name, "pid":std::process::id(), "sparse_observation":observation, "mem_value_q24":mem_value,
            "sparse_model_calls":1, "native_calls":native.calls, "native_ns":native.native_ns, "transport_attempts":native.attempts,
            "known_not_started":native.known_not_started, "unknown_f0_attempts":native.attempts-native.calls-native.known_not_started,
            "library_sha256":LIBRARY_SHA, "bridge_sha256":BRIDGE_SHA,
            "input":input_json(&input), "template_digest":template.to_string(), "query_digest":query.identity_digest().expect("query").to_string(),
            "read_use_digest":use_.identity_digest().to_string(), "clock_epoch":observed.epoch.to_string(),
            "clock_sample_micros":observed.micros, "clock_lower_bound_micros":lower, "absolute_deadline_micros":deadline,
            "clock_domain":clock_record, "raw_clock_reading":raw_clock_reading,
            "query_file_sha256":Digest32::of_bytes(&std::fs::read(path.join("QUERY.json")).expect("query bytes")).to_string(),
            "journal_sha256":Digest32::of_bytes(&owner.0).to_string(), "witness_sha256":Digest32::of_bytes(&owner.1).to_string()
        }),
    );
    drop(native);
    std::fs::File::open(path)
        .expect("producer directory")
        .sync_all()
        .expect("producer directory fsync");
}

async fn cold_consumer(path: &Path, role: &str, observation: u8, mem_value: i32, selected: &str) {
    // A cold consumer has neither transport configuration nor a constructed port.
    assert!(std::env::var_os("HEPTA_COMPOSITE_BRIDGE").is_none());
    assert!(std::env::var_os("HEPTA_COMPOSITE_LIBRARY").is_none());
    let producer = read_json(&path.join("PRODUCER.json"), /*maximum*/ 16_384);
    let query_raw = read_bytes(&path.join("QUERY.json"), /*maximum*/ 16_384);
    assert_eq!(
        Digest32::of_bytes(&query_raw).to_string(),
        producer["query_file_sha256"].as_str().expect("query SHA")
    );
    let query = query_from_json(&serde_json::from_slice(&query_raw).expect("original query JSON"));
    assert_eq!(
        query.identity_digest().expect("query").to_string(),
        producer["query_digest"].as_str().expect("query identity")
    );
    let value = two_actions();
    assert_eq!(input_json(&canonical_input(&value)), producer["input"]);
    assert_eq!(
        codex_hepta_intuition::canonical_calibrated_request_digest_v1(
            &value.inputs.intuition_request
        )
        .expect("template")
        .to_string(),
        producer["template_digest"]
            .as_str()
            .expect("template identity")
    );
    let epoch = producer["clock_epoch"]
        .as_str()
        .expect("epoch")
        .parse()
        .expect("epoch digest");
    let deadline = producer["absolute_deadline_micros"]
        .as_u64()
        .expect("deadline");
    let use_ = crate::AgentdSparseMemReadUseV1::new(
        &canonical_input(&value),
        &value.inputs.intuition_request,
        query,
        epoch,
        deadline,
    )
    .expect("same original use");
    assert_eq!(
        use_.identity_digest().to_string(),
        producer["read_use_digest"]
            .as_str()
            .expect("read-use identity")
    );
    let before = owner_bytes(path);
    let clocks = Arc::new(Mutex::new(ClockTrace::new(
        &path.join(format!("{role}.CLOCK.jsonl")),
    )));
    let start = clocks.lock().expect("clock trace").sample("start");
    assert_eq!(start.epoch, epoch);
    let clock_record = clocks
        .lock()
        .expect("clock trace")
        .domain
        .clone()
        .expect("observed clock domain");
    assert_eq!(clock_record, producer["clock_domain"]);
    let source = source(
        &value,
        LIBRARY_SHA.parse().expect("frozen library identity"),
    );
    let stage_clock = Arc::clone(&clocks);
    let result = consume_original_use(value, path, &source, use_, ReturnMode::Exact, move || {
        stage_clock.lock().expect("clock trace").sample("stage")
    })
    .await;
    assert_ready(&result, observation, mem_value, selected);
    let end = clocks.lock().expect("clock trace").sample("end");
    assert_eq!(clocks.lock().expect("clock trace").records, 7);
    assert_eq!(end.epoch, epoch);
    assert!(start.micros <= end.micros && end.micros < deadline);
    assert_eq!(owner_bytes(path), before);
    assert_eq!(
        Digest32::of_bytes(&before.0).to_string(),
        producer["journal_sha256"]
            .as_str()
            .expect("journal identity")
    );
    assert_eq!(
        Digest32::of_bytes(&before.1).to_string(),
        producer["witness_sha256"]
            .as_str()
            .expect("witness identity")
    );
    write_json(
        &path.join(format!("{role}.json")),
        &json!({"role":role, "pid":std::process::id(),
        "clock_epoch":epoch.to_string(), "absolute_deadline_micros":deadline, "start_micros":start.micros, "end_micros":end.micros,
        "clock_domain":clock_record, "clock_samples":7,
        "read_use_digest":producer["read_use_digest"], "native_calls":0, "sparse_model_calls":0,
        "journal_sha256":producer["journal_sha256"], "witness_sha256":producer["witness_sha256"], "observed":observed_json(&result)}),
    );
}

fn child_process(root: &Path, path: &Path, case: &str, role: &str) -> Value {
    let executable = std::env::current_exe().expect("original test binary");
    let (_, test) = concat!(
        module_path!(),
        "::real_hia_sparse_mem_pair_drives_two_causal_choices_in_cold_processes"
    )
    .split_once("::")
    .expect("remove crate prefix for the exact libtest name");
    let args = [
        "--exact",
        test,
        "--ignored",
        "--nocapture",
        "--test-threads=1",
    ];
    write_json(
        &path.join(format!("{role}.BEGIN.json")),
        &json!({"parent_pid":std::process::id(),
        "executable":executable, "argv":args, "case":case, "role":role,
        "source_scope":"same qualification binary; producer versus cold consumer branch"}),
    );
    let stdout = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path.join(format!("{role}.stdout")))
        .expect("new child stdout");
    let stderr = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path.join(format!("{role}.stderr")))
        .expect("new child stderr");
    let mut command = Command::new(&executable);
    command
        .args(args)
        .env("HEPTA_COMPOSITE_ROOT", root)
        .env("HEPTA_COMPOSITE_ROLE", role)
        .env("HEPTA_COMPOSITE_CASE", case)
        .stdout(Stdio::from(stdout.try_clone().expect("stdout handle")))
        .stderr(Stdio::from(stderr.try_clone().expect("stderr handle")));
    if role != "producer" {
        command
            .env_remove("HEPTA_COMPOSITE_BRIDGE")
            .env_remove("HEPTA_COMPOSITE_LIBRARY");
    }
    let mut child = command.spawn().expect("start one original child attempt");
    let pid = child.id();
    let status = child.wait().expect("child terminal status");
    stdout.sync_all().expect("child stdout fsync");
    stderr.sync_all().expect("child stderr fsync");
    let receipt = json!({"case":case, "role":role, "parent_pid":std::process::id(), "pid":pid,
        "exit_code":status.code(), "signal":status.signal(), "success":status.success()});
    write_json(&path.join(format!("{role}.EXIT.json")), &receipt);
    assert!(
        status.success(),
        "original {case}/{role} failed; retain evidence without retry"
    );
    receipt
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires frozen HIA artifacts and a new evidence root; launches 12 explicit child processes"]
async fn real_hia_sparse_mem_pair_drives_two_causal_choices_in_cold_processes() {
    let root =
        PathBuf::from(std::env::var_os("HEPTA_COMPOSITE_ROOT").expect("explicit evidence root"));
    assert!(root.is_absolute());
    if let Some(role) = std::env::var_os("HEPTA_COMPOSITE_ROLE") {
        let role = role.to_str().expect("role");
        let case = std::env::var("HEPTA_COMPOSITE_CASE").expect("case");
        let (name, observation, mem_value, selected) = CASES
            .into_iter()
            .find(|(name, ..)| *name == case)
            .expect("declared case");
        let path = root.join(name);
        match role {
            "producer" => producer(&path, name, observation, mem_value),
            "consumer" | "duplicate" => {
                cold_consumer(&path, role, observation, mem_value, selected).await
            }
            _ => panic!("unknown child role"),
        }
        return;
    }
    assert!(std::env::var_os("HEPTA_COMPOSITE_CASE").is_none());
    {
        use std::os::unix::fs::DirBuilderExt;
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&root)
            .expect("new evidence root, never reused");
    }
    let mut cases = Vec::new();
    let mut process_receipts = Vec::new();
    for (name, observation, mem_value, _) in CASES {
        let path = root.join(name);
        {
            use std::os::unix::fs::DirBuilderExt;
            std::fs::DirBuilder::new()
                .mode(0o700)
                .create(&path)
                .expect("new case");
        }
        for role in ["producer", "consumer", "duplicate"] {
            process_receipts.push(child_process(&root, &path, name, role));
        }
        let producer = read_json(&path.join("PRODUCER.json"), /*maximum*/ 16_384);
        let first = read_json(&path.join("consumer.json"), /*maximum*/ 131_072);
        let duplicate = read_json(&path.join("duplicate.json"), /*maximum*/ 131_072);
        let mut first_observation = first["observed"].clone();
        let mut duplicate_observation = duplicate["observed"].clone();
        // Independent selected-evaluator wall-clock evidence may have a new
        // digest. Both originals remain in the files and are checked separately.
        first_observation
            .as_object_mut()
            .expect("observation")
            .remove("evaluation_digest");
        duplicate_observation
            .as_object_mut()
            .expect("observation")
            .remove("evaluation_digest");
        assert_eq!(first_observation, duplicate_observation);
        assert_eq!(first["read_use_digest"], duplicate["read_use_digest"]);
        assert_eq!(
            first["absolute_deadline_micros"],
            producer["absolute_deadline_micros"]
        );
        assert_eq!(
            duplicate["absolute_deadline_micros"],
            producer["absolute_deadline_micros"]
        );
        // Preserve each full observation once in its bounded original file.
        // The aggregate binds those originals without eight nested copies.
        cases.push(json!({"case":name, "sparse_observation":observation, "mem_value_q24":mem_value,
            "producer_file_sha256":Digest32::of_bytes(&read_bytes(&path.join("PRODUCER.json"), /*maximum*/ 16_384)).to_string(),
            "consumer_file_sha256":Digest32::of_bytes(&read_bytes(&path.join("consumer.json"), /*maximum*/ 131_072)).to_string(),
            "duplicate_file_sha256":Digest32::of_bytes(&read_bytes(&path.join("duplicate.json"), /*maximum*/ 131_072)).to_string(),
            "selected":first["observed"]["selected"], "state_digest":first["observed"]["state_digest"],
            "read_use_digest":producer["read_use_digest"], "absolute_deadline_micros":producer["absolute_deadline_micros"],
            "consumer_evaluation_digest":first["observed"]["evaluation_digest"],
            "duplicate_evaluation_digest":duplicate["observed"]["evaluation_digest"]}));
    }
    write_json(
        &root.join("RESULT.json"),
        &json!({"schema":"hepta.composite-cold.native-qualification.v1", "status":"PASS",
        "cases":cases, "processes":process_receipts, "producer_processes":4, "cold_consumer_processes":8,
        "actual_f0_calls":20, "consumer_f0_calls":0, "sparse_fixture_model_calls":4,
        "scope":"two actual current states consumed in one v4 chain; explicit fixtures; no default installation, learned benefit, seven-cell transaction or RSI claim"}),
    );
    std::fs::File::open(&root)
        .expect("root directory")
        .sync_all()
        .expect("root directory fsync");
}
