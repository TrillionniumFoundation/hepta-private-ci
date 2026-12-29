//! Linux test fixture only. Publication and adoption remain outside this port.
use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Write;
use std::process::Command;
use std::process::Stdio;
use std::time::Instant;

#[path = "hcsn_weights.rs"]
mod fixture_bank;

const EDITOR: &str = include_str!("hcsn_matrix_editor.py");
const PARAMETER: &str = "hcsn.clock0.row240.w2";
const BANK_BYTES: usize = 514 * 20;
const DATA_BYTES: usize = 56;
const ONE: u64 = 1 << 30;
const DELTA_Q24: i64 = 3072;
const PARENT: &str = "parent.bin";

fn bank_bytes() -> Vec<u8> {
    fixture_bank::TABLE
        .iter()
        .flatten()
        .flat_map(|word| word.to_be_bytes())
        .collect()
}

fn base_with_bank() -> CellDefinitionV1<HcsnEventConfigV1> {
    let mut base = definition_event();
    // In this fixture the entire parameter bundle is the canonical 10,280-byte bank.
    base.bundle_digest = Digest32::of_bytes(&bank_bytes());
    base.runtime.weights_digest = base.bundle_digest;
    base
}

#[derive(Clone)]
struct Calibration {
    previous: [u32; 8],
    drive: i64,
    before: i64,
    target: i64,
}

impl Calibration {
    fn bytes(&self) -> Vec<u8> {
        let mut body = Vec::with_capacity(DATA_BYTES);
        for v in self.previous {
            body.extend_from_slice(&v.to_be_bytes());
        }
        for v in [self.drive, self.before, self.target] {
            body.extend_from_slice(&v.to_be_bytes());
        }
        assert_eq!(body.len(), DATA_BYTES);
        body
    }
}

fn word(b: &[u8], i: usize) -> u32 {
    u32::from_be_bytes(checked(b[i * 4..i * 4 + 4].try_into()))
}

// An independent Rust evaluation at the exact signed grid points of the fixture.
// This checks all eight next-state words, not only the edited coefficient.
fn replay(bank: &[u8], data: &Calibration) -> ([u32; 8], i64) {
    assert_eq!(bank.len(), BANK_BYTES);
    assert_eq!(data.drive, 7 * Q);
    let mut state = [0_u32; 8];
    for (slot, row) in [240, 16, 497, 273].into_iter().enumerate() {
        let w = |k: usize| u64::from(word(bank, row * 5 + k));
        let i = 2 * slot;
        let b = u64::from(data.previous[i]);
        let u = u64::from(data.previous[i + 1]);
        state[i] = ((w(0) * b + w(1) * u + w(2) * ONE + ONE / 2) / ONE) as u32;
        state[i + 1] = ((w(3) * u + w(4) * ONE + ONE / 2) / ONE) as u32;
    }
    let diff = i64::from(state[0]) - i64::from(state[2])
        + i64::from(state[4]) - i64::from(state[6]);
    (state, 3 * diff / 128)
}

fn verify_edit(parent: &[u8], child: &[u8], data: &Calibration) {
    assert_eq!(parent, bank_bytes().as_slice());
    assert_eq!(child.len(), BANK_BYTES);
    let mut changed = Vec::new();
    for row in 0..514 {
        let k = row * 5;
        let w = |j: usize| u64::from(word(child, k + j));
        assert!(w(0) + w(1) + w(2) <= ONE - 3);
        assert!(w(3) + w(4) <= ONE - 3);
        for j in k..k + 5 {
            if word(parent, j) != word(child, j) {
                changed.push(j);
            }
        }
    }
    assert_eq!(changed, vec![240 * 5 + 2]);
    let (mut expected, original) = replay(parent, data);
    assert_eq!(original, data.before);
    expected[0] += 1 << 17;
    assert_eq!(data.target, data.before + DELTA_Q24);
    assert_eq!(replay(child, data), (expected, data.target));
}

