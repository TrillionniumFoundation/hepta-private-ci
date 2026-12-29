//! Fixed deterministic paired workloads; no optimizer or model is mocked.
use super::super::super::super::MemoryCellEditConstraintV1;
use super::super::super::super::MemoryCellEditGoalV1;
use super::super::super::super::MemoryCellEditRequestV1;
use super::super::super::super::ridge_trace;
use super::super::super::ExactStatistics;
use super::super::super::MemoryCellRidgeEpochV1;
use super::super::super::rank_one_trace;
use super::super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::time::Instant;

const Q: i64 = 4096;
const K: usize = 4;

fn id(label: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"hepta.rank-one.paired-controls.v1:", label])
}

pub(super) fn model(h: usize, teacher: bool) -> MemoryCellArtifactV1 {
    let mut bytes = b"HMCELL3\0".to_vec();
    for word in [1_u16, h as u16, h as u16, K as u16] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&(Q as u32).to_le_bytes());
    bytes.extend_from_slice(&(((h + 1) * (h + K)) as u32).to_le_bytes());
    for input in 0..=h {
        for hidden in 0..h {
            let value = if input == hidden { Q as i16 } else { 0 };
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    for row in 0..=h {
        for output in 0..K {
            let value: i16 = if teacher && row < h {
                if (row + output) % 2 == 0 { 12 } else { -12 }
            } else {
                0
            };
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    MemoryCellArtifactV1::from_bytes(&bytes).expect("actual full artifact")
}

fn config() -> MemoryCellRidgeEpochV1 {
    MemoryCellRidgeEpochV1 {
        epoch: id(b"epoch"),
        encoder: id(b"encoder"),
        preprocessor: id(b"preprocessor"),
        target_projection: id(b"projection"),
        objective: id(b"objective"),
        source_scope: id(b"source-scope"),
        lambda_raw: (Q * Q) as u64,
        identity_capacity: 64,
    }
}

pub(super) fn observations(h: usize, n: usize) -> Vec<MemoryCellRidgeObservationV1> {
    let teacher = model(h, true);
    (0..n)
        .map(|index| {
            let mut input = vec![0; h];
            input[index] = Q as i16;
            let targets = teacher
                .predict_q12(&input)
                .expect("actual teacher")
                .logits_q24;
            let expected = (0..K)
                .map(|output| {
                    if (index + output) % 2 == 0 {
                        12 * Q
                    } else {
                        -12 * Q
                    }
                })
                .collect::<Vec<_>>();
            assert_eq!(targets, expected);
            MemoryCellRidgeObservationV1 {
                identity: id(&(index as u64).to_le_bytes()),
                source_binding: id(
                    &[b"row-source:".as_slice(), &(index as u64).to_le_bytes()].concat()
                ),
                input_q12: input,
                target_logits_q24: targets,
                weight: 1,
            }
        })
        .collect()
}

fn request(
    state: &MemoryCellRidgeStateV1,
    active: &MemoryCellArtifactV1,
) -> MemoryCellRidgeProposalRequestV1 {
    MemoryCellRidgeProposalRequestV1 {
        expected_epoch: state.epoch_binding,
        expected_revision: state.revision,
        expected_active_digest: active.digest,
        active_generation: 1,
        minimum_objective_improvement: 1,
        hard_guards: MemoryCellEditRequestV1 {
            encoder_digest: state.epoch.encoder,
            objective_digest: state.epoch.objective,
            constraints: vec![MemoryCellEditConstraintV1 {
                input_q12: vec![0; active.input_dimension],
                goal: MemoryCellEditGoalV1::ReplaceLogitsQ24(vec![0; K]),
            }],
            maximum_delta_l2: 8.0,
            maximum_raw_logit_delta_q24: 1024 * Q,
            maximum_constraint_residual_q24: 64 * Q,
        },
    }
}

fn nearest(num: i64, den: i64) -> i16 {
    assert!(den > 0);
    let a = num.abs();
    let rem = a % den;
    assert_ne!(
        2 * rem,
        den,
        "these fixed controls contain no half-word tie"
    );
    let rounded = a / den + i64::from(2 * rem > den);
    (if num < 0 { -rounded } else { rounded }) as i16
}

pub(super) fn oracle(h: usize, n: usize) -> Vec<i16> {
    let mut words = vec![0; (h + 1) * K];
    for output in 0..K {
        let sum: i64 = (0..n)
            .map(|j| if (j + output) % 2 == 0 { 12 } else { -12 })
            .sum();
        let d = n as i64 + 2;
        for row in 0..n {
            let t = if (row + output) % 2 == 0 { 12 } else { -12 };
            words[row * K + output] = nearest(t * d - sum, 2 * d);
        }
        words[h * K + output] = nearest(sum, d);
    }
    words
}

enum Arm {
    Fresh(Box<MemoryCellRidgeStateV1>),
    Cached(Box<MemoryCellRidgeRankOneStateV1>),
}

impl Arm {
    fn state(&self) -> &MemoryCellRidgeStateV1 {
        match self {
            Self::Fresh(value) => value,
            Self::Cached(value) => value.state(),
        }
    }
    fn add(
        &mut self,
        row: MemoryCellRidgeObservationV1,
    ) -> Result<(MemoryCellRidgeMutationV1, serde_json::Value), String> {
        let epoch = self.state().epoch_binding;
        let revision = self.state().revision;
        match self {
            Self::Fresh(value) => value
                .observe(epoch, revision, row)
                .map(|mutation| (mutation, serde_json::Value::Null))
                .map_err(|e| format!("{e:?}")),
            Self::Cached(value) => value
                .observe(epoch, revision, row)
                .map(|r| {
                    let actual = serde_json::json!({"clone_wall_ns":r.clone_wall_nanos.to_string(),
                    "exact_mutation_wall_ns":r.exact_mutation_wall_nanos.to_string(),
                    "factor_update_wall_ns":r.factor_update_wall_nanos.to_string(),
                    "total_wall_ns":r.total_wall_nanos.to_string(),
                    "factor_updated":r.factor_updated,"diagonal_steps":r.diagonal_steps,
                    "off_diagonal_steps":r.off_diagonal_steps});
                    (r.mutation, actual)
                })
                .map_err(|e| format!("{e:?}")),
        }
    }
    fn propose(&self, anchor: &MemoryCellArtifactV1) -> Result<MemoryCellRidgeProposalV1, String> {
        let r = request(self.state(), anchor);
        match self {
            Self::Fresh(value) => value.propose(anchor, &r).map_err(|e| format!("{e:?}")),
            Self::Cached(value) => value.propose(anchor, &r).map_err(|e| format!("{e:?}")),
        }
    }
}

struct Step {
    statistics: ExactStatistics,
    snapshot: MemoryCellRidgeSnapshotV1,
    artifact: Vec<u8>,
    predictions: Vec<Vec<i64>>,
    actual: serde_json::Value,
}

struct Measurement {
    steps: Vec<Step>,
    trace: Vec<(u64, u64, u64)>,
    rank_trace: Vec<(u64, u64, u64)>,
    actual: serde_json::Value,
}

fn difference(after: Vec<(u64, u64, u64)>, before: Vec<(u64, u64, u64)>) -> Vec<(u64, u64, u64)> {
    assert_eq!(after.len(), before.len());
    after
        .into_iter()
        .zip(before)
        .map(|(a, b)| {
            (
                a.0.checked_sub(b.0).unwrap(),
                a.1.checked_sub(b.1).unwrap(),
                a.2.checked_sub(b.2).unwrap(),
            )
        })
        .collect()
}

struct ArmJournal {
    directory: Option<PathBuf>,
    file: Option<fs::File>,
    started: Instant,
    sequence: u64,
    complete: bool,
    poisoned: Option<String>,
}

impl ArmJournal {
    fn begin(control: &str, repetition: usize, cached: bool) -> Self {
        let started = Instant::now();
        let (directory, file) = if let Ok(root) = std::env::var("HEPTA_RANK_ONE_EVIDENCE_ROOT") {
            let parent = PathBuf::from(root).join(control);
            fs::create_dir_all(&parent).unwrap();
            let name = if cached { "cached" } else { "fresh" };
            let directory = parent.join(format!("rep-{repetition}-{name}"));
            fs::create_dir(&directory).expect("new arm journal directory");
            let file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(directory.join("ORIGINAL.jsonl"))
                .unwrap();
            (Some(directory), Some(file))
        } else {
            (None, None)
        };
        let mut value = Self {
            directory,
            file,
            started,
            sequence: 0,
            complete: false,
            poisoned: None,
        };
        value.event(
            "arm_begin",
            serde_json::json!({"control":control,"repetition":repetition,
            "cached":cached,"process_id":std::process::id()}),
        );
        value
    }

    fn record(&mut self, stage: &str, actual: serde_json::Value) -> std::io::Result<()> {
        if let Some(error) = &self.poisoned {
            return Err(std::io::Error::other(error.clone()));
        }
        let attempted = (|| -> std::io::Result<()> {
            if let Some(file) = self.file.as_mut() {
                let value = serde_json::json!({"sequence":self.sequence,"stage":stage,
                    "elapsed_wall_ns":self.started.elapsed().as_nanos().to_string(),"actual":actual});
                let mut bytes = serde_json::to_vec(&value).map_err(std::io::Error::other)?;
                bytes.push(b'\n');
                file.write_all(&bytes)?;
                file.sync_all()?;
            }
            Ok(())
        })();
        if let Err(error) = attempted {
            self.poisoned = Some(error.to_string());
            return Err(error);
        }
        self.sequence += 1;
        Ok(())
    }

    fn event(&mut self, stage: &str, actual: serde_json::Value) {
        self.record(stage, actual)
            .expect("durable original arm event");
    }

    fn candidate(&mut self, prefix: usize, bytes: &[u8]) -> serde_json::Value {
        let identity = Digest32::of_bytes(bytes).to_string();
        let path = self
            .directory
            .as_ref()
            .map(|directory| directory.join(format!("step-{prefix:03}.hmcell3")));
        if let Some(path) = &path {
            let attempted = (|| -> std::io::Result<()> {
                let mut file = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(path)?;
                file.write_all(bytes)?;
                file.sync_all()
            })();
            if let Err(error) = attempted {
                let failure = serde_json::json!({"prefix":prefix,
                    "path":path,"bytes_returned":bytes.len(),"artifact_digest":identity,
                    "actual_error":error.to_string(),"partial_file_completion":"unknown",
                    "elapsed_wall_ns":self.started.elapsed().as_nanos().to_string()});
                let _ = writeln!(
                    std::io::stderr().lock(),
                    "HEPTA_MEMORY_RANK_ONE_CANDIDATE_IO_ERROR_V1 {failure}"
                );
                self.event("candidate_persistence_error", failure);
                panic!("candidate original persistence failed: {error}");
            }
        }
        self.event(
            "candidate_return_observed",
            serde_json::json!({
            "prefix":prefix,"bytes":bytes.len(),"artifact_digest":identity}),
        );
        let value = serde_json::json!({"prefix":prefix,"path":path,
            "persisted":path.is_some(),"bytes":bytes.len(),"artifact_digest":identity});
        self.event("candidate_persisted", value.clone());
        value
    }

    fn finish(&mut self) -> serde_json::Value {
        self.event(
            "arm_complete",
            serde_json::json!({"all_registered_prefixes_completed":true}),
        );
        self.complete = true;
        serde_json::json!({"persisted":self.directory.is_some(),"directory":self.directory,
            "complete":true,"journal_records":self.sequence})
    }
}

impl Drop for ArmJournal {
    fn drop(&mut self) {
        if self.complete {
            return;
        }
        if self.poisoned.is_none() {
            let _ = self.record(
                "arm_incomplete",
                serde_json::json!({
                "thread_panicking":std::thread::panicking(),
                "later_or_unrecorded_work":"unknown; do not reconstruct"}),
            );
        }
        if let Some(error) = &self.poisoned {
            // An uncertain journal tail is never appended to or repaired.
            let _ = writeln!(
                std::io::stderr().lock(),
                "HEPTA_MEMORY_RANK_ONE_IO_UNKNOWN_V1 {}",
                serde_json::json!({"directory":self.directory,"first_io_error":error,
                    "elapsed_wall_ns":self.started.elapsed().as_nanos().to_string(),
                    "next_sequence_unpublished":self.sequence,"tail":"unknown"})
            );
        }
    }
}

fn prediction(
    journal: &mut ArmJournal,
    prefix: usize,
    query: &str,
    candidate: &MemoryCellArtifactV1,
    input: &[i16],
) -> Vec<i64> {
    journal.event(
        "prediction_request",
        serde_json::json!({"prefix":prefix,
        "query":query,"candidate":candidate.digest.to_string(),"input_q12":input}),
    );
    let started = Instant::now();
    match candidate.predict_q12(input) {
        Ok(readout) => {
            journal.event(
                "prediction_return",
                serde_json::json!({"prefix":prefix,
                "query":query,"logits_q24":readout.logits_q24,
                "actual_call_wall_ns":started.elapsed().as_nanos().to_string()}),
            );
            readout.logits_q24
        }
        Err(error) => {
            journal.event(
                "prediction_error",
                serde_json::json!({"prefix":prefix,
                "query":query,"error":format!("{error:?}"),
                "actual_call_wall_ns":started.elapsed().as_nanos().to_string()}),
            );
            panic!("registered actual prediction failed: {error:?}");
        }
    }
}

fn run_arm(
    control: &str,
    repetition: usize,
    cached: bool,
    anchor: &MemoryCellArtifactV1,
    rows: &[MemoryCellRidgeObservationV1],
) -> Measurement {
    let all_started = Instant::now();
    let old_trace = ridge_trace::snapshot_counts();
    let old_rank_trace = rank_one_trace::snapshot_counts();
    let compute_started = Instant::now();
    let mut journal = ArmJournal::begin(control, repetition, cached);
    let base = MemoryCellRidgeStateV1::new(anchor, config()).unwrap();
    let mut arm = if cached {
        Arm::Cached(Box::new(
            MemoryCellRidgeRankOneStateV1::from_state(base).unwrap(),
        ))
    } else {
        Arm::Fresh(Box::new(base))
    };
    let initialization = match &arm {
        Arm::Fresh(_) => serde_json::Value::Null,
        Arm::Cached(value) => serde_json::json!({
            "factor_wall_ns":value.initialization().factor_wall_nanos.to_string(),
            "total_wall_ns":value.initialization().total_wall_nanos.to_string(),
            "factor_bytes":value.initialization().factor_bytes}),
    };
    let mut steps = Vec::new();
    let h = anchor.hidden_width;
    for (index, row) in rows.iter().enumerate() {
        journal.event("observe_request", serde_json::json!({"prefix":index+1,
            "row_identity":row.identity.to_string(),"source_binding":row.source_binding.to_string(),
            "input_q12":row.input_q12,"target_logits_q24":row.target_logits_q24,"weight":row.weight,
            "expected_epoch":arm.state().epoch_binding.to_string(),"expected_revision":arm.state().revision}));
        let mutation_started = Instant::now();
        let returned_mutation = arm.add(row.clone());
        let mutation_wall = mutation_started.elapsed().as_nanos();
        journal.event(
            "observe_return",
            serde_json::json!({"prefix":index+1,
            "actual":returned_mutation.as_ref().map(|(m,r)| (format!("{m:?}"),r)),
            "actual_call_wall_ns":mutation_wall.to_string()}),
        );
        let (mutation_kind, mutation) =
            returned_mutation.expect("registered observation must apply");
        assert_eq!(mutation_kind, MemoryCellRidgeMutationV1::Applied);
        if cached {
            assert_eq!(mutation["factor_updated"], true);
            assert_eq!(mutation["diagonal_steps"], h + 1);
            assert_eq!(mutation["off_diagonal_steps"], (h + 1) * h / 2);
        }
        journal.event(
            "proposal_request",
            serde_json::json!({"prefix":index+1,
            "request":format!("{:?}",request(arm.state(),anchor))}),
        );
        let proposal_started = Instant::now();
        let returned_proposal = arm.propose(anchor);
        let proposal_wall = proposal_started.elapsed().as_nanos();
        let (artifact, receipt) = match returned_proposal {
            Ok(MemoryCellRidgeProposalV1::Candidate { artifact, receipt }) => (artifact, receipt),
            other => {
                journal.event(
                    "proposal_not_candidate",
                    serde_json::json!({"prefix":index+1,
                    "actual":format!("{other:?}"),"actual_call_wall_ns":proposal_wall.to_string()}),
                );
                panic!("registered basis prefix must return a changed candidate");
            }
        };
        let saved_candidate = journal.candidate(index + 1, &artifact);
        journal.event(
            "candidate_receipt",
            serde_json::json!({"prefix":index+1,
            "receipt":format!("{receipt:?}"),"actual_call_wall_ns":proposal_wall.to_string()}),
        );
        let candidate = MemoryCellArtifactV1::from_bytes(&artifact).unwrap();
        let head = &candidate.weights[(h + 1) * h..];
        let expected = oracle(h, index + 1);
        assert_eq!(head, expected);
        assert!(receipt.candidate_objective.total < receipt.anchor_objective.total);
        assert_eq!(receipt.active_digest, anchor.digest);
        assert_eq!(receipt.active_generation, 1);
        if cached {
            assert_eq!(receipt.solver.factor_wall_nanos, 0);
        }

        let mut predictions = Vec::new();
        for (j, observed) in rows[..=index].iter().enumerate() {
            let actual = prediction(
                &mut journal,
                index + 1,
                &format!("seen-{j}"),
                &candidate,
                &observed.input_q12,
            );
            let exact = (0..K)
                .map(|o| Q * (i64::from(expected[j * K + o]) + i64::from(expected[h * K + o])))
                .collect::<Vec<_>>();
            assert_eq!(actual, exact);
            predictions.push(actual);
        }
        let zero = prediction(&mut journal, index + 1, "zero", &candidate, &vec![0; h]);
        assert_eq!(
            zero,
            (0..K)
                .map(|o| Q * i64::from(expected[h * K + o]))
                .collect::<Vec<_>>()
        );
        predictions.push(zero);
        let identity = match &arm {
            Arm::Fresh(_) => None,
            Arm::Cached(value) => Some(value.factor_identity().unwrap().to_string()),
        };
        let actual = serde_json::json!({
            "prefix":index+1,"candidate":candidate.digest.to_string(),"request":receipt.request_digest.to_string(),
            "actual_factor_identity":identity,"head_words":head,"predictions_q24":predictions,
            "anchor_objective":receipt.anchor_objective.total.to_string(),
            "candidate_objective":receipt.candidate_objective.total.to_string(),
            "candidate_data_objective":receipt.candidate_objective.data.to_string(),
            "candidate_anchor_objective":receipt.candidate_objective.anchor.to_string(),
            "maximum_relative_residual":receipt.solver.maximum_relative_residual,
            "factor_wall_ns":receipt.solver.factor_wall_nanos.to_string(),
            "solve_wall_ns":receipt.solver.solve_wall_nanos.to_string(),
            "diagnostic_wall_ns":receipt.solver.diagnostic_wall_nanos.to_string(),
            "proposal_total_wall_ns":receipt.total_wall_nanos.to_string(),
            "mutation_wall_ns":mutation_wall.to_string(),"cached_mutation":mutation,
            "owner_adoptions":0,"candidate_original":saved_candidate});
        journal.event("prefix_complete", actual.clone());
        steps.push(Step {
            statistics: arm.state().statistics.clone(),
            snapshot: arm.state().snapshot(),
            artifact,
            predictions,
            actual,
        });
    }
    drop(arm);
    let compute_wall = compute_started.elapsed().as_nanos();
    let io_started = Instant::now();
    let saved = journal.finish();
    let io_wall = io_started.elapsed().as_nanos();
    let trace = difference(ridge_trace::snapshot_counts(), old_trace);
    let rank_trace = difference(rank_one_trace::snapshot_counts(), old_rank_trace);
    drop(journal);
    let wall = all_started.elapsed().as_nanos();
    let actual = serde_json::json!({"arm":if cached {"cached"} else {"fresh"},
        "repetition":repetition,"numeric_checks_and_online_evidence_wall_ns":compute_wall.to_string(),
        "final_journal_seal_wall_ns":io_wall.to_string(),"arm_through_persistence_wall_ns":wall.to_string(),
        "initialization":initialization,"trace_delta":trace,"rank_trace_delta":rank_trace,
        "steps":steps.iter().map(|s|s.actual.clone()).collect::<Vec<_>>(),"saved":saved,
        "phase_scopes_not_additive_with_total":true});
    Measurement {
        steps,
        trace,
        rank_trace,
        actual,
    }
}

fn paired(control: &str, h: usize, n: usize) {
    let _trace = ridge_trace::Scope::begin(control);
    let _rank_trace = rank_one_trace::Scope::begin(control);
    let whole_started = Instant::now();
    let shared_started = Instant::now();
    let anchor = model(h, false);
    let rows = observations(h, n);
    let shared_wall = shared_started.elapsed().as_nanos();
    let mut pairs = Vec::new();
    for (repetition, order) in [[false, true], [true, false], [true, false], [false, true]]
        .into_iter()
        .enumerate()
    {
        let mut arms = Vec::new();
        for cached in order {
            let call_started = Instant::now();
            let mut measured = run_arm(control, repetition, cached, &anchor, &rows);
            let outer_wall = call_started.elapsed().as_nanos();
            measured.actual["outer_arm_call_wall_ns"] = serde_json::json!(outer_wall.to_string());
            arms.push(measured);
        }
        let (fresh, cached) = if order[0] {
            (&arms[1], &arms[0])
        } else {
            (&arms[0], &arms[1])
        };
        assert_eq!(fresh.trace, cached.trace);
        assert_eq!(fresh.trace.len(), 6);
        assert!(fresh.trace.iter().all(|x| x.0 == x.1 && x.2 == 0));
        assert_eq!(
            fresh.rank_trace,
            vec![(0, 0, 0), (n as u64, n as u64, 0), (0, 0, 0)]
        );
        assert_eq!(
            cached.rank_trace,
            vec![(1, 1, 0), (1, 1, 0), (n as u64, n as u64, 0)]
        );
        assert_eq!(fresh.steps.len(), n);
        assert_eq!(cached.steps.len(), n);
        for (a, b) in fresh.steps.iter().zip(&cached.steps) {
            assert_eq!(a.statistics, b.statistics);
            assert_eq!(a.snapshot, b.snapshot);
            assert_eq!(a.artifact, b.artifact);
            assert_eq!(a.predictions, b.predictions);
            assert_eq!(
                a.actual["candidate_objective"],
                b.actual["candidate_objective"]
            );
            assert_ne!(a.actual["request"], b.actual["request"]);
        }
        pairs.push(serde_json::json!({"repetition":repetition,
            "order":order.map(|v| if v {"cached"} else {"fresh"}),
            "exact_statistics_and_all_integer_artifacts_equal":true,
            "arms":arms.iter().map(|a|a.actual.clone()).collect::<Vec<_>>()}));
    }
    let before_frame_wall = whole_started.elapsed().as_nanos();
    let trace = ridge_trace::finish(control);
    let rank_trace = rank_one_trace::finish(control);
    println!(
        "HEPTA_MEMORY_RANK_ONE_CONTROL_V1 {}",
        serde_json::json!({
        "control":control,"actual":{"input_dimension":h,"hidden":h,"outputs":K,
        "positive_rows_per_arm":n,"paired_repetitions":4,"paired_prefix_proposals":8*n,
        "shared_artifact_and_actual_teacher_acquisition_wall_ns":shared_wall.to_string(),
        "control_before_frame_wall_ns":before_frame_wall.to_string(),"pairs":pairs,
        "serving_adoptions":0,"bp_training_runs":0,"prior_experiments_replayed":false,
        "timing_scope":"fixed basis fixture, original constraints/quantizer/quality checks; state construction and cached factor initialization charged; cached getter audit hash and symmetric retained statistics charged; complete outer arm includes artifact persistence; frame serialization and result cleanup are only in whole command"},
        "trace":trace,"rank_trace":rank_trace})
    );
}

#[test]
fn r09_paired_basis_h8_n8() {
    paired("R09", 8, 8);
}

#[test]
fn r10_paired_basis_h32_n16() {
    paired("R10", 32, 16);
}

#[test]
fn r11_paired_basis_h128_n8() {
    paired("R11", 128, 8);
}

#[test]
fn r12_paired_basis_h256_n8() {
    paired("R12", 256, 8);
}
