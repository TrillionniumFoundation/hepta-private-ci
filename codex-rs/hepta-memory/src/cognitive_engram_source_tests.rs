use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::CognitiveRecoveryRequirement;
use crate::ForgetMemoryDraft;
use crate::KgEntityFactDraft;
use crate::KgRelationFactDraft;
use crate::MemoryLifecycleState;
use crate::MemoryVerification;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

fn revision(content: &str) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content: content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 100,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    }
}

fn facts(target: &str) -> KgFactSetDraft {
    KgFactSetDraft {
        entities: ["cause", "effect"]
            .into_iter()
            .map(|key| KgEntityFactDraft {
                key: key.to_string(),
                entity_type: "concept".to_string(),
                label: key.to_string(),
            })
            .collect(),
        relations: vec![KgRelationFactDraft {
            key: "edge".to_string(),
            from_entity_key: "cause".to_string(),
            to_entity_key: target.to_string(),
            relation: "causes".to_string(),
        }],
    }
}

// External components are test fixtures. The production source supplies only
// the five actual Memory/KG components and never these external constants.
fn vector(cut: &DurableCognitiveSnapshot) -> LaneCGenerationVectorV1 {
    let external = Digest32::of_bytes(b"test external authority only");
    LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("test:engram").expect("purpose"),
        memory_ledger_frontier: cut.frontiers().memory,
        source_ledger_frontier: cut.frontiers().source,
        tombstone_frontier: cut.frontiers().tombstone,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1).expect("external generation"),
        prompt_registry_revision: Revision::new(/*value*/ 1).expect("external revision"),
        retrieval_profile_digest: external,
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    }
}

struct RecoveryVerifier;

impl crate::ProductionAuthorityVerifier for RecoveryVerifier {
    fn verify(
        &self,
        authority: &crate::ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        if &authority.agent_id == expected_agent {
            Ok(())
        } else {
            Err("wrong test owner".to_string())
        }
    }
}

