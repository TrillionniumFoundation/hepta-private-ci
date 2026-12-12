use super::*;
use crate::CellActionHeadPortV1;
use crate::CellActionHeadRequestV1;
use crate::CellActionHeadSpecV1;
use crate::CellHeadError;
use crate::CellHeadV1;
use crate::CellScopeV1;
use crate::FrozenCellActionHeadV1;
use crate::SharedEncoderOutputV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

#[derive(Clone, Copy)]
enum Mode {
    Project,
    ErrorOnce(SharedEncoderDriverError),
}
struct Projection {
    calls: Arc<AtomicUsize>,
    mode: Mode,
}
impl SharedEncoderDriver for Projection {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if let Mode::ErrorOnce(error) = self.mode {
            self.mode = Mode::Project;
            return Err(error);
        }
        let values = r.input_features_q24[..2].to_vec();
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

fn cold_head(
    cell: &str,
    encoder: Digest32,
    generation: Generation,
    first_weight: i64,
) -> (Vec<u8>, CellActionHeadSpecV1) {
    let weights = vec![first_weight, 0, 0, Q, Q, Q, 0, 0];
    let bias = vec![0, 0, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &id(cell),
        generation,
        encoder,
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q / 4,
    );
    let head = CellHeadV1::new(
        id(cell),
        generation,
        encoder,
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        Q / 4,
    )
    .unwrap();
    let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&bytes),
        source_profile_digest: d("activation-source"),
        source_input_width: 5,
        candidate_ids: vec![id("edge-a"), id("edge-b")],
    };
    (bytes, spec)
}

struct Fixture {
    heads: Vec<(Vec<u8>, CellActionHeadSpecV1)>,
    source: CellActionHeadBatchSourceV1,
    calls: Arc<AtomicUsize>,
    encoder: Digest32,
    generation: Generation,
}
impl Fixture {
    fn new() -> Self {
        let encoder = d("two-coordinate-projection");
        let generation = Generation::new(/*value*/ 3).unwrap();
        Self {
            heads: vec![
                cold_head("decide-a", encoder, generation, Q),
                cold_head("decide-b", encoder, generation, Q),
            ],
            source: CellActionHeadBatchSourceV1 {
                scope: CellScopeV1 {
                    agent_id: id("agent"),
                    cell_id: id("observe"),
                    run_id: id("run"),
                    principal_digest: d("principal"),
                },
                source_frontier: d("frontier"),
                projection_recipe_digest: d("witnessed-source-projection"),
            },
            calls: Arc::new(AtomicUsize::new(0)),
            encoder,
            generation,
        }
    }
    fn entries(&self) -> Vec<CellActionHeadBatchEntryV1<'_>> {
        self.heads
            .iter()
            .map(|(bytes, spec)| CellActionHeadBatchEntryV1 {
                artifact_bytes: bytes,
                spec,
            })
            .collect()
    }
    fn owner(&self, mode: Mode) -> SharedEncoderOwnerV1<Projection> {
        SharedEncoderOwnerV1::new(
            self.encoder,
            self.generation,
            Projection {
                calls: self.calls.clone(),
                mode,
            },
        )
        .unwrap()
    }
    fn port(&self, mode: Mode) -> FrozenCellActionHeadBatchV1<Projection> {
        FrozenCellActionHeadBatchV1::from_bytes(
            &self.entries(),
            self.source.clone(),
            CellActionHeadBatchBudgetV1 {
                max_head_products: 16,
            },
            self.owner(mode),
        )
        .unwrap()
    }
    fn request(
        &self,
        port: &FrozenCellActionHeadBatchV1<Projection>,
    ) -> CellActionHeadBatchRequestV1 {
        let input_q24 = vec![Q, 2 * Q, 0, 0, 0];
        CellActionHeadBatchRequestV1 {
            request_id: id("admitted-group"),
            binding_digest: port.binding().binding_digest,
            source: self.source.clone(),
            source_evidence_digest: d("actual-source-receipt"),
            input_digest: canonical_shared_encoder_input_digest_v1(&input_q24),
            input_q24,
        }
    }
}

