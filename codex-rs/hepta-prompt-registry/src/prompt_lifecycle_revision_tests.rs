use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::Error;
use crate::FactorSource;
use crate::Lifecycle;
use crate::LifecycleEventKind;
use crate::MutationDisposition;
use crate::PromptFactor;
use crate::PromptRealization;
use crate::PromptRegistry;
use crate::TestMust;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).must("valid stable id")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn factor() -> PromptFactor {
    PromptFactor {
        factor_id: id("factor:pure-revision"),
        proposer_id: id("proposer:pure-revision"),
        semantic_version: id("v1"),
        semantic_purpose: "preserve governed prompt decisions".to_owned(),
        authority_class: "registered_prompt_factor".to_owned(),
        eligible_objective_dimensions: vec![id("dimension:truth")],
        content_digest: digest("factor:pure-revision"),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    }
}

pub(super) fn admitted_fixture() -> PromptRegistry {
    let mut registry = PromptRegistry::new(64).must("registry");
    let factor = factor();
    registry.register_factor(factor.clone()).must("register");
    registry
        .admit_factor(
            &factor.factor_id,
            &id("reviewer:pure-revision"),
            digest("evidence"),
        )
        .must("admit");
    registry
        .register_realization(PromptRealization {
            realization_id: id("realization:pure-revision"),
            factor_id: factor.factor_id,
            model_digest: digest("model"),
            tokenizer_digest: digest("tokenizer"),
            content_digest: digest("content"),
            active: true,
        })
        .must("realization");
    registry
}

#[test]
fn governed_error_priority_preserves_every_registry_field() {
    // These overlapping failures are ordered by the frozen original methods.
    let cases = [
        (
            false,
            None,
            true,
            false,
            Error::EmptyDigest("retirement reason"),
        ),
        (
            false,
            None,
            false,
            false,
            Error::FactorNotFound("factor:pure-revision".to_owned()),
        ),
        (
            false,
            Some(Lifecycle::Draft),
            false,
            false,
            Error::InvalidTransition,
        ),
        (
            false,
            Some(Lifecycle::Retired),
            false,
            false,
            Error::InvalidTransition,
        ),
        (
            false,
            Some(Lifecycle::Revoked),
            false,
            false,
            Error::InvalidTransition,
        ),
        (
            false,
            Some(Lifecycle::Admitted),
            false,
            false,
            Error::RevisionOverflow,
        ),
        (
            true,
            None,
            true,
            true,
            Error::EmptyDigest("revocation reason"),
        ),
        (true, None, false, true, Error::InvalidTransition),
        (
            true,
            None,
            false,
            false,
            Error::FactorNotFound("factor:pure-revision".to_owned()),
        ),
        (
            true,
            Some(Lifecycle::Revoked),
            false,
            false,
            Error::InvalidTransition,
        ),
        (
            true,
            Some(Lifecycle::Admitted),
            false,
            false,
            Error::RevisionOverflow,
        ),
        (
            true,
            Some(Lifecycle::Retired),
            false,
            false,
            Error::RevisionOverflow,
        ),
        (
            true,
            Some(Lifecycle::Draft),
            false,
            false,
            Error::RevisionOverflow,
        ),
    ];
    for (revoke, state, zero_reason, zero_cutoff, expected) in cases {
        let mut registry = admitted_fixture();
        if let Some(state) = state {
            registry
                .factors
                .get_mut(&factor().factor_id)
                .must("factor")
                .lifecycle = state;
        } else {
            registry.factors.clear();
        }
        registry.revision = Revision::new(u64::MAX).must("maximum revision");
        let before = registry.clone();
        let reason = if zero_reason {
            Digest32::ZERO
        } else {
            digest("reason")
        };
        let actor = id("actor:pure-revision");
        let result = if revoke {
            registry.revoke_factor_governed(
                &factor().factor_id,
                &actor,
                reason,
                if zero_cutoff { 0 } else { 1 },
            )
        } else {
            registry.retire_factor_governed(&factor().factor_id, &actor, reason)
        };
        assert_eq!(result, Err(expected));
        assert_eq!(registry, before);
    }
}