#[tokio::test]
async fn owner_engram_publish_cas_revoke_and_exact_recovery() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 201);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    assert!(matches!(
        store
            .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("empty actual cut");
    let first = store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Remember {
                source: &source(scope.clone(), "first", "real owner fact"),
                draft: &MemoryDraft {
                    stable_key: "engram".to_string(),
                    revision: revision("real owner fact"),
                },
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("atomic source publication");
    let current = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("reread actual current");
    assert_eq!(current, first.source);
    let graph = current
        .bind_context(
            vector(current.cut()),
            /*acquired_at_unix_ms*/ 100_000,
            /*lease_expires_unix_ms*/ 101_000,
        )
        .expect("bound graph");
    assert_eq!(graph.nodes.len(), 2);
    assert_eq!(graph.synapses.len(), 1);
    assert_eq!(graph.synapses[0].relation, SynapseRelationV1::Causal);
    assert!(graph.nodes.iter().all(|node| node.support
        == vec![EngramSupportV1 {
            record_id:
                StableId::new(first.write.memory.id.memory_id.as_str()).expect("real memory id"),
            record_revision: Revision::new(first.write.memory.id.revision).expect("real revision"),
        }]));
    let anchor = store.recovery_anchor().await.expect("before stale CAS");
    let stale = store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Correct {
                memory_id: &first.write.memory.id.memory_id,
                expected_revision: first.write.memory.id.revision,
                source: &source(scope.clone(), "stale", "rejected fact"),
                draft: &revision("rejected fact"),
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await;
    assert!(matches!(stale, Err(CognitiveStoreError::Conflict(_))));
    assert_eq!(
        store.recovery_anchor().await.expect("after stale CAS"),
        anchor
    );
    let second = store
        .publish_engram_source(
            &access,
            current.cut(),
            CognitiveEngramMutationV1::Correct {
                memory_id: &first.write.memory.id.memory_id,
                expected_revision: first.write.memory.id.revision,
                source: &source(scope.clone(), "second", "corrected owner fact"),
                draft: &revision("corrected owner fact"),
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("CAS correction");
    assert_eq!(second.source.generation(), first.source.generation() + 1);
    assert!(matches!(
        store
            .revalidate_current_engram_source(
                &access, &scope, &current, /*now_unix_seconds*/ 100
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    store
        .forget_with_kg(
            &access,
            &second.write.memory.id.memory_id,
            second.write.memory.id.revision,
            &source(scope.clone(), "withdraw", "withdraw the source"),
            &ForgetMemoryDraft {
                scope: scope.clone(),
                reason: "withdraw the source".to_string(),
                valid_from_unix_seconds: 100,
                citations: Vec::new(),
            },
        )
        .await
        .expect("original revocation commits");
    let revoked = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("new empty generation");
    assert!(revoked.graph.nodes.is_empty() && revoked.graph.synapses.is_empty());
    assert!(matches!(
        store
            .revalidate_current_engram_source(
                &access,
                &scope,
                &second.source,
                /*now_unix_seconds*/ 100
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let retained = store
        .recovery_anchor()
        .await
        .expect("independently retained current witness");
    store.close().await;
    let authority = crate::ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"test recovery grant"),
        /*authority_epoch*/ 7,
        /*owner_epoch*/ 11,
        /*lease_expires_at_unix_seconds*/ u64::MAX,
        crate::ProductionAuthorityToken::from_verified_bytes(b"test recovery fence".to_vec())
            .expect("test token"),
    )
    .expect("test authority");
    let recovered = CognitiveStore::open_with_recovery(
        &layout(&temp, &owner),
        CognitiveRecoveryRequirement::ExactCurrentCut(&retained),
        &authority,
        &RecoveryVerifier,
    )
    .await
    .expect("actual owner recovery");
    assert_eq!(
        recovered
            .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .expect("current after restart"),
        revoked
    );
    assert!(matches!(
        recovered
            .revalidate_current_engram_source(
                &access, &scope, &current, /*now_unix_seconds*/ 100
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    recovered.close().await;
}

#[tokio::test]
async fn owner_engram_failure_rolls_back_explicit_publish_but_never_blocks_forget() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 202);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("cut");
    let anchor = store.recovery_anchor().await.expect("anchor");
    let draft = MemoryDraft {
        stable_key: "self-relation".to_string(),
        revision: revision("real self relation"),
    };
    let observation = source(scope.clone(), "self-source", "real self relation");
    let self_relation = facts("cause");
    assert!(matches!(
        store
            .publish_engram_source(
                &access,
                &cut,
                CognitiveEngramMutationV1::Remember {
                    source: &observation,
                    draft: &draft,
                    facts: &self_relation,
                },
                /*now_unix_seconds*/ 100
            )
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    assert_eq!(
        store.recovery_anchor().await.expect("atomic rollback"),
        anchor
    );
    // The existing KG contract permits self relations; Engram does not. This
    // projection incompatibility must never change the original writer API.
    let original = store
        .remember_with_kg(&access, &observation, &draft, &self_relation)
        .await
        .expect("original Memory semantics");
    assert!(matches!(
        store
            .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    let withdrawn = store
        .forget_with_kg(
            &access,
            &original.memory.id.memory_id,
            original.memory.id.revision,
            &source(
                scope.clone(),
                "forget-self",
                "withdraw invalid Engram source",
            ),
            &ForgetMemoryDraft {
                scope: scope.clone(),
                reason: "withdraw invalid Engram source".to_string(),
                valid_from_unix_seconds: 100,
                citations: Vec::new(),
            },
        )
        .await
        .expect("revocation bypasses all Engram conversion");
    let current = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("withdrawn source");
    assert_eq!(current.generation(), withdrawn.projection.generation.get());
    assert!(current.graph.nodes.is_empty() && current.graph.synapses.is_empty());
    store.close().await;
}

#[tokio::test]
async fn owner_engram_same_cut_cas_race_has_one_committed_writer() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 203);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("cut");
    let first_source = source(scope.clone(), "race-first", "first fact");
    let second_source = source(scope.clone(), "race-second", "second fact");
    let first_draft = MemoryDraft {
        stable_key: "first".to_string(),
        revision: revision("first fact"),
    };
    let second_draft = MemoryDraft {
        stable_key: "second".to_string(),
        revision: revision("second fact"),
    };
    let facts = facts("effect");
    let (left, right) = tokio::join!(
        store.publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &first_source,
                draft: &first_draft,
                facts: &facts
            },
            /*now_unix_seconds*/ 100
        ),
        store.publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &second_source,
                draft: &second_draft,
                facts: &facts
            },
            /*now_unix_seconds*/ 100
        ),
    );
    let (committed, rejected) = match (left, right) {
        (Ok(committed), Err(rejected)) | (Err(rejected), Ok(committed)) => (committed, rejected),
        result => panic!("exactly one owner CAS must commit: {result:?}"),
    };
    assert!(matches!(rejected, CognitiveStoreError::Conflict(_)));
    assert_eq!(
        store
            .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .expect("committed current"),
        committed.source
    );
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
        .fetch_one(&store.pool)
        .await
        .expect("actual source rows");
    assert_eq!(rows, 1);
    store.close().await;
}

#[tokio::test]
async fn owner_engram_expiry_and_external_vector_mismatch_fail_closed() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 204);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("cut");
    let mut timed = revision("expiring fact");
    timed.valid_to_unix_seconds = Some(101);
    let published = store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Remember {
                source: &source(scope.clone(), "timed", "expiring fact"),
                draft: &MemoryDraft {
                    stable_key: "timed".to_string(),
                    revision: timed,
                },
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("published");
    let mut stale_vector = vector(published.source.cut());
    stale_vector.source_ledger_frontier += 1;
    assert!(matches!(
        published.source.bind_context(
            stale_vector,
            /*acquired_at_unix_ms*/ 100_000,
            /*lease_expires_unix_ms*/ 101_000
        ),
        Err(CognitiveStoreError::Conflict(_))
    ));
    assert!(matches!(
        store
            .revalidate_current_engram_source(
                &access,
                &scope,
                &published.source,
                /*now_unix_seconds*/ 101
            )
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let expired = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 101)
        .await
        .expect("actual expiry view");
    assert_eq!(expired.generation(), published.source.generation());
    assert!(expired.graph.nodes.is_empty() && expired.graph.synapses.is_empty());
    store.close().await;
}

#[tokio::test]
async fn owner_engram_clock_rollback_rejects_unchanged_source() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 205);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("cut");
    let mut original_revision = revision("clock-stable fact");
    original_revision.valid_from_unix_seconds = 0;
    let publication = store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Remember {
                source: &source(scope.clone(), "clock-first", "clock-stable fact"),
                draft: &MemoryDraft {
                    stable_key: "clock-first".to_string(),
                    revision: original_revision.clone(),
                },
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("actual source observed at 100");
    let earlier = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 99)
        .await
        .expect("unchanged graph at 99");
    assert_eq!(earlier.source_digest(), publication.source.source_digest());
    let anchor = store
        .recovery_anchor()
        .await
        .expect("before regressed calls");
    let revalidation = store
        .revalidate_current_engram_source(
            &access,
            &scope,
            &publication.source,
            /*now_unix_seconds*/ 99,
        )
        .await;
    let second_publication = store
        .publish_engram_source(
            &access,
            publication.source.cut(),
            CognitiveEngramMutationV1::Remember {
                source: &source(scope.clone(), "clock-second", "clock-stable fact"),
                draft: &MemoryDraft {
                    stable_key: "clock-second".to_string(),
                    revision: original_revision,
                },
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 99,
        )
        .await;
    assert!(
        matches!(&revalidation, Err(CognitiveStoreError::Invalid(message)) if message == "snapshot clock regressed")
            && matches!(&second_publication, Err(CognitiveStoreError::Invalid(message)) if message == "snapshot clock regressed"),
        "clock rollback unexpectedly accepted: revalidation={revalidation:?}; publication={second_publication:?}",
    );
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .expect("after regressed calls"),
        anchor
    );
    assert_eq!(
        store
            .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 100)
            .await
            .expect("original current retained"),
        publication.source
    );
    store.close().await;
}

// Exercise the real owner query and the unchanged product recall policy. The
// external eleven CURRENT fields in `vector` remain explicit test fixtures.
fn projection_context(
    current: &CurrentCognitiveEngramSourceV1,
    policy: codex_hepta_memory_retrieval::RetrievalPolicyV1,
) -> crate::RetrievalExecutionContextV1 {
    let mut generation_vector = vector(current.cut());
    generation_vector.retrieval_profile_digest = policy.digest();
    let engram_snapshot = current
        .bind_context(
            generation_vector.clone(),
            /*acquired_at_unix_ms*/ 200_000,
            /*lease_expires_unix_ms*/ 201_000,
        )
        .expect("actual owner graph bound to the retrieval policy");
    crate::RetrievalExecutionContextV1 {
        generation_vector,
        objective_digest: Digest32::of_bytes(b"retrieve the observed cause"),
        approved_context_digest: current.cut().snapshot().snapshot_digest,
        cue_profile_digest: crate::sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot,
        dynamics_policy: codex_hepta_memory_retrieval::EngramDynamicsPolicyV1::product_default()
            .expect("unchanged product dynamics"),
    }
}

fn execute_projection_observation(
    observation: &crate::RetrievalObservation,
    current: &CurrentCognitiveEngramSourceV1,
    context: &crate::RetrievalExecutionContextV1,
) -> crate::OwnerRetrievalExecutionV1 {
    crate::execute_owner_observation(
        observation,
        current.cut(),
        context,
        observation
            .batch()
            .query_sha256
            .as_str()
            .parse()
            .expect("actual owner query digest"),
        /*acquired_at_unix_ms*/ 200_000,
        /*lease_expires_unix_ms*/ 201_000,
    )
    .expect("actual owner observation through original recall")
}

#[tokio::test]
async fn owner_engram_projection_reaches_actual_query_and_revocation() {
    use codex_hepta_memory_retrieval::RecallAbstentionReasonV1;
    use codex_hepta_memory_retrieval::RecallDispositionV1;

    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 208);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("actual empty cut");
    let published = store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Remember {
                source: &source(
                    scope.clone(),
                    "cause",
                    "A cause produces an observed effect.",
                ),
                draft: &MemoryDraft {
                    stable_key: "cause".to_string(),
                    revision: revision("A cause produces an observed effect."),
                },
                facts: &facts("effect"),
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("actual owner publication");
    let anchor = store.recovery_anchor().await.expect("published anchor");
    let current = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("actual current source");
    let observation = store
        .observe_memory_retrieval(&access, &crate::RetrievalRequest::new("cause", 200))
        .await
        .expect("actual owner query");
    assert_eq!(observation.candidates().len(), 1);
    let context = projection_context(
        &current,
        crate::sqlite_owner_retrieval_policy_v1().expect("unchanged product retrieval policy"),
    );
    let recalled = execute_projection_observation(&observation, &current, &context);
    assert_eq!(
        recalled.recall.packet.disposition,
        RecallDispositionV1::Recalled
    );
    let selected = &recalled.recall.packet.selections;
    assert_eq!(selected.len(), 1);
    assert_eq!(
        selected[0].record_id.as_str(),
        published.write.memory.id.memory_id.as_str()
    );
    assert_eq!(
        selected[0].record_revision.get(),
        published.write.memory.id.revision
    );
    assert!(selected[0].weighted_score > FixedQ32::ZERO);
    let engram = recalled
        .recall
        .packet
        .engram
        .as_ref()
        .expect("actual settling receipt");
    assert!(!engram.active_nodes.is_empty());
    assert!(
        engram
            .active_nodes
            .iter()
            .all(|node| node.activation > FixedQ32::ZERO)
    );
    assert!(engram.activation_paths.iter().any(|path| {
        path.relation == SynapseRelationV1::Causal && path.contribution > FixedQ32::ZERO
    }));
    assert_eq!(engram.selected_support.len(), 1);

    // A zero projection threshold cannot bypass the independent score gate.
    // Seven one-eighth channel weights have total score strictly below one.
    let mut strict_policy = crate::sqlite_owner_retrieval_policy_v1().expect("policy");
    strict_policy.minimum_total_score = FixedQ32::ONE;
    let strict_context = projection_context(&current, strict_policy);
    let rejected = execute_projection_observation(&observation, &current, &strict_context);
    assert_eq!(
        rejected.recall.packet.disposition,
        RecallDispositionV1::Abstained(RecallAbstentionReasonV1::ScoreBelowFloor)
    );
    assert!(rejected.recall.packet.selections.is_empty());
    assert!(
        rejected
            .recall
            .packet
            .engram
            .as_ref()
            .expect("receipt")
            .active_nodes
            .is_empty()
    );
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .expect("after read-only recall"),
        anchor
    );

    store
        .forget_with_kg(
            &access,
            &published.write.memory.id.memory_id,
            published.write.memory.id.revision,
            &source(scope.clone(), "withdraw-cause", "withdraw the cause"),
            &ForgetMemoryDraft {
                scope: scope.clone(),
                reason: "withdraw the cause".to_string(),
                valid_from_unix_seconds: 200,
                citations: Vec::new(),
            },
        )
        .await
        .expect("original owner revocation");
    assert!(matches!(
        store
            .revalidate_current_engram_source(&access, &scope, &current, 200)
            .await,
        Err(CognitiveStoreError::Conflict(_))
    ));
    let revoked = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("actual revoked source");
    let after = store
        .observe_memory_retrieval(&access, &crate::RetrievalRequest::new("cause", 200))
        .await
        .expect("actual post-revocation query");
    assert!(after.candidates().is_empty());
    let revoked_context = projection_context(
        &revoked,
        crate::sqlite_owner_retrieval_policy_v1().expect("original policy"),
    );
    let empty = execute_projection_observation(&after, &revoked, &revoked_context);
    assert_eq!(
        empty.recall.packet.disposition,
        RecallDispositionV1::Abstained(RecallAbstentionReasonV1::NoCandidate)
    );
    assert!(empty.recall.packet.selections.is_empty());
    assert!(
        empty
            .recall
            .packet
            .engram
            .as_ref()
            .expect("receipt")
            .active_nodes
            .is_empty()
    );
}

#[tokio::test]
async fn owner_engram_projection_retains_actual_contradiction_abstention() {
    use codex_hepta_memory_retrieval::RecallAbstentionReasonV1;
    use codex_hepta_memory_retrieval::RecallDispositionV1;

    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 209);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let before = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 100)
        .await
        .expect("actual empty cut");
    let mut contradictory = facts("effect");
    contradictory.relations[0].relation = "contradicts".to_string();
    // The original engine reports a graph contradiction only while both
    // endpoints remain active. A lone unit negative edge suppresses its target;
    // simultaneous support and opposition keep both propositions in conflict.
    contradictory.relations.push(KgRelationFactDraft {
        key: "support".to_string(),
        from_entity_key: "cause".to_string(),
        to_entity_key: "effect".to_string(),
        relation: "supports".to_string(),
    });
    store
        .publish_engram_source(
            &access,
            &before,
            CognitiveEngramMutationV1::Remember {
                source: &source(
                    scope.clone(),
                    "cause",
                    "The cause has both supporting and contradicting evidence for the effect.",
                ),
                draft: &MemoryDraft {
                    stable_key: "contradictory-cause".to_string(),
                    revision: revision(
                        "The cause has both supporting and contradicting evidence for the effect.",
                    ),
                },
                facts: &contradictory,
            },
            /*now_unix_seconds*/ 100,
        )
        .await
        .expect("actual contradictory source");
    let anchor = store.recovery_anchor().await.expect("published anchor");
    let current = store
        .read_current_engram_source(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("actual current source");
    let observation = store
        .observe_memory_retrieval(&access, &crate::RetrievalRequest::new("cause", 200))
        .await
        .expect("actual contradiction query");
    assert!(observation.channels().iter().any(|channel| {
        channel.channel == crate::RetrievalChannel::ContradictionSupport
            && channel.candidate_count == 1
    }));
    let context = projection_context(
        &current,
        crate::sqlite_owner_retrieval_policy_v1().expect("unchanged product retrieval policy"),
    );
    let recalled = execute_projection_observation(&observation, &current, &context);
    let engram = recalled
        .recall
        .packet
        .engram
        .as_ref()
        .expect("actual conflict receipt");
    assert_eq!(engram.active_nodes.len(), 2);
    assert_eq!(engram.contradictions.len(), 1);
    assert_eq!(
        recalled.recall.packet.disposition,
        RecallDispositionV1::Abstained(RecallAbstentionReasonV1::ContradictoryEvidence)
    );
    assert!(recalled.recall.packet.selections.is_empty());
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .expect("after read-only abstention"),
        anchor
    );
}

#[path = "cognitive_engram_settlement_tests.rs"]
mod settlement_tests;