#[test]
fn one_real_forward_matches_separate_heads_and_retains_original_replay_cost() {
    let f = Fixture::new();
    let mut group = f.port(Mode::Project);
    let request = f.request(&group);
    let mut expected = Vec::new();
    for (bytes, spec) in &f.heads {
        let mut single =
            FrozenCellActionHeadV1::from_bytes(bytes, spec.clone(), f.owner(Mode::Project))
                .unwrap();
        let single_request = CellActionHeadRequestV1 {
            request_id: request.request_id.clone(),
            binding_digest: single.binding().binding_digest,
            source_cell_id: f.source.scope.cell_id.clone(),
            source_evidence_digest: request.source_evidence_digest,
            source_profile_digest: spec.source_profile_digest,
            input_digest: request.input_digest,
            input_q24: request.input_q24.clone(),
        };
        expected.push(single.execute(&single_request).outcome.unwrap());
    }
    assert_eq!(f.calls.load(Ordering::SeqCst), 2);
    let original = group.execute(&request);
    assert_eq!(f.calls.load(Ordering::SeqCst), 3);
    let results = original.outcome.as_ref().unwrap();
    assert_eq!(
        results
            .iter()
            .map(|r| r.outcome.as_ref().unwrap())
            .collect::<Vec<_>>(),
        expected.iter().collect::<Vec<_>>()
    );
    assert_eq!(
        (
            original.cost.encoder_owner_attempts,
            original.cost.head_attempts,
            original.cost.head_products_bound
        ),
        (1, 2, 16)
    );
    for (result, binding) in results.iter().zip(&group.binding().heads) {
        assert_eq!(
            (
                result.binding_digest,
                result.shared_work_digest,
                result.head_attempts,
                result.head_products_bound
            ),
            (
                binding.binding_digest,
                original.request_digest.unwrap(),
                1,
                8
            )
        );
    }
    assert_eq!(original.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(group.execute(&request), original);
    assert_eq!(f.calls.load(Ordering::SeqCst), 3);
    assert!(Arc::ptr_eq(
        &original.features.as_ref().unwrap().values_q24,
        &group
            .last_attempt()
            .unwrap()
            .features
            .as_ref()
            .unwrap()
            .values_q24
    ));
    let mut conflict = request.clone();
    conflict.input_q24[0] = 2 * Q;
    conflict.input_digest = canonical_shared_encoder_input_digest_v1(&conflict.input_q24);
    let refused = group.execute(&conflict);
    assert_eq!(refused.outcome, Err(CellActionHeadErrorV1::Request));
    assert_eq!(
        (
            refused.cost.encoder_owner_attempts,
            refused.cost.head_attempts
        ),
        (0, 0)
    );
    assert_eq!(group.last_attempt(), Some(&original));
    // Only the last key is retained: durable historical dedup belongs to host.
    let mut next = request.clone();
    next.request_id = id("next-admitted-group");
    assert!(group.execute(&next).outcome.is_ok());
    assert!(group.execute(&request).outcome.is_ok());
    assert_eq!(f.calls.load(Ordering::SeqCst), 5);
}

#[test]
fn whole_group_and_source_context_preflight_refuse_without_any_encoder_call() {
    for mutation in 0..6 {
        let mut f = Fixture::new();
        match mutation {
            0 => f.heads[1].1.source_profile_digest = d("other-source-profile"),
            1 => f.heads[1] = cold_head("decide-b", f.encoder, f.generation.next().unwrap(), Q),
            2 => f.heads[1].1.candidate_ids[1] = f.heads[1].1.candidate_ids[0].clone(),
            3 => f.heads[1] = cold_head("decide-a", f.encoder, f.generation, Q),
            4 => f.heads[1].0 = vec![0; MAX_CELL_HEAD_ARTIFACT_BYTES_V1 + 1],
            5 => f.heads[1] = cold_head("decide-b", d("other-encoder"), f.generation, Q),
            _ => unreachable!(),
        }
        assert!(
            FrozenCellActionHeadBatchV1::from_bytes(
                &f.entries(),
                f.source.clone(),
                CellActionHeadBatchBudgetV1 {
                    max_head_products: 16
                },
                f.owner(Mode::Project)
            )
            .is_err()
        );
        assert_eq!(f.calls.load(Ordering::SeqCst), 0);
    }
    let f = Fixture::new();
    assert!(
        FrozenCellActionHeadBatchV1::from_bytes(
            &f.entries(),
            f.source.clone(),
            CellActionHeadBatchBudgetV1 {
                max_head_products: 15
            },
            f.owner(Mode::Project)
        )
        .is_err()
    );
    let oversized = vec![0; MAX_CELL_HEAD_ARTIFACT_BYTES_V1];
    let entries = (0..5)
        .map(|_| CellActionHeadBatchEntryV1 {
            artifact_bytes: &oversized,
            spec: &f.heads[0].1,
        })
        .collect::<Vec<_>>();
    assert!(
        FrozenCellActionHeadBatchV1::from_bytes(
            &entries,
            f.source.clone(),
            CellActionHeadBatchBudgetV1 {
                max_head_products: 40
            },
            f.owner(Mode::Project)
        )
        .is_err()
    );
    let mut group = f.port(Mode::Project);
    let request = f.request(&group);
    for mutation in 0..5 {
        let mut wrong = request.clone();
        match mutation {
            0 => wrong.source.scope.run_id = id("other-run"),
            1 => wrong.source.scope.principal_digest = d("other-principal"),
            2 => wrong.source.source_frontier = d("other-frontier"),
            3 => wrong.source.projection_recipe_digest = d("other-projection"),
            4 => wrong.input_q24 = vec![0; 4097],
            _ => unreachable!(),
        }
        let refused = group.execute(&wrong);
        assert_eq!(refused.outcome, Err(CellActionHeadErrorV1::Request));
        assert_eq!(
            (
                refused.cost.encoder_owner_attempts,
                refused.cost.head_attempts
            ),
            (0, 0)
        );
        assert_eq!(group.last_attempt(), None);
    }
    for change in 0..3 {
        let mut other = Fixture::new();
        let mut budget = CellActionHeadBatchBudgetV1 {
            max_head_products: 16,
        };
        match change {
            0 => other.heads[1].1.candidate_ids.reverse(),
            1 => other.heads.reverse(),
            2 => budget.max_head_products = 17,
            _ => unreachable!(),
        }
        let mut port = FrozenCellActionHeadBatchV1::from_bytes(
            &other.entries(),
            other.source.clone(),
            budget,
            other.owner(Mode::Project),
        )
        .unwrap();
        assert_ne!(
            port.binding().binding_digest,
            group.binding().binding_digest
        );
        assert_eq!(
            port.execute(&request).outcome,
            Err(CellActionHeadErrorV1::Request)
        );
        assert_eq!(other.calls.load(Ordering::SeqCst), 0);
    }
    assert_eq!(f.calls.load(Ordering::SeqCst), 0);
}

#[test]
fn encoder_and_partial_head_failures_keep_the_actual_attempts_and_shared_cost() {
    for error in [
        SharedEncoderDriverError::Rejected,
        SharedEncoderDriverError::Unavailable,
    ] {
        let f = Fixture::new();
        let mut group = f.port(Mode::ErrorOnce(error));
        let request = f.request(&group);
        let failed = group.execute(&request);
        assert_eq!(
            failed.outcome,
            Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
                error
            )))
        );
        assert_eq!(
            (
                failed.cost.encoder_owner_attempts,
                failed.cost.head_attempts,
                failed.cost.head_products_bound
            ),
            (1, 0, 0)
        );
        assert_eq!(failed.features, None);
        assert_eq!(group.execute(&request), failed);
        assert_eq!(f.calls.load(Ordering::SeqCst), 1);
    }
    let mut f = Fixture::new();
    f.heads[0] = cold_head("decide-a", f.encoder, f.generation, 8 * Q);
    let mut group = f.port(Mode::Project);
    let mut request = f.request(&group);
    request.input_q24[0] = 2 * Q;
    request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_q24);
    let partial = group.execute(&request);
    let results = partial.outcome.as_ref().unwrap();
    assert_eq!(results[0].outcome, Err(CellHeadError::OutputRangeViolation));
    assert!(results[1].outcome.is_ok());
    assert_eq!(
        partial.features.as_ref().unwrap().values_q24.as_ref(),
        &[2 * Q, 2 * Q]
    );
    assert_eq!(
        (
            partial.cost.encoder_owner_attempts,
            partial.cost.head_attempts,
            partial.cost.head_products_bound
        ),
        (1, 2, 16)
    );
    assert_eq!(
        results
            .iter()
            .map(|r| (r.head_attempts, r.head_products_bound))
            .collect::<Vec<_>>(),
        vec![(1, 8), (1, 8)]
    );
    assert_eq!(group.execute(&request), partial);
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn indeterminate_dispatch_permanently_fences_the_live_shared_owner() {
    let f = Fixture::new();
    let mut group = f.port(Mode::ErrorOnce(SharedEncoderDriverError::Indeterminate));
    let request = f.request(&group);
    let unknown = group.execute(&request);
    assert_eq!(
        unknown.outcome,
        Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
            SharedEncoderDriverError::Indeterminate
        )))
    );
    assert_eq!(
        (
            unknown.cost.encoder_owner_attempts,
            unknown.cost.head_attempts
        ),
        (1, 0)
    );
    assert_eq!(group.execute(&request), unknown);
    let mut different = request.clone();
    different.request_id = id("different-admission");
    let fenced = group.execute(&different);
    assert_eq!(fenced.outcome, Err(CellActionHeadErrorV1::DispatchFenced));
    assert_eq!(
        (
            fenced.cost.encoder_owner_attempts,
            fenced.cost.head_attempts
        ),
        (0, 0)
    );
    assert_eq!(group.last_attempt(), Some(&unknown));
    assert_eq!(group.execute(&request), unknown);
    assert_eq!(f.calls.load(Ordering::SeqCst), 1);
}
