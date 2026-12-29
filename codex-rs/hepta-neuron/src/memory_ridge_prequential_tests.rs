//! P01: actual prequential quantized deployment under a fixed ridge anchor.
use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::time::Instant;

// Normal test runs need a fresh private directory too. Only an explicitly
// configured root is retained as evidence. The directory is created exactly
// once and the guard outlives all open files, including on Windows.
struct EphemeralRoot(PathBuf);

impl EphemeralRoot {
    fn create() -> Self {
        let pid = std::process::id();
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("system clock")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("hepta-p01-{pid}-{stamp}"));
        let mut builder = fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(&root).expect("exclusive temporary P01 root");
        Self(root)
    }
}

impl Drop for EphemeralRoot {
    fn drop(&mut self) {
        if let Err(error) = fs::remove_dir_all(&self.0) {
            eprintln!("P01 temporary cleanup failed: {error}");
        }
    }
}

struct Journal {
    directory: PathBuf,
    file: fs::File,
    sequence: u64,
    started: Instant,
    complete: bool,
    poisoned: Option<String>,
}

impl Journal {
    fn begin(root: &std::path::Path) -> Self {
        let directory = root.join("P01");
        fs::create_dir_all(directory.parent().unwrap()).unwrap();
        fs::create_dir(&directory).expect("new exclusive original control directory");
        let file = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(directory.join("ORIGINAL.jsonl"))
            .unwrap();
        Self {
            directory,
            file,
            sequence: 0,
            started: Instant::now(),
            complete: false,
            poisoned: None,
        }
    }

    fn record(&mut self, stage: &str, actual: serde_json::Value) -> std::io::Result<()> {
        if let Some(error) = &self.poisoned {
            return Err(std::io::Error::other(error.clone()));
        }
        let result = (|| {
            let mut bytes = serde_json::to_vec(&serde_json::json!({
                "sequence": self.sequence, "stage": stage, "actual": actual,
                "elapsed_wall_ns": self.started.elapsed().as_nanos().to_string()
            }))
            .map_err(std::io::Error::other)?;
            bytes.push(b'\n');
            self.file.write_all(&bytes)?;
            self.file.sync_all()
        })();
        if let Err(error) = &result {
            self.poisoned = Some(error.to_string());
        } else {
            self.sequence += 1;
        }
        result
    }

    fn event(&mut self, stage: &str, actual: serde_json::Value) {
        self.record(stage, actual).expect("durable original event");
    }

    fn original(&mut self, step: usize, role: &str, bytes: &[u8]) {
        let path = self
            .directory
            .join(format!("step-{step:02}-{role}.hmcell3"));
        let result = (|| -> std::io::Result<()> {
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&path)?;
            file.write_all(bytes)?;
            file.sync_all()
        })();
        if let Err(error) = result {
            let _ = writeln!(
                std::io::stderr().lock(),
                "HEPTA_PREQUENTIAL_ARTIFACT_IO_ERROR_V1 step={step} role={role} path={path:?} error={error}"
            );
            if let Err(journal_error) = self.record(
                "artifact_persistence_error",
                serde_json::json!({
                    "step":step, "role":role, "path":path, "error":error.to_string(),
                    "partial_file_completion":"unknown"
                }),
            ) {
                let _ = writeln!(
                    std::io::stderr().lock(),
                    "HEPTA_PREQUENTIAL_SECONDARY_JOURNAL_IO_ERROR_V1 {journal_error}"
                );
            }
            panic!("original artifact persistence failed: {error}");
        }
        self.event(
            "artifact_persisted",
            serde_json::json!({
                "step":step, "role":role, "path":path, "bytes":bytes.len(),
                "artifact_digest":Digest32::of_bytes(bytes).to_string()
            }),
        );
    }
}

impl Drop for Journal {
    fn drop(&mut self) {
        if !self.complete && self.poisoned.is_none() {
            let _ = self.record(
                "incomplete",
                serde_json::json!({
                    "thread_panicking":std::thread::panicking(),
                    "unrecorded_work":"unknown"
                }),
            );
        }
        if let Some(error) = &self.poisoned {
            let _ = writeln!(
                std::io::stderr().lock(),
                "HEPTA_PREQUENTIAL_IO_UNKNOWN_V1 {error}"
            );
        }
    }
}