fn proposal<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    data: &Calibration,
    name: &str,
) -> CellUpdateRequestV1 {
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(PARAMETER.len() as u32).to_be_bytes());
    mask.extend_from_slice(PARAMETER.as_bytes());
    CellUpdateRequestV1 {
        proposal_id: id(name),
        scope: scope("run1"),
        base_bundle_digest: definition.bundle_digest,
        source_frontier: d("frontier"),
        dataset_digest: Digest32::of_bytes(&data.bytes()),
        dataset_bytes: DATA_BYTES as u64,
        credit_profile_digest: d("fixture-gridpoint-target-q24-v1"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![id(PARAMETER)],
        from_generation: definition.runtime.generation,
        candidate_generation: checked(Generation::new(definition.runtime.generation.get() + 1)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: DATA_BYTES as u64,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 512 * 1024 * 1024,
        },
    }
}

fn put_once(path: &std::path::Path, bytes: &[u8]) {
    let mut file = checked(fs::OpenOptions::new().write(true).create_new(true).open(path));
    checked(file.write_all(bytes));
    checked(file.sync_all());
}

fn parent_hwm_bytes() -> u64 {
    let status = checked(fs::read_to_string("/proc/self/status"));
    let value = status
        .lines()
        .find_map(|line| line.strip_prefix("VmHWM:"))
        .and_then(|s| s.split_whitespace().next())
        .unwrap_or_else(|| panic!("Linux parent high-water RSS unavailable"));
    checked(value.parse::<u64>()) * 1024
}

#[derive(Default, Debug, PartialEq, Eq)]
struct Calls {
    learner: usize,
    editor: usize,
    writes: usize,
}

struct FileLearner<'a, K: CellKernelV1> {
    definition: &'a CellDefinitionV1<K>,
    calibration: &'a Calibration,
    fixture: &'a Fixture,
    name: &'static str,
    calls: Calls,
}

impl<K: CellKernelV1> FileLearner<'_, K> {
    fn output(&self) -> std::path::PathBuf {
        self.fixture.0.join("candidates").join(self.name)
    }
}

impl<K: CellKernelV1> CellUpdatePortV1 for FileLearner<'_, K> {
    fn propose(
        &mut self,
        req: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        let started = Instant::now();
        self.calls.learner += 1;
        // A direct call to the trait also checks the sealed role before any I/O.
        let seal = crate::cell_kernel::sealed::Kernel::role_seal(&self.definition.native)
            .ok_or(CellExecutionError::InvalidInput)?;
        seal.check_scope(&req.scope)?;
        match seal.role.capability_profile.update_mode {
            CellUpdateModeV1::InferenceOnly => return Err(CellExecutionError::InvalidInput),
            CellUpdateModeV1::OutcomeProposal
            | CellUpdateModeV1::OnlineConstrained
            | CellUpdateModeV1::BatchCandidate => {}
        }
        if self.definition.semantic_digest()? != seal.bound
            || req != &proposal(self.definition, self.calibration, self.name)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if self.calibration.before == self.calibration.target {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }

        let bank = checked(fs::read(self.fixture.0.join(PARENT)));
        if Digest32::of_bytes(&bank) != req.base_bundle_digest || bank != bank_bytes() {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let mut message = self.calibration.bytes();
        message.extend_from_slice(&bank);
        self.calls.editor += 1;
        let mut proc = checked(
            Command::new("/usr/bin/python3")
                .args(["-I", "-B", "-S", "-c", EDITOR])
                .env_clear()
                .current_dir(&self.fixture.0)
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .spawn(),
        );
        {
            let mut input = proc.stdin.take().unwrap_or_else(|| panic!("editor stdin"));
            checked(input.write_all(&message));
        }
        let output = checked(proc.wait_with_output());
        assert!(output.status.success() && output.stderr.is_empty());
        assert_eq!(output.stdout.len(), 8 + BANK_BYTES);
        let (rss, child) = output.stdout.split_at(8);
        let child_rss = u64::from_be_bytes(checked(rss.try_into()));
        assert!(child_rss > 0);
        verify_edit(&bank, child, self.calibration);
        let path = self.output();
        put_once(&path, child);
        self.calls.writes += 1;
        let artifact = checked(fs::read(&path));
        assert_eq!(artifact.as_slice(), child);
        let peak = child_rss + parent_hwm_bytes();
        let elapsed = checked(u64::try_from(started.elapsed().as_micros()));
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id: req.proposal_id.clone(),
            base_bundle_digest: req.base_bundle_digest,
            dataset_digest: req.dataset_digest,
            credit_profile_digest: req.credit_profile_digest,
            trainable_mask_digest: req.trainable_mask_digest,
            candidate_generation: req.candidate_generation,
            candidate_artifact_digest: Digest32::of_bytes(&artifact),
            changed_parameters: vec![id(PARAMETER)],
            executed_steps: 1,
            elapsed_micros: elapsed,
            peak_working_bytes: peak,
            authority: AuthorityPosture::DENY_ALL,
        })))
    }
}

