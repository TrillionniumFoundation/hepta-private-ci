//! Controlled, read-only action after a real canonical preparation. The test
//! material, evidence and destination have no authority outside this lab.
use super::*;
use crate::AgentdForecastBindingV1 as Binding;
use crate::AgentdForecastOwnerV1 as Owner;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::read;
use std::io::Write;

fn publish(path: &Path, data: &[u8]) {
    let mut file = File::create_new(path).expect("new object");
    file.write_all(data).expect("write");
    file.sync_all().expect("sync");
}

fn provision(folder: &Path, scope: Digest32, objective: Digest32) -> Owner {
    let b = Binding {
        scope: JournalScope {
            scope_digest: scope,
            objective_digest: objective,
        },
        generation: generation(/*value*/ 1),
        max_records: 21,
        positive: id("action.read"),
        negative: id("action.read.alternate"),
    };
    let data = File::create_new(folder.join("slots")).expect("data");
    let witness = File::create_new(folder.join("witness")).expect("witness");
    Owner::initialize(data, witness, b).expect("initialize")
}

fn reopen(folder: &Path, scope: Digest32, objective: Digest32) -> Owner {
    let b = Binding {
        scope: JournalScope {
            scope_digest: scope,
            objective_digest: objective,
        },
        generation: generation(/*value*/ 1),
        max_records: 21,
        positive: id("action.read"),
        negative: id("action.read.alternate"),
    };
    let handle = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(folder.join(name))
            .expect("open")
    };
    Owner::recover(handle("slots"), handle("witness"), b).expect("reopen")
}

fn prepared(run: &ObservedCompositeRun) -> (&AgentdPreparedCellRunV1, u8, Digest32) {
    let name = run.observed[0].selected_candidate_id.as_str();
    let p = check_choice(run, name);
    let AgentdIntelligenceProductOutcomeV1::Ready(r) = p.outcome() else {
        unreachable!()
    };
    let side = match name {
        "action.read" => 1,
        "action.read.alternate" => 0,
        _ => panic!("unqualified action"),
    };
    (p, side, r.envelope.evaluation_receipt_digest)
}

fn input(folder: &Path, index: usize) -> (u64, u8, i32) {
    let buf: [u8; 13] = read(folder.join(format!("{index}.input")))
        .expect("present")
        .try_into()
        .expect("size");
    let q = u64::from_be_bytes(buf[..8].try_into().expect("key"));
    let w = i32::from_be_bytes(buf[9..].try_into().expect("transition"));
    assert!((1..=3).contains(&buf[8]) && (0..=MEM_Q24).contains(&w));
    (q, buf[8], w)
}

fn advance(
    path: &Path,
    source: &Source,
    sparse_identity: Digest32,
    index: usize,
    w: i32,
    port: &mut impl CellMemNativePortV1,
) -> CellSparseMemReadSetQueryV1 {
    let mut journal = open_owner(path, source);
    let step = CellMemStepInputV1 {
        operation_id: id(&format!("panel-write-{index}")),
        snapshot: journal.mem_snapshot(&source.mem.scope).expect("previous"),
        macro_sequence: index as u64 + 1,
        action: CellMemActionV1::Write(w),
    };
    let CellMemStepEntryV1::Ready(p) = journal.prepare_mem(step).expect("prepare") else {
        panic!("new write")
    };
    let admitted = journal.admit_mem(*p).expect("admit");
    let done = journal
        .commit_mem(run_cell_mem(admitted, port).expect("native"))
        .expect("commit");
    assert_eq!(done.native_calls, 4);
    let s = journal
        .witnessed_checkpoint(
            &source.sparse.scope,
            &id("composite-sparse-production"),
            sparse_identity,
        )
        .expect("sparse");
    let m = journal
        .witnessed_mem_checkpoint(&done.after.scope, &done.operation_id, done.operation_digest)
        .expect("MEM");
    query(&s, &m)
}

