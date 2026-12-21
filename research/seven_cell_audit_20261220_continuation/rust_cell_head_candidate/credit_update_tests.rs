use crate::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
fn d(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn id(text: &str) -> StableId {
    StableId::new(text).unwrap()
}

pub(super) struct Fixture {
    payload: Vec<u8>,
    scope: CellScopeV1,
    contract: TemporalCreditContractV1,
    rows: Vec<ScalarCreditRowV1>,
}
impl Fixture {
    pub(super) fn new() -> Self {
        let head = crate::tests::source();
        let scope = CellScopeV1 {
            agent_id: id("agent"),
            cell_id: head.cell_id().clone(),
            run_id: id("run"),
            principal_digest: d("principal"),
        };
        let contract = TemporalCreditContractV1 {
            owner_scope_digest: scope.digest(),
            model_digest: head.head_digest(),
            generation: 7,
            cutoff_sequence: 2,
            maximum_feedback_lag: 4,
            decay_q24: Q,
            trust_region: PlasticityTrustRegionV1 {
                learning_rate_q24: Q / 4,
                maximum_group_delta_q24: Q,
                maximum_global_l1_q24: Q,
            },
        };
        Self {
            payload: encode_head_v1(&head).unwrap(),
            scope,
            contract,
            rows: vec![ScalarCreditRowV1 {
                action_id: id("action"),
                action_sequence: 1,
                available_sequence: 2,
                source_receipt_digest: d("source"),
                checkpoint_digest: d("checkpoint"),
                feedback_receipt_digest: d("feedback"),
                eligibility_q24: Q,
                modulator_q24: Q,
            }],
        }
    }
    pub(super) fn port(&self) -> ScalarCreditUpdatePortV1<'_> {
        ScalarCreditUpdatePortV1::new(ScalarCreditInputsV1 {
            source_payload: &self.payload,
            source_pin: Digest32::of_bytes(&self.payload),
            scope: &self.scope,
            base_bundle_digest: d("bundle"),
            source_frontier: d("frontier"),
            contract: self.contract,
            parameter: ActionWeightV1 {
                action: 0,
                feature: 0,
            },
            rows: &self.rows,
        })
        .unwrap()
    }
    pub(super) fn request(&self, port: &ScalarCreditUpdatePortV1<'_>) -> CellUpdateRequestV1 {
        let parameter = ActionWeightV1 {
            action: 0,
            feature: 0,
        };
        CellUpdateRequestV1 {
            proposal_id: id("proposal"),
            scope: self.scope.clone(),
            base_bundle_digest: d("bundle"),
            source_frontier: d("frontier"),
            dataset_digest: port.dataset_digest(),
            dataset_bytes: port.dataset_bytes(),
            credit_profile_digest: port.credit_profile_digest(),
            trainable_mask_digest: action_mask_digest_v1(&[parameter]).unwrap(),
            trainable_parameters: vec![parameter.parameter_id().unwrap()],
            from_generation: Generation::new(7).unwrap(),
            candidate_generation: Generation::new(8).unwrap(),
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: port.dataset_bytes(),
                maximum_steps: self.rows.len() as u64,
                maximum_elapsed_micros: 10_000_000,
                maximum_working_bytes: port.working_bytes_bound(),
            },
        }
    }
}