// The default update API also serves unbound historical kernels. This fixture's
// adapter requires a seal and leaves the existing InferenceOnly gate observable.
fn sealed_entry<K: CellKernelV1>(
    owner: &CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    learner: &mut FileLearner<'_, K>,
    req: &CellUpdateRequestV1,
) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
    let definition = learner.definition;
    if crate::cell_kernel::sealed::Kernel::role_seal(&definition.native).is_none() {
        return Err(CellExecutionError::InvalidInput);
    }
    propose_cell_update(definition, owner, learner, req)
}

#[derive(Debug, Eq, PartialEq)]
struct Image<K: CellKernelV1> {
    partition: CellJournalPartitionV1<K>,
    snapshot: CellOwnerSnapshotV1<K>,
    header: Vec<u8>,
    head: Option<JournalAnchor>,
    witness: Option<JournalAnchor>,
    length: u64,
    journal_bytes: Vec<u8>,
    witness_bytes: Vec<u8>,
    parent_bytes: Vec<u8>,
}

fn image<K: CellKernelV1>(
    fixture: &Fixture,
    owner: &CellOwnerJournalV1<FileAnchorWitnessStore, K>,
) -> Image<K> {
    assert!(owner.healthy);
    assert_eq!(owner.specs.len(), 1);
    assert!(checked(owner.pending_inference(&scope("run1"))).is_none());
    let parent_bytes = checked(fs::read(fixture.0.join(PARENT)));
    assert_eq!(parent_bytes, bank_bytes());
    let digest = Digest32::of_bytes(&parent_bytes);
    assert_eq!(owner.specs[0].definition.bundle_digest, digest);
    assert_eq!(owner.specs[0].definition.runtime.weights_digest, digest);
    let witness = checked(owner.witness.current());
    assert!(witness.is_some());
    assert_eq!(witness, owner.head);
    Image {
        partition: owner.specs[0].clone(),
        snapshot: checked(owner.snapshot(&scope("run1"))),
        header: owner.header.clone(),
        head: owner.head,
        witness,
        length: owner.length,
        journal_bytes: checked(fs::read(fixture.0.join(JOURNAL_FILE))),
        witness_bytes: checked(fs::read(fixture.0.join("witness"))),
        parent_bytes,
    }
}

fn artifacts(fixture: &Fixture) -> Vec<(std::ffi::OsString, Vec<u8>)> {
    let mut out = Vec::new();
    for ent in checked(fs::read_dir(fixture.0.join("candidates"))) {
        let ent = checked(ent);
        assert!(checked(ent.file_type()).is_file());
        out.push((ent.file_name(), checked(fs::read(ent.path()))));
    }
    out.sort();
    out
}

