//! Pure retained-record binding and normal absolute-budget boundaries.
//! These fixtures do not authenticate records or grant owner admission.
use super::*;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn record() -> RunStartRecordV1 {
    crate::objective_runtime::test_run_start_record(
        "run.binding",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    )
}

#[test]
fn original_binding_includes_each_retained_identity_field() -> anyhow::Result<()> {
    let original = record();
    let expected = original_record_digest(&original);
    let other_id = StableId::new("other.identity")?;
    let other_digest = Digest32::of_bytes(b"other retained identity");
    let mut variants = Vec::new();
    macro_rules! change {
        ($field:ident $(.$part:ident)*, $value:expr) => {{
            let mut changed = original.clone();
            changed.$field$(.$part)* = $value;
            variants.push((stringify!($field$(.$part)*), changed));
        }};
    }
    change!(authentication.issuer_id, other_id.clone());
    change!(authentication.key_epoch, 2);
    change!(authentication.message_id, other_id.clone());
    change!(authentication.sequence, 2);
    change!(authentication.expires_at_ms, 9_999_998);
    change!(authentication.scope_digest, other_digest);
    change!(authentication.signed_body_digest, other_digest);
    change!(authentication.signature, [8; 64]);
    change!(admission.profile_id, other_id.clone());
    change!(admission.profile_revision, 2);
    change!(admission.profile_digest, other_digest);
    change!(admission.supplied_source_digest, other_digest);
    change!(admission.intent_digest, other_digest);
    change!(admission.admitted_source_digest, other_digest);
    change!(admission.observed_at_unix_micros, 1_000_001);
    change!(admission.deadline_unix_micros, 100_000_001);
    // AuthorityPosture exposes only DENY_ALL; its explicit flags are bound and
    // the shared runtime projection independently rejects any future grant.
    change!(disposition, RunStartObjectiveDispositionV1::ExplicitAbstain);
    change!(snapshot.run_id, other_id);
    change!(snapshot.objective_digest, other_digest);
    change!(snapshot.hard_constraint_digest, other_digest);
    change!(snapshot.preference_state_digest, other_digest);
    change!(snapshot.model_tuple_digest, other_digest);
    change!(snapshot.prompt_registry_digest, other_digest);
    change!(snapshot.artifact_set_digest, other_digest);
    change!(snapshot.authority_epoch, 8);
    change!(snapshot.generation, 4);
    change!(snapshot.fence_digest, other_digest);
    change!(runtime_body_digest, other_digest);
    change!(objective_semantic_bytes, b"other semantic body".to_vec());
    change!(objective_function_v1_digest, other_digest);
    change!(
        objective_function_v1_bytes,
        b"other registered protocol".to_vec()
    );
    assert_eq!(variants.len(), 31);
    for (field, changed) in variants {
        assert_ne!(original_record_digest(&changed), expected, "{field}");
    }
    Ok(())
}

#[test]
fn variable_record_fields_are_framed_and_decision_domain_is_distinct() -> anyhow::Result<()> {
    let mut left = record();
    left.authentication.issuer_id = StableId::new("ab")?;
    left.authentication.message_id = StableId::new("c")?;
    let mut right = left.clone();
    right.authentication.issuer_id = StableId::new("a")?;
    right.authentication.message_id = StableId::new("bc")?;
    assert_ne!(
        original_record_digest(&left),
        original_record_digest(&right)
    );
    let canonical = Digest32::of_bytes(b"original canonical configuration");
    let bound = agentd_intelligence_decision_snapshot_digest_v1(&left, canonical)?;
    assert_ne!(bound, canonical);
    assert_ne!(bound, original_record_digest(&left));
    assert_ne!(
        bound,
        agentd_intelligence_decision_snapshot_digest_v1(&right, canonical)?
    );
    assert_ne!(
        bound,
        agentd_intelligence_decision_snapshot_digest_v1(
            &left,
            Digest32::of_bytes(b"another canonical snapshot")
        )?
    );
    assert!(matches!(
        agentd_intelligence_decision_snapshot_digest_v1(&left, Digest32::ZERO),
        Err(Error::Run(AgentRunError::InvalidDigest(
            "canonical snapshot"
        )))
    ));
    Ok(())
}

#[test]
fn raw_microsecond_deadline_never_gains_the_runtime_rounding_interval() -> anyhow::Result<()> {
    let mut retained = record();
    retained.admission.observed_at_unix_micros = 1_000;
    retained.admission.deadline_unix_micros = 2_001;
    let bound = RunStartProvenance::from_record(&retained)?;
    assert_eq!(bound.runtime_snapshot().deadline_ms, 3);
    assert_eq!(
        bound.remaining_budget_at(/*now_micros*/ 2_000, /*requested_micros*/ 50_000)?,
        1
    );
    assert_eq!(
        bound.remaining_budget_at(/*now_micros*/ 1_500, /*requested_micros*/ 10)?,
        10
    );
    assert!(matches!(
        bound.require_live_at(/*now_micros*/ 2_001),
        Err(Error::TimedOut)
    ));
    assert!(matches!(
        bound.require_live_at(/*now_micros*/ 2_999),
        Err(Error::TimedOut)
    ));
    assert!(matches!(
        bound.require_live_at(/*now_micros*/ 999),
        Err(Error::Clock)
    ));
    assert!(matches!(
        bound.remaining_budget_at(/*now_micros*/ 1_500, /*requested_micros*/ 0),
        Err(Error::TimedOut)
    ));
    Ok(())
}