#[test]
fn actual_credit_update_reloads_and_changes_product_forward_once() {
    let f = Fixture::new();
    let mut port = f.port();
    let r = f.request(&port);
    let result = CellUpdatePortV1::propose(&mut port, &r).unwrap();
    let CellUpdateOutcomeV1::Candidate(meta) = &result else {
        panic!("candidate required")
    };
    let candidate = port.candidate().unwrap();
    let head = decode_head_v1(candidate.payload(), meta.candidate_artifact_digest).unwrap();
    let before = crate::tests::source();
    let old = before.evaluate(&crate::tests::batch(&before)).unwrap();
    let new = head.evaluate(&crate::tests::batch(&head)).unwrap();
    assert_eq!(
        (head.weights_q24()[0], new.action_logits_q24[0]),
        (5 * Q / 4, 9 * Q / 8)
    );
    assert_eq!(
        (new.value_q24, new.uncertainty_q24, new.abstain),
        (old.value_q24, old.uncertainty_q24, old.abstain)
    );
    assert_eq!(encode_head_v1(&before).unwrap(), f.payload);
    assert_eq!(
        (meta.executed_steps, meta.authority),
        (1, AuthorityPosture::DENY_ALL)
    );
    let attempt = port.attempt().unwrap().clone();
    assert_eq!(
        attempt.credit_receipt.as_ref().unwrap().group_deltas[0].delta_q24,
        Q / 4
    );
    assert_eq!(port.propose(&r).unwrap(), result);
    assert_eq!(port.attempt(), Some(&attempt));
    let mut changed = r;
    changed.budget.maximum_steps += 1;
    assert_eq!(
        port.propose(&changed),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(port.attempt().unwrap().credit_calls_attempted, 1);
}

#[test]
fn no_update_and_raw_credit_error_replay_the_original_attempt() {
    for future in [false, true] {
        let mut f = Fixture::new();
        f.rows[0].modulator_q24 = 0;
        if future {
            f.rows[0].available_sequence = 3;
        }
        let mut port = f.port();
        let r = f.request(&port);
        let result = port.propose(&r);
        assert_eq!(
            result,
            if future {
                Err(CellExecutionError::InvalidInput)
            } else {
                Ok(CellUpdateOutcomeV1::NoUpdate)
            }
        );
        let attempt = port.attempt().unwrap().clone();
        assert_eq!(
            attempt.credit_error,
            if future {
                Some(TemporalCreditError::FutureFeedback)
            } else {
                None
            }
        );
        assert!(port.candidate().is_none());
        assert_eq!(port.propose(&r), result);
        assert_eq!(port.attempt(), Some(&attempt));
        println!("SCALAR_CREDIT_ATTEMPT {attempt:?}");
    }
}

#[test]
fn all_request_bindings_and_budgets_are_checked_before_credit() {
    let f = Fixture::new();
    for which in 0..14 {
        let mut port = f.port();
        let mut r = f.request(&port);
        match which {
            0 => r.scope.run_id = id("other"),
            1 => r.base_bundle_digest = d("other"),
            2 => r.source_frontier = d("other"),
            3 => r.dataset_digest = d("other"),
            4 => r.dataset_bytes += 1,
            5 => r.credit_profile_digest = d("other"),
            6 => r.trainable_mask_digest = d("other"),
            7 => r.candidate_generation = Generation::new(9).unwrap(),
            8 => r.budget.maximum_dataset_bytes -= 1,
            9 => r.budget.maximum_steps = 0,
            10 => r.budget.maximum_working_bytes -= 1,
            11 => r.budget.maximum_elapsed_micros = 0,
            12 => r.trainable_parameters.clear(),
            13 => r.from_generation = Generation::new(6).unwrap(),
            _ => unreachable!(),
        }
        assert_eq!(port.propose(&r), Err(CellExecutionError::InvalidInput));
        assert!(port.attempt().is_none());
    }
}

#[test]
fn row_and_credit_changes_get_distinct_frozen_identities() {
    let f = Fixture::new();
    let original = f.port();
    let mut changed = Fixture::new();
    changed.rows[0].eligibility_q24 += 1;
    assert_ne!(original.dataset_digest(), changed.port().dataset_digest());
    changed.contract.decay_q24 -= 1;
    assert_ne!(
        original.credit_profile_digest(),
        changed.port().credit_profile_digest()
    );
}

#[test]
fn range_rejection_preserves_computed_credit_and_source_bytes() {
    let mut f = Fixture::new();
    let parameter = ActionWeightV1 {
        action: 0,
        feature: 0,
    };
    let HeadConstructionV1::Candidate(maximum) = construct_action_candidate_v1(
        &f.payload,
        Digest32::of_bytes(&f.payload),
        &[parameter],
        action_mask_digest_v1(&[parameter]).unwrap(),
        &[8 * Q],
    )
    .unwrap() else {
        panic!("candidate required")
    };
    f.payload = maximum.payload().to_vec();
    f.contract.model_digest = maximum.head().head_digest();
    f.contract.generation = 8;
    let mut port = f.port();
    let mut r = f.request(&port);
    r.from_generation = Generation::new(8).unwrap();
    r.candidate_generation = Generation::new(9).unwrap();
    assert_eq!(port.propose(&r), Err(CellExecutionError::InvalidInput));
    assert!(port.candidate().is_none());
    assert_eq!(
        port.attempt()
            .unwrap()
            .credit_receipt
            .as_ref()
            .unwrap()
            .group_deltas[0]
            .delta_q24,
        Q / 4
    );
    assert_eq!(
        port.attempt().unwrap().head_error,
        Some(HeadAdapterError::ParameterRange)
    );
    assert_eq!(
        decode_head_v1(&f.payload, Digest32::of_bytes(&f.payload))
            .unwrap()
            .weights_q24()[0],
        8 * Q
    );
}

#[test]
fn sixty_four_visible_pairs_use_real_projection_and_count_all_rows() {
    let mut f = Fixture::new();
    f.rows = (0..64)
        .map(|index| {
            let mut row = f.rows[0].clone();
            row.action_id = id(&format!("action-{index}"));
            row.feedback_receipt_digest = d(&format!("feedback-{index}"));
            row
        })
        .collect();
    let mut port = f.port();
    let r = f.request(&port);
    let CellUpdateOutcomeV1::Candidate(meta) = port.propose(&r).unwrap() else {
        panic!("candidate required")
    };
    let receipt = port.attempt().unwrap().credit_receipt.as_ref().unwrap();
    assert_eq!(
        (
            meta.executed_steps,
            receipt.matched_feedback_count,
            receipt.projection_count
        ),
        (64, 64, 1)
    );
    assert_eq!(port.candidate().unwrap().head().weights_q24()[0], 2 * Q);
}