fn exercise<K: CellKernelV1<Checkpoint = HcsnEventCheckpointV1>>(
    definition: CellDefinitionV1<K>,
    encoder: &impl CellInputEncoderV1<K>,
    mode: Option<CellUpdateModeV1>,
) {
    let allowed = matches!(
        mode,
        Some(CellUpdateModeV1::OutcomeProposal)
            | Some(CellUpdateModeV1::OnlineConstrained)
            | Some(CellUpdateModeV1::BatchCandidate)
    );
    let fixture = Fixture::new();
    checked(fs::create_dir(fixture.0.join("candidates")));
    put_once(&fixture.0.join(PARENT), &bank_bytes());
    let mut owner = checked(open_typed(&fixture, definition.clone()));
    let mut model = RecordedModel::default();
    commit(
        &mut owner,
        &definition,
        encoder,
        &mut model,
        request("start", 10, 0),
    );
    let prior = checked(owner.snapshot(&scope("run1")))
        .checkpoint
        .unwrap_or_else(|| panic!("missing prior checkpoint"));
    commit(
        &mut owner,
        &definition,
        encoder,
        &mut model,
        request("calibrate", 23, 7),
    );
    let original = image(&fixture, &owner);
    let state = original.snapshot.checkpoint.as_ref()
        .unwrap_or_else(|| panic!("missing calibration checkpoint"));
    let signal = state.signals_q24().next().unwrap_or_else(|| panic!("signal"));
    assert_eq!(signal, 3_195_232);
    let data = Calibration {
        previous: prior.state_q30()[0],
        drive: model.features[1][0],
        before: signal,
        target: signal + DELTA_Q24,
    };
    assert_eq!(replay(&original.parent_bytes, &data), (state.state_q30()[0], signal));
    let mut unchanged = data.clone();
    unchanged.target = signal;
    for (round, (keep, edit)) in [("keep1", "edit1"), ("keep2", "edit2")].into_iter().enumerate() {
        for (name, calibration, edit_requested) in [
            (keep, &unchanged, false),
            (edit, &data, true),
        ] {
            let req = proposal(&definition, calibration, name);
            let mut learner = FileLearner {
                definition: &definition,
                calibration,
                fixture: &fixture,
                name,
                calls: Calls::default(),
            };
            let prior_files = artifacts(&fixture);
            let mut stale = req.clone();
            stale.source_frontier = d("different-frontier");
            assert!(sealed_entry(&owner, &mut learner, &stale).is_err());
            assert_eq!(learner.calls, Calls::default());
            assert_eq!(artifacts(&fixture), prior_files);

            let answer = sealed_entry(&owner, &mut learner, &req);
            if !allowed {
                assert_eq!(answer, Err(CellExecutionError::InvalidInput));
                assert_eq!(learner.calls, Calls::default());
                // Exercise the raw API separately for an unbound kernel. It reaches
                // our port. The port rejects the request before the editor starts.
                if mode.is_none() {
                    assert_eq!(
                        propose_cell_update(&definition, &owner, &mut learner, &req),
                        Err(CellExecutionError::InvalidInput)
                    );
                    assert_eq!(learner.calls.learner, 1);
                }
                assert_eq!(learner.propose(&req), Err(CellExecutionError::InvalidInput));
                assert_eq!(learner.calls.learner, if mode.is_none() { 2 } else { 1 });
                assert_eq!((learner.calls.editor, learner.calls.writes), (0, 0));
                assert!(artifacts(&fixture).is_empty());
            } else if !edit_requested {
                assert_eq!(answer, Ok(CellUpdateOutcomeV1::NoUpdate));
                assert_eq!((learner.calls.learner, learner.calls.editor, learner.calls.writes), (1, 0, 0));
                assert_eq!(artifacts(&fixture), prior_files);
            } else {
                let CellUpdateOutcomeV1::Candidate(candidate) = checked(answer) else {
                    panic!("editor returned no artifact")
                };
                assert_eq!((learner.calls.learner, learner.calls.editor, learner.calls.writes), (1, 1, 1));
                let child = checked(fs::read(learner.output()));
                verify_edit(&original.parent_bytes, &child, calibration);
                assert_eq!(candidate.candidate_artifact_digest, Digest32::of_bytes(&child));
                assert_ne!(candidate.candidate_artifact_digest, definition.bundle_digest);
                assert_eq!(candidate.proposal_id, req.proposal_id);
                assert_eq!(candidate.base_bundle_digest, definition.bundle_digest);
                assert_eq!(candidate.dataset_digest, req.dataset_digest);
                assert_eq!(candidate.credit_profile_digest, req.credit_profile_digest);
                assert_eq!(candidate.trainable_mask_digest, req.trainable_mask_digest);
                assert_eq!(candidate.changed_parameters, vec![id(PARAMETER)]);
                assert_eq!(candidate.candidate_generation, req.candidate_generation);
                assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(candidate.executed_steps, 1);
                assert!((1..=req.budget.maximum_elapsed_micros).contains(&candidate.elapsed_micros));
                assert!((1..=req.budget.maximum_working_bytes).contains(&candidate.peak_working_bytes));
                let files = artifacts(&fixture);
                assert_eq!(files.len(), round + 1);
                assert!(files.starts_with(&prior_files));
                assert!(files.iter().all(|(_, bytes)| *bytes == child));
            }
            assert_eq!(image(&fixture, &owner), original);
        }
        let saved = artifacts(&fixture);
        drop(owner);
        owner = checked(open_typed(&fixture, definition.clone()));
        assert_eq!(image(&fixture, &owner), original);
        assert_eq!(artifacts(&fixture), saved);
    }
    assert_eq!(artifacts(&fixture).len(), if allowed { 2 } else { 0 });
    assert_eq!((model.calls, model.reads), (2, 0));
}

