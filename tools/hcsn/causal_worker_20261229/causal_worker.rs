//! Child of causal_registered. Offline journal roundtrip only, with no live worker.
use super::*;
use crate::cell_test_support::d;
use crate::{
    CellHistoricalCheckpointQueryV1, CellJournalPartitionV1, CellOwnerJournalV1,
    CellStepInputV1, CellUpdateBudgetV1, CellUpdateCandidateV1, CellUpdateOutcomeV1,
    CellUpdatePortV1, CellUpdateRequestV1, FileAnchorWitnessStore, JournalScope,
    canonical_cell_step_request_digest_v1, propose_cell_update,
};
use std::fs::{self, File, OpenOptions};
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};

type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, crate::SparseConfig>;
type Spec = CellJournalPartitionV1<crate::SparseConfig>;

struct Files(PathBuf);

impl Files {
    fn fresh() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let seq = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!("registered-cell-{}-{seq}", std::process::id()));
        checked(fs::create_dir(&root));
        Self(root)
    }

    fn file(&self, name: &str) -> File {
        checked(OpenOptions::new().read(true).write(true).create(true)
            .truncate(false).open(self.0.join(name)))
    }

    fn open(&self, spec: &Spec) -> Result<Journal, CellExecutionError> {
        let witness = checked(FileAnchorWitnessStore::open(
            self.file("anchor"),
            JournalScope { scope_digest: spec.scope.digest(), objective_digest: d("objective") },
            spec.definition.runtime.generation,
            64,
        ));
        Journal::open(self.file("journal"), witness, vec![spec.clone()], 64)
    }

    fn image(&self) -> (Vec<u8>, Vec<u8>) {
        (checked(fs::read(self.0.join("journal"))), checked(fs::read(self.0.join("anchor"))))
    }
}

impl Drop for Files {
    fn drop(&mut self) {
        for name in ["journal", "anchor"] {
            let _ = fs::remove_file(self.0.join(name));
        }
        let _ = fs::remove_dir(&self.0);
    }
}

fn partition(packet: &Packet, g: usize, frontier: Digest32) -> Spec {
    let mut def = definition();
    def.max_input_bytes = 288;
    def.native.width = 8;
    def.native.generation = checked(Generation::new(g as u64 + 1));
    def.native.model_digest = checked(packet.frames[2 * g].head.parse());
    def.runtime.generation = def.native.generation;
    def.runtime.calibration.generation = def.native.generation;
    def.runtime.native_config_digest = checked(def.native.digest());
    def.runtime.model_id = id("hcsn:projection");
    def.runtime.model_manifest_digest = checked(packet.manifest.parse());
    def.runtime.encoder_digest = checked(packet.encoder.parse());
    def.runtime.head_digest = def.native.model_digest;
    def.runtime.weights_digest = checked(packet.weights[g].parse());
    def.runtime.input_feature_dimension = 36;
    def.runtime.state_width = 8;
    def.bundle_digest = d(&format!(
        "hcsn.registered.bundle.v1:{}:{g}:{}:{}", packet.pin, packet.weights[g], packet.frames[2*g].head
    ));
    Spec {
        scope: input(&format!("registered:{}:{g}", packet.pin)).scope,
        definition: def,
        source_frontier: frontier,
        writer_epoch: 1,
    }
}

fn frame_input(spec: &Spec, t: usize, frame: &Frame, prior: &[i64;8]) -> (CellStepInputV1, Physical) {
    assert_eq!(frame.head, spec.definition.runtime.head_digest.to_string());
    let mut values = frame.scores.to_vec();
    values.extend_from_slice(prior);
    let encoder = Physical(values);
    let mut req = input(spec.scope.run_id.as_str());
    req.source_frontier = spec.source_frontier;
    req.operation_id = id(&format!("physical:{t}"));
    req.monotonic_micros = 10 + t as u64 * 10;
    req.observation = encoder.bytes();
    for c in &mut req.candidates {
        c.allowed = c.candidate_id == id("abstain");
    }
    (req, encoder)
}

fn forecast(frame: &Frame) -> [i64;8] {
    let mut next = [0_i64;8];
    for (out, &score) in next[..4].iter_mut().zip(&frame.scores[8..12]) {
        *out = 2 * score - (1 << 24);
    }
    next[4..].copy_from_slice(&frame.scores[4..8]);
    next
}

// The proposed artifact is an existing registered NPZ digest. Synthetic cost
// fields describe this test response only. No training, adoption or credit.
struct RegisteredEdit(Digest32);