// A miss is only meaningful for a well-formed, explicit empty record.
// An absent or malformed file cannot stand in for an answer.
fn parse(buf: &[u8], q: u64, side: u8) -> Result<Option<Outcome>, Error> {
    if buf.len() != 16
        || &buf[..3] != b"PMR"
        || side > 1
        || buf[3] != b'0' + side
        || buf[4..12] != q.to_be_bytes()
    {
        return Err(Error::Binding);
    }
    let n = u32::from_be_bytes(buf[12..].try_into().map_err(|_| Error::Binding)?);
    if n == u32::MAX {
        return Ok(None);
    }
    if u8::from(n >= 75) != side {
        return Err(Error::Binding);
    }
    Ok(Some(if side == 1 {
        Outcome::Positive
    } else {
        Outcome::Negative
    }))
}

#[test]
fn forecast_lookup_checks_key_partition_and_explicit_absence() {
    let mut buf = b"PMR1".to_vec();
    let q = 2013071511_u64;
    buf.extend_from_slice(&q.to_be_bytes());
    buf.extend_from_slice(&75_u32.to_be_bytes());
    assert_eq!(parse(&buf, q, /*side*/ 1), Ok(Some(Outcome::Positive)));
    for n in 0..buf.len() {
        assert_eq!(parse(&buf[..n], q, /*side*/ 1), Err(Error::Binding));
    }
    assert_eq!(parse(&buf, q + 1, /*side*/ 1), Err(Error::Binding));
    assert_eq!(parse(&buf, q, /*side*/ 0), Err(Error::Binding));
    buf[3] = b'0';
    assert_eq!(parse(&buf, q, /*side*/ 0), Err(Error::Binding));
    buf[12..].copy_from_slice(&u32::MAX.to_be_bytes());
    assert_eq!(parse(&buf, q, /*side*/ 0), Ok(None));
}

fn consume(folder: &Path, index: usize, key: u64, first: u8) -> usize {
    for (j, side) in [first, 1 - first].into_iter().enumerate() {
        let response = read(folder.join(format!("{index}.{side}"))).expect("actual read");
        publish(&folder.join(format!("{index}.return{j}")), &response);
        if parse(&response, key, side).expect("verify query").is_some() {
            return j + 1;
        }
    }
    2
}

fn verify(key: u64, partition: Outcome, response: &[u8; 16]) -> Result<Option<Outcome>, Error> {
    parse(response, key, u8::from(partition == Outcome::Positive))
}