fn run_case(index: usize, mode: CellUpdateModeV1) {
    let (family, role) = MAP[index];
    let base = base_with_bank();
    let (mut policy, metrics) = super::super::super::roles::describe(&base, role);
    policy.capability_profile.update_mode = mode;
    let definition = checked(base.bind_role(family, &scope("run1"), policy, metrics));
    assert_eq!(definition.native.family(), family);
    assert_eq!(definition.native.role().role, role);
    assert_eq!(definition.native.role().capability_profile.update_mode, mode);
    let encoder = EventEncoder(Cell::new(0));
    exercise(definition, &CellRoleEncoderV1(&encoder), Some(mode));
    assert_eq!(encoder.0.get(), 2);
}

#[test]
fn unsealed_external_edits_refused_before_and_after_reopen() {
    let encoder = EventEncoder(Cell::new(0));
    exercise(base_with_bank(), &encoder, None);
    assert_eq!(encoder.0.get(), 2);
}

macro_rules! test_binding {
    ($name:ident, $index:literal) => {
        mod $name {
            use super::CellUpdateModeV1;
            use super::run_case;

            #[test]
            fn inference_only() {
                run_case($index, CellUpdateModeV1::InferenceOnly);
            }

            #[test]
            fn outcome_proposal() {
                run_case($index, CellUpdateModeV1::OutcomeProposal);
            }

            #[test]
            fn online_constrained() {
                run_case($index, CellUpdateModeV1::OnlineConstrained);
            }

            #[test]
            fn batch_candidate() {
                run_case($index, CellUpdateModeV1::BatchCandidate);
            }
        }
    };
}

test_binding!(perception_representation, 0);
test_binding!(memory_memory_read, 1);
test_binding!(prediction_predictor, 2);
test_binding!(control_value, 3);
test_binding!(control_decision, 4);
test_binding!(control_planner, 5);
test_binding!(control_router, 6);
test_binding!(action_action_proposal, 7);
test_binding!(verification_evaluator, 8);
test_binding!(learning_plasticity, 9);
test_binding!(perception_communication, 10);
test_binding!(memory_communication, 11);
test_binding!(prediction_communication, 12);
test_binding!(control_communication, 13);
test_binding!(action_communication, 14);
test_binding!(verification_communication, 15);
test_binding!(learning_communication, 16);