impl CellUpdatePortV1 for RegisteredEdit {
    fn propose(&mut self, r: &CellUpdateRequestV1) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id: r.proposal_id.clone(),
            base_bundle_digest: r.base_bundle_digest,
            dataset_digest: r.dataset_digest,
            credit_profile_digest: r.credit_profile_digest,
            trainable_mask_digest: r.trainable_mask_digest,
            candidate_generation: r.candidate_generation,
            candidate_artifact_digest: self.0,
            changed_parameters: vec![id("hcsn.pred.row8")],
            executed_steps: 1,
            elapsed_micros: 1,
            peak_working_bytes: 256,
            authority: AuthorityPosture::DENY_ALL,
        })))
    }
}

fn propose_registered(spec: &Spec, owner: &Journal, packet: &Packet, facts: &[u8]) -> Digest32 {
    let parameter = id("hcsn.pred.row8");
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(parameter.as_str().as_bytes());
    let request = CellUpdateRequestV1 {
        proposal_id: id(&format!("registered:{}", packet.pin)),
        scope: spec.scope.clone(),
        base_bundle_digest: spec.definition.bundle_digest,
        source_frontier: spec.source_frontier,
        dataset_digest: Digest32::of_bytes(facts),
        dataset_bytes: facts.len() as u64,
        credit_profile_digest: d("fixture:no-independent-credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![parameter],
        from_generation: spec.definition.runtime.generation,
        candidate_generation: checked(Generation::new(2)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: facts.len() as u64,
            maximum_steps: 1,
            maximum_elapsed_micros: 1,
            maximum_working_bytes: 256,
        },
    };
    let mut learner = RegisteredEdit(checked(packet.weights[1].parse()));
    let mut stale = request.clone();
    stale.source_frontier = Digest32::ZERO;
    assert!(matches!(
        propose_cell_update(&spec.definition, owner, &mut learner, &stale),
        Err(CellExecutionError::StaleSource)
    ));
    let mut invalid = request.clone();
    invalid.trainable_parameters[0] = id("hcsn.act.row20");
    assert!(matches!(
        propose_cell_update(&spec.definition, owner, &mut learner, &invalid),
        Err(CellExecutionError::InvalidInput)
    ));
    let outcome = checked(propose_cell_update(&spec.definition, owner, &mut learner, &request));
    let CellUpdateOutcomeV1::Candidate(edit) = outcome else { panic!("no candidate") };
    assert_eq!(edit.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(edit.candidate_artifact_digest.to_string(), packet.weights[1]);
    assert_ne!(edit.candidate_artifact_digest, spec.definition.runtime.weights_digest);
    assert_eq!(edit.changed_parameters, request.trainable_parameters);
    let mut link = b"hcsn.registered.handoff.v1".to_vec();
    for digest in [edit.base_bundle_digest, edit.dataset_digest, edit.trainable_mask_digest,
                   edit.candidate_artifact_digest] {
        link.extend_from_slice(digest.as_array());
    }
    link.extend_from_slice(&edit.candidate_generation.get().to_be_bytes());
    Digest32::of_bytes(&link)
}

#[test]
fn registered_journal_handoff() {
    assert_eq!(Digest32::of_bytes(DATA).to_string(), PIN);
    let packets: [Packet; 4] = checked(serde_json::from_slice(DATA));
    let (mut commits, mut pending_reopens, mut replayed, mut proposals) = (0,0,0,0);
    for packet in packets {
        let mut boundary = [0_i64;8];
        let mut frontier = d("frontier");
        let stores = [Files::fresh(), Files::fresh()];
        for (g,files) in stores.iter().enumerate() {
            let spec = partition(&packet,g,frontier);
            let def = &spec.definition;
            let mut owner = checked(files.open(&spec));
            let mut queries = Vec::new();
            let mut prior = boundary;
            let mut checkpoint = Digest32::ZERO;
            for t in 2*g..2*g+2 {
                let frame = &packet.frames[t];
                let (req,encoder) = frame_input(&spec,t,frame,&prior);
                let now = req.monotonic_micros;
                let step = checked(enter_cell_step(def,&owner,&encoder,req.clone(),now));
                let CellStepEntryV1::Ready(prepared) = step else { panic!("early replay") };
                let mut port = Replay {
                    runtime: &def.runtime,
                    expected: &encoder,
                    saved: None,
                    lose_reply: t % 2 == 1,
                    reads: 0,
                };
                let mut clock = now;
                let result = infer_cell_with_clock(*prepared,&mut owner,&mut port,|| {
                    clock += 1;
                    clock
                });
                let inferred = if port.lose_reply {
                    assert!(matches!(result,Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))));
                    let pending = checked(owner.pending_inference(&req.scope));
                    assert!(pending.is_some());
                    let image = files.image();
                    drop(owner);
                    owner = checked(files.open(&spec));
                    assert_eq!(checked(owner.pending_inference(&req.scope)),pending);
                    assert_eq!(files.image(),image);
                    assert!(matches!(
                        enter_cell_step(def,&owner,&encoder,req.clone(),now+3),
                        Err(CellExecutionError::InferencePending)
                    ));
                    pending_reopens += 1;
                    checked(recover_cell_inference(def,&owner,&encoder,req.clone(),&mut port,now+3))
                } else {
                    checked(result)
                };
                assert_eq!(port.reads, if port.lose_reply {1} else {0});
                let Some(raw) = port.saved.as_ref() else { panic!("no saved response") };
                assert_eq!(raw.output_digest.to_string(),frame.feature);
                let proposal = checked(decide_cell(inferred,now+4));
                let receipt = checked(commit_cell_step(&mut owner,proposal,now+5));
                assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
                assert_eq!(receipt.selected_candidate,id("abstain"));
                assert_eq!(receipt.model_output_digest.to_string(),frame.model);
                assert_eq!(receipt.representation.prediction_q24.as_slice(),prior.as_slice());
                assert_eq!(receipt.checkpoint_before,checkpoint);
                assert_eq!(receipt.cost.queue_age_micros,4);
                checkpoint = receipt.checkpoint_after;
                let live = checked(owner.witnessed_checkpoint(
                    &req.scope,&req.operation_id,receipt.semantic_request_digest,
                ));
                assert_eq!(live.receipt,receipt);
                queries.push(CellHistoricalCheckpointQueryV1 {
                    commit_frame_anchor: live.shared_frame_anchor,
                    scope: req.scope,
                    operation_id: req.operation_id,
                    semantic_request_digest: receipt.semantic_request_digest,
                });
                prior = forecast(frame);
                commits += 1;
            }

            let before = files.image();
            let snapshot = checked(owner.snapshot(&spec.scope));
            drop(owner);
            // Changed NPZ identity cannot silently replace the current bundle.
            let mut wrong = spec.clone();
            wrong.definition.runtime.weights_digest = checked(packet.weights[1-g].parse());
            assert!(files.open(&wrong).is_err());
            let mut wrong_scope = spec.clone();
            wrong_scope.source_frontier = d("other-handoff");
            assert!(files.open(&wrong_scope).is_err());
            let mut owner = checked(files.open(&spec));
            assert_eq!(checked(owner.snapshot(&spec.scope)),snapshot);
            let history = checked(owner.witnessed_history(&queries));
            assert_eq!(history.checkpoints.len(),2);
            assert_eq!(history.observed_current_head,queries[1].commit_frame_anchor);
            let mut facts = Vec::new();
            facts.extend_from_slice(history.journal_header_digest.as_array());
            facts.extend_from_slice(history.observed_current_head.checkpoint_digest.as_array());
            // Rebuild the delayed prediction only after matching each original
            // witnessed request to the pinned input and replayed decision.
            for (i,entry) in history.checkpoints.iter().enumerate() {
                let t = 2*g+i;
                let frame = &packet.frames[t];
                let (req,encoder) = frame_input(&spec,t,frame,&boundary);
                let receipt = &entry.receipt;
                assert_eq!(entry.commit_frame_anchor,queries[i].commit_frame_anchor);
                assert_eq!(entry.partition_snapshot.source_frontier,frontier);
                assert_eq!(receipt.semantic_request_digest,
                           checked(canonical_cell_step_request_digest_v1(def,&req)));
                assert_eq!(receipt.model_output_digest.to_string(),frame.model);
                assert_eq!(receipt.representation.drive_q24.as_slice(),&frame.scores[..8]);
                assert_eq!(receipt.representation.prediction_q24.as_slice(),boundary.as_slice());
                let retry = checked(enter_cell_step(def,&owner,&encoder,req,80));
                let CellStepEntryV1::Replayed(old) = retry else { panic!("unexpected dispatch") };
                assert_eq!(old.as_ref(),receipt);
                for digest in [receipt.semantic_request_digest,receipt.model_output_digest,
                               receipt.checkpoint_after] {
                    facts.extend_from_slice(digest.as_array());
                }
                boundary = forecast(frame);
                replayed += 1;
            }
            assert_eq!(boundary,prior);
            assert_eq!(facts.len(),256);
            if g==0 {
                frontier = propose_registered(&spec,&owner,&packet,&facts);
                proposals += 1;
            }
            assert_eq!(checked(owner.snapshot(&spec.scope)),snapshot);
            assert_eq!(files.image(),before);
        }
    }
    assert_eq!((commits,pending_reopens,replayed,proposals),(16,8,16,4));
}
