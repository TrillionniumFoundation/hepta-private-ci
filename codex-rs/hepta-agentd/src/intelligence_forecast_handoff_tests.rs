//! Local process handoffs. Each invocation runs just one stage and exits.
//! Use previously committed read witnesses and never repeat a charged attempt.
use super::*;
use crate::AgentdForecastReadIntentV1 as Intent;
use crate::AgentdForecastStorageErrorV1 as Fault;
use serde_json::Value;
use serde_json::json;

struct Case {
    folder: PathBuf,
    witness: PathBuf,
    i: usize,
    scope: Digest32,
    objective: Digest32,
}

fn number(key: &str) -> usize {
    std::env::var(key).expect("index").parse().expect("number")
}

fn load(path: &Path) -> Value {
    serde_json::from_slice(&read(path).expect("record")).expect("JSON")
}

fn record(path: &Path, value: Value) {
    publish(path, &serde_json::to_vec(&value).expect("encode"));
}

fn identity(val: &Value) -> Digest32 {
    val.as_str().expect("string").parse().expect("digest")
}

impl Case {
    fn item(&self, key: &str) -> PathBuf {
        self.folder.join(format!("{}.{key}", self.i))
    }

    fn pins(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.witness)
            .expect("reserved log")
    }

    fn open(&self) -> Owner {
        reopen(&self.folder, self.scope, self.objective)
    }

    fn kernel(&self, calls: usize) -> Arithmetic {
        Arithmetic {
            calls,
            bridge: Some(self.folder.join("forecast_native.py")),
        }
    }

    async fn issue(&self) {
        let i = self.i;
        let path = self.folder.join("owner");
        let log = self.item("mem");
        std::fs::create_dir(&log).expect("new MEM capture");
        let mut port = native_port::NativeMemPort::new(
            &self.folder.join("mem_pair_native.py"),
            &self.folder.join("memory.so"),
            &log.join("NATIVE.jsonl"),
        )
        .expect("native");
        let (q, observation, w) = input(&self.folder, i);
        let (src, current, mut owner) = if i == 0 {
            crate::intelligence_authority_test_support::private_directory(&path)
                .expect("fresh source");
            let (src, current) = produce(&path, &two_actions(), observation, w, &mut port);
            let owner = provision(&self.folder, self.scope, self.objective);
            (src, current, owner)
        } else {
            let src = source(&two_actions(), port.library_digest());
            let initial = load(&self.folder.join("0.issue"));
            let key = identity(&initial["sparse_request"]);
            let current = advance(&path, &src, key, i, w, &mut port);
            (src, current, self.open())
        };
        assert_eq!(src.objective, self.objective);
        assert_eq!(port.calls, port.attempts);
        let kernel = Arc::new(Mutex::new(self.kernel(3 * i)));
        let before = owner.history().expect("available").checkpoint_bytes();
        let live = Arc::new(Mutex::new(
            recover(&before, Digest32::of_bytes(&before)).expect("copy"),
        ));
        let (ctrl, zero) = forecast(&path, &src, &current, &new_history(), &kernel).await;
        let (run, proposal) = forecast(&path, &src, &current, &live, &kernel).await;
        assert_eq!(run.readsets, ctrl.readsets);
        let (_, frozen, control_receipt) = prepared(&ctrl);
        let (p, actual, receipt) = prepared(&run);
        let proposal = proposal.expect("prediction");
        let waiting = owner.record(proposal, p).expect("registered");
        assert_eq!(waiting.sequence, 2 * i as u64 + 2);
        let intent = owner.partition_read_intent(q, p).expect("decision");
        let pending = owner.history().expect("waiting");
        publish(&self.item("pending"), &pending.checkpoint_bytes());
        publish(&self.item("intent"), intent.as_bytes());
        assert_eq!(intent.query_key(), q);
        assert_eq!(
            u8::from(intent.first_partition() == Outcome::Positive),
            actual
        );
        if i > 0 {
            assert_eq!(
                owner.resume_partition_read(self.pins(), intent.as_bytes()),
                Err(Fault::Rejected(Error::Stale))
            );
        }
        owner
            .pin_partition_read(self.pins(), &intent)
            .expect("commit before read");
        assert_eq!(owner.pin_partition_read(self.pins(), &intent), Ok(()));
        let requests = kernel.lock().expect("arithmetic").calls;
        assert_eq!(requests, 3 * i + 2);
        record(
            &self.item("issue"),
            json!({
                "q":q, "anchor":current.shared_frame_anchor.sequence,
                "sparse_request":current.sparse.semantic_request_digest.to_string(),
                "prepared":[frozen,actual],
                "predictions":[zero.expect("control").confidence_q32(),proposal.confidence_q32()],
                "receipt":receipt.to_string(),"control_receipt":control_receipt.to_string(),
                "prediction":proposal.identity_digest().to_string(),"waiting":waiting.checkpoint_digest.to_string(),
                "prior":pending.head().to_string(),"scope":self.scope.to_string(),
                "objective":self.objective.to_string(),"memory":port.calls,"mem_ns":port.native_ns,
                "calls":requests
            }),
        );
    }

    fn intent(&self, owner: &Owner) -> Intent {
        let retained = read(self.item("intent")).expect("retained");
        let plan = owner
            .resume_partition_read(self.pins(), &retained)
            .expect("pinned intent");
        assert_eq!(plan.query_key(), input(&self.folder, self.i).0);
        plan
    }

    fn reply(&self, j: usize) -> [u8; 16] {
        read(self.item(&format!("return{j}")))
            .expect("receipt")
            .try_into()
            .expect("length")
    }

    fn charge(&self, plan: &Intent, j: usize) {
        let first = u8::from(plan.first_partition() == Outcome::Positive);
        let side = if j == 0 { first } else { 1 - first };
        let mut attempt = plan.digest().as_array().to_vec();
        attempt.push(side);
        publish(&self.item(&format!("attempt{j}")), &attempt);
        let response = read(self.item(&side.to_string())).expect("actual partition");
        publish(&self.item(&format!("return{j}")), &response);
    }

    fn take_first(&self) {
        let owner = self.open();
        let plan = self.intent(&owner);
        let no_reply = owner.verify_partition_read(plan.digest(), plan.as_bytes(), &[], verify);
        assert_eq!(no_reply, Err(Fault::Rejected(Error::Pending)));
        self.charge(&plan, /*j*/ 0);
    }

    fn take_fallback(&self) {
        let owner = self.open();
        let plan = self.intent(&owner);
        match owner.verify_partition_read(
            plan.digest(),
            plan.as_bytes(),
            &[self.reply(/*j*/ 0)],
            verify,
        ) {
            Ok(Some(_)) => {}
            Err(Fault::Rejected(Error::Pending)) => self.charge(&plan, /*j*/ 1),
            actual => panic!("unexpected first receipt {actual:?}"),
        }
    }

    fn settle(&self) {
        let mut owner = self.open();
        let plan = self.intent(&owner);
        let mut responses = vec![self.reply(/*j*/ 0)];
        if self.item("attempt1").try_exists().expect("second") {
            responses.push(self.reply(/*j*/ 1));
        }
        let pending = owner.anchor().expect("head");
        let result = owner
            .verify_partition_read(plan.digest(), plan.as_bytes(), &responses, verify)
            .expect("readback");
        let mut kernel = self.kernel(3 * self.i + 2);
        let mut row = json!({"reads":responses.len()});
        if let Some(f) = result {
            let ack = owner.settle(f, &mut kernel).expect("settle");
            assert_eq!(ack.sequence, pending.sequence + 1);
            let end = owner.history().expect("settled");
            publish(&self.item("after"), &end.checkpoint_bytes());
            row["evidence"] = json!(f.evidence_digest.to_string());
            row["after"] = json!(end.head().to_string());
            row["positive"] = json!(f.outcome == Outcome::Positive);
        } else {
            assert_eq!(owner.anchor(), Ok(pending));
        }
        row["tip"] = json!(owner.anchor().expect("ack").checkpoint_digest.to_string());
        row["calls"] = json!(kernel.calls);
        record(&self.item("settle"), row);
    }

    fn redeliver(&self) {
        let mut owner = self.open();
        let prior = load(&self.item("settle"));
        let tip = owner.anchor().expect("ack");
        assert_eq!(tip.checkpoint_digest, identity(&prior["tip"]));
        let before = owner.history().expect("state").checkpoint_bytes();
        if let Some(positive) = prior.get("positive") {
            let original = load(&self.item("issue"));
            let feedback = Feedback {
                prediction_digest: identity(&original["prediction"]),
                evidence_digest: identity(&prior["evidence"]),
                outcome: if positive.as_bool().expect("answer") {
                    Outcome::Positive
                } else {
                    Outcome::Negative
                },
            };
            assert_eq!(owner.settle(feedback, &mut Invalid), Ok(tip));
            assert_eq!(read(self.item("after")).expect("committed"), before);
            let retained = read(self.item("intent")).expect("previous");
            assert_eq!(
                owner.resume_partition_read(self.pins(), &retained),
                Err(Fault::Rejected(Error::Stale))
            );
        } else {
            let plan = self.intent(&owner);
            let replies = [self.reply(/*j*/ 0), self.reply(/*j*/ 1)];
            assert_eq!(
                owner.verify_partition_read(plan.digest(), plan.as_bytes(), &replies, verify),
                Ok(None)
            );
            assert_eq!(read(self.item("pending")).expect("retained"), before);
            publish(&self.folder.join("STOP"), &[self.i as u8]);
        }
        assert_eq!(owner.history().expect("same").checkpoint_bytes(), before);
        assert_eq!(owner.anchor(), Ok(tip));
        record(
            &self.item("verified"),
            json!({"sequence":tip.sequence,"tip":tip.checkpoint_digest.to_string()}),
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires a private handoff panel and independent durable witness directory"]
async fn forecast_partition_process_qualification() {
    let root = PathBuf::from(std::env::var_os("HEPTA_READ_STATE").expect("state"));
    let external = PathBuf::from(std::env::var_os("HEPTA_READ_PINS").expect("pins"));
    let phase = std::env::var("HEPTA_READ_PHASE").expect("phase");
    let i = number("HEPTA_READ_INDEX");
    assert!(i < 10 && root != external);
    let mut active = Vec::new();
    for n in 0..24 {
        let name = format!("b{n:02}");
        let folder = root.join(&name);
        if folder.join("STOP").try_exists().expect("status") {
            let stopped = read(folder.join("STOP")).expect("stopped");
            assert_eq!(stopped.len(), 1);
            assert!(usize::from(stopped[0]) < i);
            continue;
        }
        let t = input(&folder, /*index*/ 0).0;
        let case = Case {
            folder,
            i,
            witness: external.join(name),
            scope: digest(&format!("hourly-read-{n}-{t}")),
            objective: two_actions().request.snapshot.objective_digest(),
        };
        match phase.as_str() {
            "issue" => case.issue().await,
            "first" => case.take_first(),
            "fallback" => case.take_fallback(),
            "settle" => case.settle(),
            "redeliver" => case.redeliver(),
            _ => panic!("invalid stage"),
        }
        active.push(n);
    }
    record(
        &root.join(format!("{i}.{phase}.json")),
        json!({"index":i,"phase":phase,"blocks":active,"pid":std::process::id()}),
    );
}
