//! Host adapter for a bounded native candidate. A second readback is mandatory here.
use crate::journal::{Journal, Kernel, Spec, spec};
use crate::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, CellUpdateModeV1};
use serde_json::Value;
use std::time::Instant;

fn diff(h: &CellHeadV1, raw: &[u8]) -> Vec<StableId> {
    assert_eq!(raw.len(), 8 * h.weights_q24().len());
    h.weights_q24()
        .iter()
        .zip(raw.chunks_exact(8))
        .enumerate()
        .filter(|(_, (a, b))| a.to_le_bytes() != *b)
        .map(|(j, _)| {
            id(&format!(
                "control.row{}.input{}",
                j / head::WIDTH,
                j % head::WIDTH
            ))
        })
        .collect()
}
fn mask(allowed: &[StableId]) -> Digest32 {
    let mut b = b"hepta.cell.trainable-mask.v1".to_vec();
    for v in allowed {
        let s = v.as_str().as_bytes();
        b.extend_from_slice(&(s.len() as u32).to_be_bytes());
        b.extend_from_slice(s);
    }
    hash(&b)
}
struct Learner<'a> {
    h: &'a CellHeadV1,
    next: &'a Control,
    fault: usize,
    calls: usize,
    out: Vec<u8>,
}
impl CellUpdatePortV1 for Learner<'_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.calls += 1;
        if self.fault == 4 {
            return Ok(CellUpdateOutcomeV1::NoUpdate);
        }
        let start = Instant::now();
        let (raw, mut ids, _) = head::edit(self.h, self.next);
        self.out = raw;
        let mut artifact = hash(&self.out);
        if self.fault == 1 {
            ids[0] = id("outside");
        }
        if self.fault == 2 {
            artifact = tag("not-the-generated-bytes");
        }
        if self.fault == 5 {
            // A different LSB outside the declared mask. Even a correct new hash is insufficient.
            self.out[8] ^= 1;
            artifact = hash(&self.out);
        }
        let value = CellUpdateCandidateV1 {
            proposal_id: r.proposal_id.clone(),
            base_bundle_digest: r.base_bundle_digest,
            dataset_digest: r.dataset_digest,
            credit_profile_digest: r.credit_profile_digest,
            trainable_mask_digest: r.trainable_mask_digest,
            candidate_generation: r.candidate_generation,
            candidate_artifact_digest: artifact,
            changed_parameters: ids,
            executed_steps: if self.fault == 3 { 2 } else { 1 },
            elapsed_micros: start.elapsed().as_micros() as u64,
            // Declared conservative local allowance, not observed process RSS.
            peak_working_bytes: 1 << 20,
            authority: AuthorityPosture::DENY_ALL,
        };
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(value)))
    }
}
fn independently_matches(
    h: &CellHeadV1,
    target: &Control,
    data: &[u8],
    p: &CellUpdateCandidateV1,
) -> bool {
    p.candidate_artifact_digest == hash(data)
        && data.len() == target.bytes.len()
        && p.changed_parameters == diff(h, data)
        && data == target.bytes
        && p.dataset_digest == hash(&target.raw)
        && p.candidate_generation.get() == h.generation().get() + 1
        && !p.authority.grants_any()
}
pub fn propose(
    owner: &Journal,
    s: &Spec,
    c: &Control,
    h: &CellHeadV1,
    next: &Control,
) -> (Vec<u8>, Value) {
    let before = owner.snapshot(&s.scope).unwrap();
    let d = &s.definition;
    let permitted = diff(h, &next.bytes);
    let r = CellUpdateRequestV1 {
        proposal_id: id(&format!("edit-{}", h.generation().get())),
        scope: s.scope.clone(),
        base_bundle_digest: d.bundle_digest,
        source_frontier: c.page,
        dataset_digest: hash(&next.raw),
        dataset_bytes: next.raw.len() as u64,
        credit_profile_digest: tag("control.coordinate.retention"),
        trainable_mask_digest: mask(&permitted),
        trainable_parameters: permitted.clone(),
        from_generation: h.generation(),
        candidate_generation: generation(h.generation().get() + 1),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 61,
            maximum_steps: 1,
            maximum_elapsed_micros: 2_000_000,
            maximum_working_bytes: 1 << 20,
        },
    };
    let mut l = Learner {
        h,
        next,
        fault: 0,
        calls: 0,
        out: vec![],
    };
    use CellExecutionError::{CommitConflict, IncompatibleBundle, InvalidInput, StaleSource};
    let mut x = r.clone();
    x.trainable_mask_digest = tag("unrelated");
    assert_eq!(propose_cell_update(d, owner, &mut l, &x), Err(InvalidInput));
    x = r.clone();
    x.candidate_generation = generation(h.generation().get() + 2);
    assert_eq!(
        propose_cell_update(d, owner, &mut l, &x),
        Err(IncompatibleBundle)
    );
    x = r.clone();
    x.source_frontier = next.page;
    assert_eq!(propose_cell_update(d, owner, &mut l, &x), Err(StaleSource));
    x = r.clone();
    x.base_bundle_digest = tag("unrelated");
    assert_eq!(
        propose_cell_update(d, owner, &mut l, &x),
        Err(IncompatibleBundle)
    );
    x = r.clone();
    x.dataset_bytes = 62;
    assert_eq!(propose_cell_update(d, owner, &mut l, &x), Err(InvalidInput));
    let closed = spec(c, h, CellUpdateModeV1::InferenceOnly);
    let mut o = CellPartitionOwnerV1::<Kernel>::new(1, 64).unwrap();
    o.admit(s.scope.clone(), &closed.definition, c.page, 1)
        .unwrap();
    assert_eq!(
        propose_cell_update(&closed.definition, &o, &mut l, &r),
        Err(InvalidInput)
    );
    assert_eq!(l.calls, 0);
    let before_reset = o.snapshot(&s.scope).unwrap();
    o.reset_at_frontier(&s.scope, next.page, 2).unwrap();
    assert_eq!(
        o.snapshot(&s.scope).unwrap().definition_digest,
        before_reset.definition_digest
    );
    let new = next.make(r.candidate_generation.get(), &next.bytes);
    let ns = spec(next, &new, CellUpdateModeV1::OutcomeProposal);
    assert_eq!(
        o.admit(s.scope.clone(), &ns.definition, next.page, 3),
        Err(CommitConflict)
    );
    assert!(new.evaluate(&head::batch(h, &[0; head::WIDTH])).is_err());
    let contract = HeadLearningContractV1 {
        encoder_digest: head::enc(),
        feature_schema_digest: tag("jrc1"),
        normalization_digest: d.runtime.normalization_digest,
        target_units_digest: tag("loss-in-ppm"),
        objective_digest: tag("objective"),
        prior_digest: tag("no-trained-prior"),
        generation: h.generation(),
        feature_width: head::WIDTH,
        action_ids: vec![id("loss")],
    };
    contract.require_head(h).unwrap();
    assert_eq!(
        contract.require_head(&new),
        Err(HeadLearningErrorV1::HeadMismatch)
    );
    let mut relabel = contract.clone();
    relabel.action_ids = vec![id("other")];
    assert_ne!(contract.digest().unwrap(), relabel.digest().unwrap());
    relabel.require_head(h).unwrap();
    let mut altered = h.weights_q24().to_vec();
    altered[0] += 1;
    assert!(
        CellHeadV1::new(
            h.cell_id().clone(),
            h.generation(),
            head::enc(),
            h.head_digest(),
            head::WIDTH,
            1,
            altered,
            h.bias_q24().to_vec(),
            0
        )
        .is_err()
    );
    for fault in [1, 3] {
        l.fault = fault;
        assert_eq!(propose_cell_update(d, owner, &mut l, &r), Err(InvalidInput));
    }
    for fault in [2, 5] {
        l.fault = fault;
        let CellUpdateOutcomeV1::Candidate(p) = propose_cell_update(d, owner, &mut l, &r).unwrap()
        else {
            panic!()
        };
        assert!(!independently_matches(h, next, &l.out, &p));
        if fault == 5 {
            assert_eq!(p.candidate_artifact_digest, hash(&l.out));
            assert_ne!(diff(h, &l.out), permitted);
        }
    }
    l.fault = 4;
    assert_eq!(
        propose_cell_update(d, owner, &mut l, &r).unwrap(),
        CellUpdateOutcomeV1::NoUpdate
    );
    l.fault = 0;
    let CellUpdateOutcomeV1::Candidate(p) = propose_cell_update(d, owner, &mut l, &r).unwrap()
    else {
        panic!()
    };
    assert!(independently_matches(h, next, &l.out, &p));
    assert_eq!(owner.snapshot(&s.scope).unwrap(), before);
    let summary = json!({"from":h.generation().get(),"to":p.candidate_generation.get(),"masked":permitted.len(),
   "artifact":p.candidate_artifact_digest.to_string(),"owner_unchanged":true,"learner_calls":l.calls,
   "native_prechecks":6,"native_candidate_rejections":2,"bad_artifact_native_accepted":2,
   "bad_artifact_host_rejected":2,"no_update":true,"same_scope_readmit_after_reset":"CommitConflict",
   "contract_wrong_generation_rejected":true,"contract_relabel_shape_only_accepts":true,"wrong_generation_features_rejected":true,"weight_lsb_rejected_by_head":true,"authority":false});
    (l.out, summary)
}