#[test]
fn governed_success_updates_one_revision_and_preserves_event_semantics() {
    let mut registry = admitted_fixture();
    let factor_id = factor().factor_id;
    let actor = id("actor:pure-revision");
    let reason = digest("reason");
    let initial_revision = registry.revision.get();
    let initial_events = registry.lifecycle_events.len();
    let receipt = registry
        .retire_factor_governed(&factor_id, &actor, reason)
        .must("retire");
    assert_eq!(receipt.disposition, MutationDisposition::Transitioned);
    assert_eq!(receipt.revision.get(), initial_revision + 1);
    assert_eq!(registry.lifecycle_frontier, initial_revision + 1);
    assert_eq!(registry.revocation_frontier, 0);
    assert_eq!(registry.lifecycle_events.len(), initial_events + 1);
    assert_eq!(
        registry.factor(&factor_id).must("factor").lifecycle,
        Lifecycle::Retired
    );
    assert!(
        !registry
            .realization(&id("realization:pure-revision"))
            .must("realization")
            .active
    );
    let event = registry.lifecycle_events.last().must("retirement event");
    assert_eq!(event.kind, LifecycleEventKind::Retired);
    assert_eq!(event.from, Some(Lifecycle::Admitted));
    assert_eq!(event.to, Lifecycle::Retired);
    assert_eq!(event.actor_id, actor);
    assert_eq!(event.reason_digest, Some(reason));
    assert_eq!(event.cutoff_unix_ms, None);
    assert_eq!(event.evidence_digest, factor().content_digest);
    assert_eq!(event.event_digest, event.compute_digest());
    let before = registry.clone();
    assert_eq!(
        registry.retire_factor_governed(&factor_id, &actor, reason),
        Err(Error::InvalidTransition)
    );
    assert_eq!(registry, before);

    registry
        .revoke_factor_governed(&factor_id, &actor, reason, u64::MAX)
        .must("revoke retired");
    assert_eq!(registry.revision.get(), initial_revision + 2);
    assert_eq!(registry.lifecycle_frontier, initial_revision + 2);
    assert_eq!(registry.revocation_frontier, initial_revision + 2);
    let event = registry.lifecycle_events.last().must("revocation event");
    assert_eq!(event.kind, LifecycleEventKind::Revoked);
    assert_eq!(event.from, Some(Lifecycle::Retired));
    assert_eq!(event.to, Lifecycle::Revoked);
    assert_eq!(event.actor_id, actor);
    assert_eq!(event.reason_digest, Some(reason));
    assert_eq!(event.cutoff_unix_ms, Some(u64::MAX));
    assert_eq!(event.event_digest, event.compute_digest());
    let before = registry.clone();
    assert_eq!(
        registry.revoke_factor_governed(&factor_id, &actor, reason, 1),
        Err(Error::InvalidTransition)
    );
    assert_eq!(registry, before);
}

#[test]
fn exact_registration_replay_precedes_revision_overflow_and_failed_insert_is_atomic() {
    let mut registry = PromptRegistry::new(64).must("registry");
    let original = factor();
    registry.register_factor(original.clone()).must("register");
    registry.revision = Revision::new(u64::MAX).must("maximum revision");
    let before = registry.clone();
    assert_eq!(
        registry
            .register_factor(original.clone())
            .must("replay")
            .disposition,
        MutationDisposition::Unchanged
    );
    assert_eq!(registry, before);
    let mut conflicting = original.clone();
    conflicting.content_digest = digest("conflict");
    assert_eq!(
        registry.register_factor(conflicting),
        Err(Error::FactorConflict(original.factor_id.to_string()))
    );
    assert_eq!(registry, before);
    let mut new_factor = original;
    new_factor.factor_id = id("factor:new");
    assert_eq!(
        registry.register_factor(new_factor),
        Err(Error::RevisionOverflow)
    );
    assert_eq!(registry, before);
}