#[test]
fn earlier_authentication_expiry_caps_waits_without_rewriting_admission() -> anyhow::Result<()> {
    let mut retained = record();
    retained.admission.observed_at_unix_micros = 1_000;
    retained.admission.deadline_unix_micros = 10_001;
    retained.authentication.expires_at_ms = 4;
    let short = RunStartProvenance::from_record(&retained)?;
    assert_eq!(short.runtime_snapshot().deadline_ms, 11);
    assert_eq!(
        short.remaining_budget_at(/*now_micros*/ 3_999, /*requested_micros*/ 2_000)?,
        1
    );
    assert!(matches!(
        short.require_live_at(/*now_micros*/ 4_000),
        Err(Error::TimedOut)
    ));
    assert!(matches!(
        short.require_live_at(/*now_micros*/ 999),
        Err(Error::Clock)
    ));
    for expiry in [11, u64::MAX] {
        retained.authentication.expires_at_ms = expiry;
        let longer = RunStartProvenance::from_record(&retained)?;
        assert_eq!(longer.projection, short.projection);
        assert_ne!(longer.binding_digest(), short.binding_digest());
        assert_eq!(
            longer
                .remaining_budget_at(/*now_micros*/ 10_000, /*requested_micros*/ 2_000)?,
            1
        );
        assert!(matches!(
            longer.require_live_at(/*now_micros*/ 10_001),
            Err(Error::TimedOut)
        ));
    }
    Ok(())
}

#[test]
fn waiting_uses_the_same_original_budget_and_projection() -> anyhow::Result<()> {
    let mut retained = record();
    retained.admission.observed_at_unix_micros = 1_000;
    retained.admission.deadline_unix_micros = 11_000;
    let bound = RunStartProvenance::from_record(&retained)?;
    let before_wait =
        bound.remaining_budget_at(/*now_micros*/ 2_000, /*requested_micros*/ 50_000)?;
    let after_wait =
        bound.remaining_budget_at(/*now_micros*/ 10_500, /*requested_micros*/ 50_000)?;
    assert_eq!(before_wait, 9_000);
    assert_eq!(after_wait, 500);
    assert!(after_wait < before_wait);
    assert_eq!(
        bound.projection,
        crate::lane_b_runtime::revalidated_run_start_snapshot(&retained)
            .map_err(|error| anyhow::anyhow!("normal runtime projection: {error:?}"))?
    );
    assert_eq!(
        bound.runtime_snapshot().request_digest,
        retained.admission.admitted_source_digest.to_string()
    );
    assert_eq!(
        bound.runtime_snapshot().body_digest,
        retained.runtime_body_digest.to_string()
    );
    assert_eq!(
        bound.runtime_snapshot().artifact_set_digest,
        retained.snapshot.artifact_set_digest.to_string()
    );
    Ok(())
}

#[test]
fn bounded_original_record_keeps_the_existing_runtime_rejections() -> anyhow::Result<()> {
    let mut retained = record();
    retained.objective_semantic_bytes = vec![b's'; MAX_OBJECTIVE_BLOCK_BYTES];
    retained.objective_function_v1_bytes = vec![b'p'; MAX_OBJECTIVE_BLOCK_BYTES];
    assert!(RunStartProvenance::from_record(&retained).is_ok());
    retained.objective_semantic_bytes.push(b's');
    assert!(matches!(
        RunStartProvenance::from_record(&retained),
        Err(Error::Run(AgentRunError::InvalidRunStart(_)))
    ));
    retained = record();
    retained.objective_function_v1_bytes.clear();
    assert!(matches!(
        RunStartProvenance::from_record(&retained),
        Err(Error::Run(AgentRunError::InvalidRunStart(_)))
    ));
    retained = record();
    retained.disposition = RunStartObjectiveDispositionV1::ExplicitAbstain;
    assert!(matches!(
        RunStartProvenance::from_record(&retained),
        Err(Error::Run(AgentRunError::InvalidRunStart(_)))
    ));
    retained = record();
    retained.admission.deadline_unix_micros = u64::MAX;
    assert!(matches!(
        RunStartProvenance::from_record(&retained),
        Err(Error::Run(AgentRunError::ArithmeticOverflow))
    ));
    Ok(())
}
