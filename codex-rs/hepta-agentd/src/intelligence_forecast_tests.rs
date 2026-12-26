//! Actual read stage and selected evaluator. All signing and outcome material is test-only.
use super::*;
use crate::AgentdForecastErrorV1 as Error;
use crate::AgentdForecastFeedbackV1 as Feedback;
use crate::AgentdForecastHistoryV1 as History;
use crate::AgentdForecastKernelV1 as Kernel;
use crate::AgentdForecastOutcomeV1 as Outcome;
use crate::AgentdSparseMemForecastV1 as Forecast;
use std::path::PathBuf;

#[path = "intelligence_forecast_owner_tests.rs"]
mod disk;

const U: u64 = 1 << 22;

#[derive(Default)]
struct Arithmetic {
    calls: usize,
    bridge: Option<PathBuf>,
}

impl Arithmetic {
    fn invoke(&mut self, loss: [u64; 9], scores: [u64; 9], y: i32) -> serde_json::Value {
        use std::io::Write;
        use std::process::Command;
        use std::process::Stdio;
        let script = self.bridge.as_ref().expect("explicit native bridge");
        assert_eq!(
            Digest32::of_bytes(&std::fs::read(script).expect("bridge")).to_string(),
            "b246c18ef90b7af5ad3433dc8d9e66adb99b8d5b7a3738118188959849bd9f0f"
        );
        let frame = serde_json::to_vec(&(self.calls, loss, scores, y)).expect("numeric frame");
        self.calls += 1;
        let mut child = Command::new("python3")
            .args(["-I", "-B"])
            .arg(script)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .expect("numerical child");
        child
            .stdin
            .take()
            .expect("stdin")
            .write_all(&frame)
            .expect("frame");
        let out = child.wait_with_output().expect("return");
        assert!(out.status.success());
        serde_json::from_slice(&out.stdout).expect("bounded result")
    }
}

impl Kernel for Arithmetic {
    fn predict_q22(&mut self, loss: [u64; 9], scores: [u64; 9]) -> Result<u64, Error> {
        if self.bridge.is_some() {
            return Ok(self.invoke(loss, scores, /*y*/ -1).as_u64().expect("vote"));
        }
        self.calls += 1;
        let weights = loss.map(|v| (-(v as f64) / (2 * U * U) as f64).exp());
        let numerator: f64 = weights.iter().zip(scores).map(|(w, p)| w * p as f64).sum();
        Ok((numerator / weights.iter().sum::<f64>()).round() as u64)
    }

    fn update_q44(
        &mut self,
        loss: [u64; 9],
        scores: [u64; 9],
        outcome: Outcome,
    ) -> Result<[u64; 9], Error> {
        let y = i32::from(outcome == Outcome::Positive);
        if self.bridge.is_some() {
            return Ok(serde_json::from_value(self.invoke(loss, scores, y)).expect("loss vector"));
        }
        self.calls += 1;
        Ok(std::array::from_fn(|i| {
            let residual = i128::from(scores[i]) - i128::from(y) * i128::from(U);
            (loss[i] * 15 + 8) / 16 + u64::try_from(residual * residual).expect("square")
        }))
    }
}

struct Invalid;

impl Kernel for Invalid {
    fn predict_q22(&mut self, _: [u64; 9], _: [u64; 9]) -> Result<u64, Error> {
        Ok(U + 1)
    }
    fn update_q44(&mut self, _: [u64; 9], _: [u64; 9], _: Outcome) -> Result<[u64; 9], Error> {
        Ok([u64::MAX; 9])
    }
}

type SharedHistory = Arc<Mutex<History>>;
type SharedKernel = Arc<Mutex<Arithmetic>>;

fn new_history() -> SharedHistory {
    Arc::new(Mutex::new(
        History::new(id("action.read"), id("action.read.alternate")).expect("pair"),
    ))
}

fn recover(bytes: &[u8], expected: Digest32) -> Result<History, Error> {
    History::from_checkpoint(
        id("action.read"),
        id("action.read.alternate"),
        expected,
        bytes,
    )
}