async fn block(folder: &Path, number: usize) {
    let path = folder.join("owner");
    crate::intelligence_authority_test_support::private_directory(&path).expect("new owner");
    let mut port = native_port::NativeMemPort::new(
        &folder.join("mem_pair_native.py"),
        &folder.join("memory.so"),
        &folder.join("NATIVE.jsonl"),
    )
    .expect("native port");
    let kernel = Arc::new(Mutex::new(Arithmetic {
        calls: 0,
        bridge: Some(folder.join("forecast_native.py")),
    }));
    let (start, observation, w) = input(folder, /*index*/ 0);
    let (source, mut current) = produce(&path, &two_actions(), observation, w, &mut port);
    let scope = digest(&format!("hourly-read-{number}-{start}"));
    let objective = source.objective;
    let mut owner = provision(folder, scope, objective);
    let mut results = Vec::new();
    for i in 0..10 {
        let q = if i == 0 {
            start
        } else {
            let (q, _, value) = input(folder, i);
            assert_eq!(q, start + i as u64);
            current = advance(
                &path,
                &source,
                current.sparse.semantic_request_digest,
                i,
                value,
                &mut port,
            );
            q
        };
        let bytes = owner.history().expect("state").checkpoint_bytes();
        let live = Arc::new(Mutex::new(
            recover(&bytes, Digest32::of_bytes(&bytes)).expect("copy"),
        ));
        let (ctrl, zero) = forecast(&path, &source, &current, &new_history(), &kernel).await;
        let (run, prediction) = forecast(&path, &source, &current, &live, &kernel).await;
        assert_eq!(ctrl.readsets, run.readsets);
        let (_, frozen, control_receipt) = prepared(&ctrl);
        let (p, first, receipt) = prepared(&run);
        let proposal = prediction.expect("live forecast");
        let prediction = proposal.identity_digest();
        let waiting = owner.record(proposal, p).expect("registered");
        assert_eq!(waiting.sequence, 2 * i as u64 + 2);
        let plan = owner.partition_read_intent(q, p).expect("bound selection");
        assert_eq!(first, u8::from(plan.first_partition() == Outcome::Positive));
        let expected = plan.digest();
        let file = folder.join(format!("{i}.intent"));
        publish(&file, plan.as_bytes());
        drop(plan);
        drop(owner);
        let reads = consume(folder, i, q, first);
        owner = reopen(folder, scope, objective);
        let retained = read(file).expect("durable intent");
        let original: Vec<[u8; 16]> = (0..reads)
            .map(|n| {
                read(folder.join(format!("{i}.return{n}")))
                    .expect("durable response")
                    .try_into()
                    .expect("response size")
            })
            .collect();
        let result = owner
            .verify_partition_read(expected, &retained, &original, verify)
            .expect("charged responses");
        assert_eq!(owner.anchor(), Ok(waiting));
        let pending = owner.history().expect("pending");
        assert_eq!(pending.pending(), Some(proposal));
        assert_eq!(pending.pending_receipt(), Some(receipt));
        publish(
            &folder.join(format!("{i}.pending")),
            &pending.checkpoint_bytes(),
        );
        let mut row = serde_json::json!({
            "q":q,"anchor":current.shared_frame_anchor.sequence,"reads":reads,
            "prepared":[frozen,first],"predictions":[zero.expect("zero").confidence_q32(),proposal.confidence_q32()],
            "receipt":receipt.to_string(),"control_receipt":control_receipt.to_string(),
            "prediction":prediction.to_string(),"waiting":waiting.checkpoint_digest.to_string(),
            "prior":pending.head().to_string()
        });
        let Some(feedback) = result else {
            results.push(row);
            assert_eq!(owner.anchor(), Ok(waiting));
            break;
        };
        let ack = owner
            .settle(feedback, &mut *kernel.lock().expect("kernel"))
            .expect("outcome");
        assert_eq!(ack.sequence, waiting.sequence + 1);
        drop(owner);
        owner = reopen(folder, scope, objective);
        assert_eq!(owner.settle(feedback, &mut Invalid), Ok(ack));
        let end = owner.history().expect("settled");
        assert!(end.pending().is_none());
        publish(&folder.join(format!("{i}.after")), &end.checkpoint_bytes());
        row["after"] = serde_json::json!(end.head().to_string());
        row["evidence"] = serde_json::json!(feedback.evidence_digest.to_string());
        results.push(row);
    }
    assert_eq!(port.calls, port.attempts);
    let record = serde_json::json!({
        "intent_format":"HRA2","rows":results,"memory":port.calls,"mem_ns":port.native_ns,"scope":scope.to_string(),
        "objective":objective.to_string(),"calls":kernel.lock().expect("kernel").calls,
        "tip":owner.anchor().expect("last").checkpoint_digest.to_string()
    });
    publish(
        &folder.join("READS.json"),
        &serde_json::to_vec(&record).expect("encode"),
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires the frozen public panel, read-only destination records and HIA libraries"]
async fn forecast_paired_lookup_qualification() {
    let root = PathBuf::from(std::env::var_os("HEPTA_LOOKUP_LAB").expect("lab"));
    let first: usize = std::env::var("HEPTA_LOOKUP_FIRST")
        .expect("start")
        .parse()
        .expect("ordinal");
    let end: usize = std::env::var("HEPTA_LOOKUP_END")
        .expect("stop")
        .parse()
        .expect("ordinal");
    assert!(first < end && end <= 24);
    for n in first..end {
        block(&root.join(format!("b{n:02}")), n).await;
    }
}

#[path = "intelligence_forecast_handoff_tests.rs"]
mod handoff;