#[test]
fn p01_actual_prequential_quantization_can_defeat_exact_ftrl_transfer() {
    let _trace = TraceScope::begin("P01");
    let _rank_trace = RankTraceScope::begin("P01");
    let retained = std::env::var_os("HEPTA_PREQUENTIAL_EVIDENCE_ROOT").map(PathBuf::from);
    let scratch;
    let root = if let Some(path) = retained.as_ref() {
        assert!(!path.as_os_str().is_empty(), "empty P01 evidence root");
        path
    } else {
        scratch = EphemeralRoot::create();
        &scratch.0
    };
    let mut journal = Journal::begin(root);
    let anchor = artifact((1, 1, 1), &[0, 0], &[0, 0]);
    let mut active = anchor.clone();
    let mut state = MemoryCellRidgeRankOneStateV1::from_state(
        MemoryCellRidgeStateV1::new(&anchor, epoch()).unwrap(),
    )
    .unwrap();
    let fixed_epoch = state.state().snapshot().epoch_binding;
    let mut generation = 1_u64;
    let mut deployed_loss = 0_i128;
    let mut zero_comparator_loss = 0_i128;
    let mut steps = Vec::new();
    journal.event(
        "started",
        serde_json::json!({
            "control":"P01", "test_process_id":std::process::id(),
            "test_executable":std::env::current_exe().unwrap(),
            "anchor_digest":anchor.digest.to_string(),
            "fixed_epoch":fixed_epoch.to_string(), "initial_generation":generation,
            "predeclared_labels_are_synthetic_not_blinded":true,
            "production_owner_adoptions":0, "bp_training_runs":0
        }),
    );
    for index in 0..8_usize {
        let step = index + 1;
        let active_digest = active.digest;
        journal.original(step, "before", &encoded(&active));
        journal.event(
            "prediction_request",
            serde_json::json!({
                "step":step, "generation":generation,
                "active_digest":active_digest.to_string(), "input_q12":[0]
            }),
        );
        let prediction_started = Instant::now();
        let result = active.predict_q12(&[0]);
        journal.event(
            "prediction_return",
            serde_json::json!({
                "step":step, "actual":format!("{result:?}"),
                "call_wall_ns":prediction_started.elapsed().as_nanos().to_string()
            }),
        );
        let prediction = result.unwrap().logits_q24;
        let expected_prediction = if index % 2 == 0 { 0 } else { Q };
        assert_eq!(prediction, vec![expected_prediction]);

        // This fixed synthetic label is selected only after the actual prediction returns.
        let target = if index % 2 == 0 { 5 * Q / 4 } else { -Q / 4 };
        journal.event(
            "label_observed",
            serde_json::json!({
                "step":step, "target_logits_q24":[target], "synthetic":true
            }),
        );
        let residual = i128::from(target - prediction[0]);
        deployed_loss += residual * residual;
        zero_comparator_loss += i128::from(target) * i128::from(target);
        let original_row = row(step as u8, &[0], &[target], 1);
        let revision = state.state().snapshot().revision;
        journal.event(
            "observe_request",
            serde_json::json!({
                "step":step, "row":format!("{original_row:?}"),
                "expected_epoch":fixed_epoch.to_string(), "expected_revision":revision
            }),
        );
        let mutation = state.observe(fixed_epoch, revision, original_row);
        journal.event(
            "observe_return",
            serde_json::json!({
                "step":step, "actual":format!("{mutation:?}")
            }),
        );
        let mutation = mutation.unwrap();
        assert_eq!(mutation.mutation, MemoryCellRidgeMutationV1::Applied);
        assert_eq!(mutation.after.revision, step as u64);
        assert!(mutation.factor_updated);
        let mut proposal_request = request(state.state(), &active);
        proposal_request.active_generation = generation;
        proposal_request.hard_guards.maximum_delta_l2 = 4.0 / Q as f64;
        proposal_request.hard_guards.maximum_raw_logit_delta_q24 = Q;
        proposal_request.hard_guards.maximum_constraint_residual_q24 = Q;
        journal.event(
            "proposal_request",
            serde_json::json!({
                "step":step, "request":format!("{proposal_request:?}")
            }),
        );
        let proposed = state.propose(&active, &proposal_request);
        journal.event(
            "proposal_return",
            serde_json::json!({
                "step":step, "actual":format!("{proposed:?}")
            }),
        );
        let (candidate_bytes, receipt) = match proposed.unwrap() {
            MemoryCellRidgeProposalV1::Candidate { artifact, receipt } => (artifact, receipt),
            MemoryCellRidgeProposalV1::NoUpdate(value) => {
                panic!("registered quantized prefix must change: {value:?}")
            }
        };
        journal.original(step, "candidate", &candidate_bytes);
        let candidate = MemoryCellArtifactV1::from_bytes(&candidate_bytes).unwrap();
        let expected_word = if index % 2 == 0 { 1_i16 } else { 0_i16 };
        assert_eq!(candidate.weights, vec![0, 0, 0, expected_word]);
        assert_eq!(receipt.anchor_digest, anchor.digest);
        assert_eq!(receipt.active_digest, active_digest);
        assert_eq!(receipt.active_generation, generation);
        assert_eq!(receipt.candidate_digest, candidate.digest);
        assert_eq!(receipt.state.epoch_binding, fixed_epoch);
        assert_eq!(receipt.state.revision, step as u64);
        assert_eq!(receipt.solver.factor_wall_nanos, 0);
        let improvement = receipt.active_objective.total - receipt.candidate_objective.total;
        let expected_improvement =
            i128::from(Q) * i128::from(Q) / if index % 2 == 0 { 2 } else { 1 };
        assert_eq!(improvement, expected_improvement);
        assert!(receipt.candidate_objective.total <= receipt.anchor_objective.total);
        let actual = serde_json::json!({
            "step":step, "prediction_q24":prediction[0], "target_q24":target,
            "active_generation":generation, "active_digest":active_digest.to_string(),
            "candidate_digest":candidate.digest.to_string(), "head_word":expected_word,
            "anchor_digest":receipt.anchor_digest.to_string(),
            "active_objective":receipt.active_objective.total.to_string(),
            "candidate_objective":receipt.candidate_objective.total.to_string(),
            "integer_objective_improvement":improvement.to_string(),
            "deployed_loss_so_far":deployed_loss.to_string(),
            "zero_comparator_loss_so_far":zero_comparator_loss.to_string()
        });
        // A deterministic single-thread test-harness replacement, not production admission/CAS.
        active = candidate;
        generation += 1;
        journal.event(
            "harness_replace",
            serde_json::json!({
                "step":step, "generation":generation, "active_digest":active.digest.to_string(),
                "production_owner_adoption":false
            }),
        );
        journal.event("step_complete", actual.clone());
        steps.push(actual);
    }
    let q_squared = i128::from(Q) * i128::from(Q);
    assert_eq!(deployed_loss, 25 * q_squared / 2);
    assert_eq!(zero_comparator_loss, 13 * q_squared / 2);
    assert_eq!(deployed_loss - zero_comparator_loss, 6 * q_squared);
    assert_eq!(generation, 9);
    assert_eq!(active.digest, anchor.digest);
    journal.event(
        "complete",
        serde_json::json!({
            "steps":8, "deployed_loss":deployed_loss.to_string(),
            "zero_comparator_loss":zero_comparator_loss.to_string(),
            "deployed_regret":(deployed_loss-zero_comparator_loss).to_string(),
            "production_owner_adoptions":0, "bp_training_runs":0
        }),
    );
    journal.complete = true;
    let trace = ridge_trace::finish("P01");
    let rank_trace = rank_one_trace::finish("P01");
    println!(
        "HEPTA_MEMORY_PREQUENTIAL_CONTROL_V1 {}",
        serde_json::json!({
            "control":"P01", "steps":steps, "trace":trace, "rank_trace":rank_trace,
            "actual_prelabel_predictions":8, "controlled_harness_replacements":8,
            "production_owner_adoptions":0, "bp_training_runs":0,
            "deployed_loss":deployed_loss.to_string(),
            "zero_comparator_loss":zero_comparator_loss.to_string(),
            "deployed_regret":(deployed_loss-zero_comparator_loss).to_string(),
            "journal_records":journal.sequence
        })
    );
}