fn roundtrip(history: &mut History, lab: Option<&Path>, label: &str) -> String {
    let bytes = history.checkpoint_bytes();
    let pin = Digest32::of_bytes(&bytes);
    let restored = recover(&bytes, pin).expect("recover complete history");
    assert_eq!(&restored, history);
    assert_eq!(restored.checkpoint_bytes(), bytes);
    assert!(
        History::from_checkpoint(id("action.read.alternate"), id("action.read"), pin, &bytes)
            .is_err()
    );
    for n in 0..bytes.len() {
        assert!(recover(&bytes[..n], Digest32::of_bytes(&bytes[..n])).is_err());
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(recover(&trailing, Digest32::of_bytes(&trailing)).is_err());
    if let Some(dir) = lab {
        use std::io::Write;
        let mut f =
            std::fs::File::create_new(dir.join(format!("{label}.bin"))).expect("unused path");
        f.write_all(&bytes).expect("write checkpoint");
        f.sync_all().expect("durable file");
    }
    *history = restored;
    pin.to_string()
}

#[test]
fn forecast_checkpoint_is_bounded_and_pair_specific() {
    let h = new_history();
    let mut h = h.lock().expect("history");
    let _ = roundtrip(&mut h, None, "unused");
    let bytes = h.checkpoint_bytes();
    for i in [0, 8, 40, 72, 144, 145] {
        let mut wrong = bytes.clone();
        wrong[i] ^= 2;
        assert!(recover(&wrong, Digest32::of_bytes(&wrong)).is_err());
    }
    let mut oversized = bytes;
    oversized.resize(1024, 0);
    assert!(recover(&oversized, Digest32::of_bytes(&oversized)).is_err());
}

struct Forecaster {
    history: SharedHistory,
    kernel: SharedKernel,
    issued: Arc<Mutex<Option<Forecast>>>,
    fixture: CompositeScorer,
}

impl crate::AgentdSparseMemScoringPortV1 for Forecaster {
    fn score_committed(
        &mut self,
        features: &crate::AgentdCommittedSparseMemFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let mut other = request.clone();
        other.policy_digest = digest("other-policy");
        let h = self.history.lock().expect("history");
        let rejection = |error| CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: digest(&format!("forecast {error:?}")),
        };
        let prediction = h
            .preview(features, &request, &mut *self.kernel.lock().expect("port"))
            .map_err(rejection)?;
        assert_eq!(
            h.preview(features, &other, &mut Invalid),
            Err(Error::Binding)
        );
        assert_eq!(
            h.preview(features, &request, &mut Invalid),
            Err(Error::Numerical)
        );
        *self.issued.lock().expect("issued") = Some(prediction);
        self.fixture
            .capture
            .lock()
            .expect("features")
            .push(features.readset().clone());
        self.fixture.with_score(
            features,
            request,
            prediction.confidence_q32(),
            prediction.model_digest(),
            digest("test-binary-discounted-forecast"),
        )
    }
}

async fn forecast(
    path: &Path,
    source: &Source,
    input: &CellSparseMemReadSetQueryV1,
    history: &SharedHistory,
    kernel: &SharedKernel,
) -> (ObservedCompositeRun, Option<Forecast>) {
    let value = two_actions();
    let issued = Arc::new(Mutex::new(None));
    let capture = Arc::new(Mutex::new(Vec::new()));
    let original = read_use(&value, input.clone());
    let stage = crate::AgentdSparseMemReadStageV1::new(
        open_owner(path, source),
        original,
        fixed_clock,
        Forecaster {
            history: Arc::clone(history),
            kernel: Arc::clone(kernel),
            issued: Arc::clone(&issued),
            fixture: CompositeScorer {
                capture: Arc::clone(&capture),
                mode: ScoreMode::Exact,
            },
        },
    );
    let stage = crate::AgentdCanonicalCellStageV3::SparseMem(Box::new(stage));
    let scopes = stage.scopes();
    let before = owner_bytes(path);
    let run = run_stage(value, path, stage, scopes, ReturnMode::Exact, capture).await;
    assert_eq!(owner_bytes(path), before);
    let proposal = *issued.lock().expect("preview");
    (run, proposal)
}

fn check_choice<'a>(run: &'a ObservedCompositeRun, name: &str) -> &'a AgentdPreparedCellRunV1 {
    let prepared = run.result.as_ref().expect("canonical forecast");
    let AgentdIntelligenceProductOutcomeV1::Ready(ready) = prepared.outcome() else {
        panic!("expected a prepared envelope")
    };
    let mut expected = run.base_binding.clone();
    expected.selected_candidate_id = id(name);
    assert_eq!(run.observed, vec![expected]);
    assert_eq!(
        ready.envelope.decision.decision,
        AdvisoryDecisionV1::Selected {
            candidate_id: id(name),
            propensity: ProbabilityQ32::ONE,
        }
    );
    assert!(!ready.envelope.evaluation_receipt_digest.is_zero());
    prepared
}

async fn exercise(
    path: &Path,
    port: &mut impl CellMemNativePortV1,
    kernel: Arithmetic,
) -> serde_json::Value {
    let lab = kernel
        .bridge
        .as_deref()
        .and_then(Path::parent)
        .map(Path::to_path_buf);
    let lab = lab.as_deref();
    let mut checkpoints = Vec::new();
    let kernel = Arc::new(Mutex::new(kernel));
    let history = new_history();
    let (source, first) = produce(
        path,
        &two_actions(),
        /*observation*/ 1,
        /*mem_value*/ 21 * MEM_Q24 / 32,
        port,
    );
    let (run, proposal) = forecast(path, &source, &first, &history, &kernel).await;
    let initial = check_choice(&run, "action.read");
    let scratch = tempfile::tempdir().expect("forecast root");
    let folder = lab.unwrap_or_else(|| scratch.path());
    let objective = source.objective;
    let a = proposal.expect("first preview");
    let negative = Feedback {
        prediction_digest: a.identity_digest(),
        evidence_digest: digest("independent-test-negative"),
        outcome: Outcome::Negative,
    };
    {
        let mut h = history.lock().expect("history");
        assert_eq!(h.pending(), None);
        assert_eq!(h.settle(negative, &mut Invalid), Err(Error::Stale));
        let old = h.checkpoint_bytes();
        let original = h.head();
        disk::first(folder, objective, a, initial);
        *h = disk::history(folder, objective, /*sequence*/ 2);
        assert_eq!(h.head(), original);
        checkpoints.push(roundtrip(&mut h, lab, "waiting-a"));
        assert!(recover(&old, Digest32::of_bytes(&h.checkpoint_bytes())).is_err());
        let mut bad = h.checkpoint_bytes();
        let n = bad.len();
        bad[n - 8..].copy_from_slice(&(U + 1).to_be_bytes());
        assert_eq!(
            recover(&bad, Digest32::of_bytes(&bad)),
            Err(Error::Numerical)
        );
        h.record(a, initial).expect("same preparation");
        let before = h.head();
        let wrong = Feedback {
            prediction_digest: digest("different read"),
            ..negative
        };
        assert_eq!(h.settle(wrong, &mut Invalid), Err(Error::Binding));
        assert_eq!(h.settle(negative, &mut Invalid), Err(Error::Numerical));
        assert_eq!((h.head(), h.pending()), (before, Some(a)));
    }
    let advance = {
        let mut journal = open_owner(path, &source);
        let step = CellMemStepInputV1 {
            operation_id: id("composite-hold-after-forecast"),
            snapshot: journal
                .mem_snapshot(&source.mem.scope)
                .expect("current MEM"),
            macro_sequence: 2,
            action: CellMemActionV1::Hold,
        };
        let CellMemStepEntryV1::Ready(p) = journal.prepare_mem(step).expect("prepare") else {
            panic!("new MEM hold")
        };
        let admitted = journal.admit_mem(*p).expect("admitted");
        let committed = journal
            .commit_mem(run_cell_mem(admitted, port).expect("hold"))
            .expect("commit");
        let old = &first.sparse;
        let sparse = journal
            .witnessed_checkpoint(&old.scope, &old.operation_id, old.semantic_request_digest)
            .expect("unchanged Sparse");
        let mem = journal
            .witnessed_mem_checkpoint(
                &committed.after.scope,
                &committed.operation_id,
                committed.operation_digest,
            )
            .expect("new MEM witness");
        query(&sparse, &mem)
    };
    assert!(advance.shared_frame_anchor.sequence > first.shared_frame_anchor.sequence);
    let (blocked, none) = forecast(path, &source, &advance, &history, &kernel).await;
    assert!(blocked.result.is_err() && blocked.observed.is_empty() && none.is_none());
    let (control, frozen) = forecast(path, &source, &advance, &new_history(), &kernel).await;
    let control_policy = check_choice(&control, "action.read");
    let b = frozen.expect("unadapted prediction");
    assert_eq!(a.confidence_q32(), b.confidence_q32());
    assert_ne!(a.identity_digest(), b.identity_digest());
    let head = {
        let mut h = history.lock().expect("history");
        assert_eq!(h.record(a, control_policy), Err(Error::Binding));
        let mut k = kernel.lock().expect("kernel");
        let mut owner = disk::open(folder, objective);
        assert_eq!(owner.history().expect("pending"), &*h);
        let ack = owner
            .settle(negative, &mut *k)
            .expect("late, original feedback");
        assert_eq!(owner.settle(negative, &mut Invalid), Ok(ack));
        drop(owner);
        *h = disk::history(folder, objective, /*sequence*/ 3);
        let head = h.head();
        checkpoints.push(roundtrip(&mut h, lab, "after-a"));
        assert_eq!(h.settle(negative, &mut Invalid), Ok(head));
        assert_eq!(
            h.settle(
                Feedback {
                    outcome: Outcome::Positive,
                    ..negative
                },
                &mut Invalid
            ),
            Err(Error::Binding)
        );
        assert_eq!(h.record(b, control_policy), Err(Error::Stale));
        head
    };
    let (changed, next) = forecast(path, &source, &advance, &history, &kernel).await;
    let actual = check_choice(&changed, "action.read.alternate");
    let c = next.expect("updated preview");
    assert_eq!(control.readsets, changed.readsets);
    assert_ne!(b.model_digest(), c.model_digest());
    assert!(b.confidence_q32() > 1 << 31 && c.confidence_q32() < 1 << 31);
    let end = {
        let mut h = history.lock().expect("history");
        assert_eq!(h.record(c, control_policy), Err(Error::Binding));
        disk::second(folder, objective, c, actual, negative);
        *h = disk::history(folder, objective, /*sequence*/ 4);
        checkpoints.push(roundtrip(&mut h, lab, "waiting-c"));
        assert_eq!(h.settle(negative, &mut Invalid), Ok(head));
        assert_eq!(h.pending(), Some(c));
        let positive = Feedback {
            prediction_digest: c.identity_digest(),
            evidence_digest: digest("independent-test-positive"),
            outcome: Outcome::Positive,
        };
        let mut k = kernel.lock().expect("kernel");
        let mut owner = disk::open(folder, objective);
        assert_eq!(owner.history().expect("pending"), &*h);
        let ack = owner.settle(positive, &mut *k).expect("second feedback");
        assert_eq!(owner.settle(positive, &mut Invalid), Ok(ack));
        drop(owner);
        *h = disk::history(folder, objective, /*sequence*/ 5);
        let settled = h.head();
        checkpoints.push(roundtrip(&mut h, lab, "after-c"));
        assert_eq!(h.settle(positive, &mut Invalid), Ok(settled));
        settled
    };
    let (duplicate, none) = forecast(path, &source, &advance, &history, &kernel).await;
    assert!(duplicate.result.is_err() && duplicate.observed.is_empty() && none.is_none());
    assert_eq!(kernel.lock().expect("kernel").calls, 5);
    serde_json::json!({
        "owner_objective":objective.to_string(),
        "checkpoints":checkpoints,
        "anchors":[first.shared_frame_anchor.sequence,advance.shared_frame_anchor.sequence],
        "predictions":([a,b,c].map(|p|p.identity_digest().to_string())),
        "models":([a,b,c].map(|p|p.model_digest().to_string())),
        "heads":[head.to_string(),end.to_string()],
        "confidence_q32":([a,b,c].map(|p|p.confidence_q32())),
        "selected":([&run,&control,&changed].map(|v|v.observed[0].selected_candidate_id.as_str())),
        "evaluation_receipts":([initial,control_policy,actual].map(|p|{
            let AgentdIntelligenceProductOutcomeV1::Ready(r)=p.outcome() else {unreachable!()};
            r.envelope.evaluation_receipt_digest.to_string()
        })),
        "same_committed_readset":control.readsets==changed.readsets,
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_feedback_changes_canonical_choice_after_hold() {
    let path = crate::intelligence_authority_test_support::authority_test_directory()
        .expect("temporary directory");
    exercise(
        path.path(),
        &mut LiteralMemPort::default(),
        Arithmetic::default(),
    )
    .await;
}

#[cfg(target_os = "linux")]
const LIBRARY_SHA: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";
#[cfg(target_os = "linux")]
const BRIDGE_SHA: &str = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38";

#[cfg(target_os = "linux")]
#[path = "intelligence_mem_native_port_fixture.rs"]
mod native_port;

#[cfg(target_os = "linux")]
mod qualification {
    use super::*;
    use std::io::Write;

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    #[ignore = "needs the frozen HIA libraries and an unused forecast evidence directory"]
    async fn forecast_canonical_native_qualification() {
        let root = PathBuf::from(std::env::var_os("HEPTA_FORECAST_LAB").expect("lab"));
        let path = root.join("owner");
        crate::intelligence_authority_test_support::private_directory(&path)
            .expect("new owner root");
        let mut port = native_port::NativeMemPort::new(
            &root.join("mem_pair_native.py"),
            &root.join("memory.so"),
            &root.join("NATIVE.jsonl"),
        )
        .expect("MEM");
        let mut report = exercise(
            &path,
            &mut port,
            Arithmetic {
                calls: 0,
                bridge: Some(root.join("forecast_native.py")),
            },
        )
        .await;
        assert_eq!(port.calls, port.attempts);
        report["memory_calls"] = serde_json::json!(port.calls);
        let mut file = std::fs::File::create_new(root.join("PREPARED.json")).expect("report");
        file.write_all(&serde_json::to_vec(&report).expect("JSON"))
            .expect("write");
        file.sync_all().expect("sync");
    }
}

#[cfg(target_os = "linux")]
#[path = "intelligence_forecast_cold_tests.rs"]
mod cold;

#[cfg(target_os = "linux")]
#[path = "intelligence_forecast_lookup_tests.rs"]
mod lookup;
