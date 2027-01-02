use super::*;

use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_memory_retrieval::ContradictionPolarityV1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::RetrievalGeneratorOwnerV1;
use codex_hepta_memory_retrieval::compile_cue;
use codex_hepta_memory_retrieval::recall_generated;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::DurableCognitiveSnapshot;
use crate::KgEntityFactDraft;
use crate::KgFactSetDraft;
use crate::KgRelationFactDraft;
use crate::KgRelationSemanticV1;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::RetrievalRequest;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

fn vector(cut: &DurableCognitiveSnapshot) -> LaneCGenerationVectorV1 {
    let digest = Digest32::of_bytes(b"retrieval-adapter-test-profile");
    LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("purpose:owner-retrieval-test").unwrap(),
        memory_ledger_frontier: cut.frontiers().memory,
        source_ledger_frontier: cut.frontiers().source,
        tombstone_frontier: cut.frontiers().tombstone,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1).unwrap(),
        prompt_registry_revision: Revision::new(/*value*/ 1).unwrap(),
        retrieval_profile_digest: digest,
        encoder_preprocessor_digest: digest,
        authority_epoch: 1,
        model_digest: digest,
        tokenizer_digest: digest,
        template_digest: digest,
        tool_schema_digest: digest,
    }
}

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

#[tokio::test]
async fn execution_context_rejects_retrieval_profile_drift() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 60);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("cut");
    let generation_vector = vector(&cut);
    let vector_digest = generation_vector.digest();
    let context = RetrievalExecutionContextV1 {
        generation_vector,
        objective_digest: Digest32::of_bytes(b"objective"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: sqlite_owner_retrieval_policy_v1().expect("policy"),
        engram_snapshot: EngramSnapshotV1::new(
            vector_digest,
            Digest32::of_bytes(b"engram-generation"),
            Vec::new(),
            Vec::new(),
        )
        .expect("engram"),
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("dynamics"),
    };
    assert!(matches!(
        context.validate(),
        Err(CognitiveStoreError::Conflict(_))
    ));
}

#[tokio::test]
async fn owner_adapter_exposes_pre_top_four_bounded_candidates() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 61);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    for index in 0..20 {
        let draft = revision("Beacon supported fact.");
        store
            .remember_with_kg(
                &access,
                &source(
                    CognitiveScope::AgentPrivate,
                    &format!("source-{index}"),
                    &draft.content,
                ),
                &MemoryDraft {
                    stable_key: format!("beacon-{index}"),
                    revision: draft,
                },
                &KgFactSetDraft::default(),
            )
            .await
            .expect("seed");
    }

    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("cut");
    let snapshot_key = CognitiveSnapshotKeyV1::new(vector(&cut)).expect("snapshot key");
    let observation = store
        .observe_memory_retrieval(
            &access,
            &RetrievalRequest::new("Beacon", /*now_unix_seconds*/ 200),
        )
        .await
        .expect("observation");
    assert_eq!(observation.batch().candidates.len(), 4);
    assert!(observation.candidates().len() > 4);

    let generated =
        generated_input_from_owner_observation(&observation, &snapshot_key, cut.snapshot())
            .expect("generated input");
    assert_eq!(generated.batches.len(), 7);
    assert!(
        generated
            .batches
            .iter()
            .any(|batch| batch.receipt.generator == RetrievalGeneratorOwnerV1::CognitiveLexical)
    );
    assert!(
        generated
            .batches
            .iter()
            .any(|batch| batch.receipt.generator == RetrievalGeneratorOwnerV1::CognitiveTemporal)
    );
    assert!(generated.flattened_candidates().expect("flatten").len() > 4);

    let cue = compile_cue(
        StableId::new("cue:owner-adapter-test").unwrap(),
        Digest32::of_bytes(b"retrieve verified owner memory"),
        cut.snapshot().snapshot_digest,
        Digest32::of_bytes(b"Beacon"),
        snapshot_key,
        sqlite_owner_cue_profile_digest(),
    )
    .expect("cue");
    let policy = sqlite_owner_retrieval_policy_v1().expect("policy");
    let recalled = recall_generated(&cue, &policy, &generated).expect("recall");
    assert!(recalled.packet.selections.len() > 4);
    assert!(recalled.packet.selections.len() <= 16);
}

#[tokio::test]
async fn typed_kg_relations_route_to_exact_owner_channels_without_generic_relabelling() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 64);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let draft = revision("Alpha has typed KG relations.");
    store
        .remember_with_kg(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "typed-relations",
                &draft.content,
            ),
            &MemoryDraft {
                stable_key: "typed-relations".to_string(),
                revision: draft,
            },
            &KgFactSetDraft {
                entities: vec![
                    KgEntityFactDraft {
                        key: "alpha".to_string(),
                        entity_type: "concept".to_string(),
                        label: "Alpha".to_string(),
                    },
                    KgEntityFactDraft {
                        key: "beta".to_string(),
                        entity_type: "concept".to_string(),
                        label: "Beta".to_string(),
                    },
                    KgEntityFactDraft {
                        key: "gamma".to_string(),
                        entity_type: "concept".to_string(),
                        label: "Gamma".to_string(),
                    },
                    KgEntityFactDraft {
                        key: "delta".to_string(),
                        entity_type: "concept".to_string(),
                        label: "Delta".to_string(),
                    },
                ],
                relations: vec![
                    KgRelationFactDraft {
                        key: "alpha-causes-beta".to_string(),
                        from_entity_key: "alpha".to_string(),
                        to_entity_key: "beta".to_string(),
                        relation: KgRelationSemanticV1::Causes.relation().to_string(),
                    },
                    KgRelationFactDraft {
                        key: "alpha-procedure-gamma".to_string(),
                        from_entity_key: "alpha".to_string(),
                        to_entity_key: "gamma".to_string(),
                        relation: KgRelationSemanticV1::ProcedureStep.relation().to_string(),
                    },
                    KgRelationFactDraft {
                        key: "alpha-contradicts-delta".to_string(),
                        from_entity_key: "alpha".to_string(),
                        to_entity_key: "delta".to_string(),
                        relation: KgRelationSemanticV1::Contradicts.relation().to_string(),
                    },
                ],
            },
        )
        .await
        .expect("typed relation seed");

    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("cut");
    let snapshot_key = CognitiveSnapshotKeyV1::new(vector(&cut)).expect("snapshot key");
    let observation = store
        .observe_memory_retrieval(
            &access,
            &RetrievalRequest::new("Alpha", /*now_unix_seconds*/ 200),
        )
        .await
        .expect("observation");

    for channel in [
        RetrievalChannel::Causal,
        RetrievalChannel::Procedural,
        RetrievalChannel::ContradictionSupport,
    ] {
        let observed = observation
            .channels()
            .iter()
            .find(|row| row.channel == channel)
            .expect("typed channel");
        assert_eq!(observed.candidate_count, 1);
    }
    let generic = observation
        .channels()
        .iter()
        .find(|row| row.channel == RetrievalChannel::GraphOneHop)
        .expect("generic graph channel");
    assert_eq!(generic.candidate_count, 0);

    let generated =
        generated_input_from_owner_observation(&observation, &snapshot_key, cut.snapshot())
            .expect("generated input");
    for owner in [
        RetrievalGeneratorOwnerV1::KnowledgeGraphCausal,
        RetrievalGeneratorOwnerV1::KnowledgeGraphProcedural,
        RetrievalGeneratorOwnerV1::KnowledgeGraphContradiction,
    ] {
        let batch = generated
            .batches
            .iter()
            .find(|batch| batch.receipt.generator == owner)
            .expect("typed generator");
        assert_eq!(batch.candidates.len(), 1);
    }
    assert!(
        generated
            .batches
            .iter()
            .find(|batch| {
                batch.receipt.generator == RetrievalGeneratorOwnerV1::CognitiveAssociative
            })
            .expect("generic graph generator")
            .candidates
            .is_empty()
    );
    let contradiction = generated
        .batches
        .iter()
        .find(|batch| {
            batch.receipt.generator == RetrievalGeneratorOwnerV1::KnowledgeGraphContradiction
        })
        .expect("contradiction generator");
    let evidence = contradiction.candidates[0]
        .contradiction_evidence
        .expect("contradiction evidence");
    assert_eq!(evidence.polarity, ContradictionPolarityV1::Opposes);
    assert!(!evidence.proposition_digest.is_zero());
}

#[tokio::test]
async fn owner_adapter_rejects_observation_from_a_different_cut() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 62);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let draft = revision("Beacon original.");
    let receipt = store
        .remember_with_kg(
            &access,
            &source(CognitiveScope::AgentPrivate, "source", &draft.content),
            &MemoryDraft {
                stable_key: "beacon".to_string(),
                revision: draft,
            },
            &KgFactSetDraft::default(),
        )
        .await
        .expect("seed");
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("cut");

    let corrected = revision("Beacon corrected.");
    store
        .correct_with_kg(
            &access,
            &receipt.memory.id.memory_id,
            receipt.memory.id.revision,
            &source(
                CognitiveScope::AgentPrivate,
                "correction-source",
                &corrected.content,
            ),
            &corrected,
            &KgFactSetDraft::default(),
        )
        .await
        .expect("correct");

    let observation = store
        .observe_memory_retrieval(
            &access,
            &RetrievalRequest::new("Beacon", /*now_unix_seconds*/ 200),
        )
        .await
        .expect("new observation");
    let snapshot_key = CognitiveSnapshotKeyV1::new(vector(&cut)).expect("old snapshot key");
    assert!(matches!(
        generated_input_from_owner_observation(&observation, &snapshot_key, cut.snapshot()),
        Err(CognitiveStoreError::Conflict(_))
    ));
}

#[test]
fn normalized_reciprocal_rank_matches_original_at_every_owner_rank() {
    for rank in 1..=32 {
        let original_raw = (61_u128 << 32) / (60_u128 + u128::from(rank));
        let actual = reciprocal_rank_score(rank).expect("normalized rank");
        assert_eq!(
            actual.raw(),
            i64::try_from(original_raw).expect("bounded original score"),
            "rank {rank}"
        );
    }
    assert_eq!(
        reciprocal_rank_score(/*rank*/ 1).expect("first rank"),
        FixedQ32::ONE
    );
}

#[test]
fn normalized_reciprocal_rank_refuses_invalid_ranks_before_arithmetic() {
    for rank in [0, 33, u32::MAX] {
        let result = reciprocal_rank_score_with(rank, |_, _| {
            panic!("invalid rank reached fixed-point arithmetic")
        });
        assert!(matches!(
            result,
            Err(CognitiveStoreError::Corrupt(message))
                if message == "owner retrieval channel rank is outside bounds"
        ));
    }
}

#[test]
fn normalized_reciprocal_rank_keeps_native_failures_out_of_recovery() {
    for error in [
        FixedQ32Error::NativeBoundary,
        FixedQ32Error::Overflow,
        FixedQ32Error::DivisionByZero,
        FixedQ32Error::InvalidRange,
        FixedQ32Error::ProbabilityOutOfRange(u64::MAX),
    ] {
        let result = reciprocal_rank_score_with(/*rank*/ 1, |_, _| Err(error));
        assert!(matches!(
            result,
            Err(CognitiveStoreError::NativeBoundary(_))
        ));
    }
}

#[tokio::test]
async fn owner_retrieval_preserves_native_failure_and_keeps_the_durable_cut() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(65);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let draft = revision("Beacon remains in its original owner.");
    store
        .remember_with_kg(
            &access,
            &source(scope.clone(), "native-boundary-source", &draft.content),
            &MemoryDraft {
                stable_key: "native-boundary-memory".to_string(),
                revision: draft,
            },
            &KgFactSetDraft::default(),
        )
        .await
        .expect("seed durable owner");
    let cut = store
        .lane_c_snapshot(&access, &scope, 200)
        .await
        .expect("cut");
    let observation = store
        .observe_memory_retrieval(&access, &RetrievalRequest::new("Beacon", 200))
        .await
        .expect("real owner observation");
    let policy = sqlite_owner_retrieval_policy_v1().expect("policy");
    let mut generation_vector = vector(&cut);
    generation_vector.retrieval_profile_digest = policy.digest();
    let vector_digest = generation_vector.digest();
    let context = RetrievalExecutionContextV1 {
        generation_vector,
        objective_digest: Digest32::of_bytes(b"native failure owner objective"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: EngramSnapshotV1::new(
            vector_digest,
            Digest32::of_bytes(b"native failure engram generation"),
            Vec::new(),
            Vec::new(),
        )
        .expect("engram"),
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("dynamics"),
    };
    context.validate().expect("valid execution context");

    for (failure, native_failure) in [
        (
            GeneratorErrorV1::Recall(RecallErrorV1::NativeBoundary),
            true,
        ),
        (
            GeneratorErrorV1::Engram("generation mismatch".to_string()),
            false,
        ),
    ] {
        let calls = std::cell::Cell::new(0);
        let result = execute_owner_observation_with(
            &observation,
            &cut,
            &context,
            Digest32::of_bytes(b"Beacon"),
            200_000,
            205_000,
            |cue, generated| {
                calls.set(calls.get() + 1);
                assert_eq!(cue.snapshot_key.vector_digest, vector_digest);
                assert!(
                    !generated
                        .flattened_candidates()
                        .expect("admitted candidates")
                        .is_empty()
                );
                Err(failure)
            },
        );
        if native_failure {
            assert!(matches!(
                result,
                Err(CognitiveStoreError::NativeBoundary(_))
            ));
        } else {
            assert!(matches!(result, Err(CognitiveStoreError::Conflict(_))));
        }
        assert_eq!(calls.get(), 1);
        let after = store
            .lane_c_snapshot(&access, &scope, 200)
            .await
            .expect("unchanged owner cut");
        assert_eq!(after.frontiers(), cut.frontiers());
        assert_eq!(after.snapshot(), cut.snapshot());
    }
}

#[tokio::test]
async fn owner_native_failures_preserve_observation_without_partial_execution() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 64);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let access = CognitiveAccess::agent_private(owner);
    let scope = CognitiveScope::AgentPrivate;
    let draft = revision("Beacon owner evidence.");
    store
        .remember_with_kg(
            &access,
            &source(scope.clone(), "boundary-source", &draft.content),
            &MemoryDraft {
                stable_key: "boundary-memory".to_string(),
                revision: draft,
            },
            &KgFactSetDraft::default(),
        )
        .await
        .expect("actual owner memory");
    let cut = store
        .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
        .await
        .expect("actual owner cut");
    let request = RetrievalRequest::new("Beacon", /*now_unix_seconds*/ 200);
    let observation = store
        .observe_memory_retrieval(&access, &request)
        .await
        .expect("actual bounded owner observation");
    assert_eq!(observation.candidates().len(), 1);
    let retrieval_policy = sqlite_owner_retrieval_policy_v1().expect("policy");
    let mut generation_vector = vector(&cut);
    generation_vector.retrieval_profile_digest = retrieval_policy.digest();
    let context = RetrievalExecutionContextV1 {
        engram_snapshot: EngramSnapshotV1::new(
            generation_vector.digest(),
            Digest32::of_bytes(b"owner-boundary-engram"),
            Vec::new(),
            Vec::new(),
        )
        .expect("engram snapshot"),
        generation_vector,
        objective_digest: Digest32::of_bytes(b"retrieve owner evidence"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy,
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("dynamics"),
    };
    let request_digest = observation
        .batch()
        .query_sha256
        .as_str()
        .parse()
        .expect("actual query digest");
    let baseline = execute_owner_observation(
        &observation,
        &cut,
        &context,
        request_digest,
        /*acquired_at_unix_ms*/ 200_000,
        /*lease_expires_unix_ms*/ 201_000,
    )
    .expect("the real owner observation reaches assignment");
    assert_eq!(baseline.assignment.enumerated_candidates.len(), 1);
    let original = (observation.clone(), cut.clone(), context.clone());
    let snapshot_key =
        CognitiveSnapshotKeyV1::new(context.generation_vector.clone()).expect("snapshot key");

    for (error, native) in [
        (
            GeneratorErrorV1::Recall(RecallErrorV1::NativeBoundary),
            true,
        ),
        (GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic), false),
        (GeneratorErrorV1::NonCanonicalGeneratorOrder, false),
    ] {
        let calls = std::cell::Cell::new(/*value*/ 0);
        let actual = generated_input_from_owner_observation_with(
            &observation,
            &snapshot_key,
            cut.snapshot(),
            |batches| {
                calls.set(calls.get() + 1);
                assert_eq!(batches.len(), 7);
                assert!(batches.iter().any(|batch| !batch.candidates.is_empty()));
                for batch in &batches {
                    batch.validate().expect("actual admitted owner batch");
                }
                Err(error.clone())
            },
        )
        .expect_err("failed native input ordering cannot publish generated evidence");
        assert_eq!(calls.get(), 1);
        let message = match (actual, native) {
            (CognitiveStoreError::NativeBoundary(message), true)
            | (CognitiveStoreError::Corrupt(message), false) => message,
            (actual, _) => panic!("changed generator error category: {actual}"),
        };
        assert_eq!(message, error.to_string());
        assert_eq!(
            (&observation, &cut, &context),
            (&original.0, &original.1, &original.2)
        );
    }

    for (error, native) in [
        (AssignmentErrorV1::NativeBoundary, true),
        (
            AssignmentErrorV1::InvalidGenerator(
                GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic).to_string(),
            ),
            false,
        ),
        (
            AssignmentErrorV1::InvalidRecall(RecallErrorV1::Arithmetic.to_string()),
            false,
        ),
        (AssignmentErrorV1::RecallUnionMismatch, false),
    ] {
        let calls = std::cell::Cell::new(/*value*/ 0);
        let actual = execute_owner_observation_with_stages(
            &observation,
            &cut,
            &context,
            request_digest,
            /*acquired_at_unix_ms*/ 200_000,
            /*lease_expires_unix_ms*/ 201_000,
            OwnerExecutionStages {
                recall: |cue: &MemoryCueV1, input: &GeneratedCandidateInputV1| {
                    recall_generated_with_engram(
                        cue,
                        &context.retrieval_policy,
                        input,
                        &context.engram_snapshot,
                        &context.dynamics_policy,
                    )
                },
                assign: |cue: &MemoryCueV1,
                         policy: &RetrievalPolicyV1,
                         input: &GeneratedCandidateInputV1,
                         recall: &GeneratedRecallV1| {
                    calls.set(calls.get() + 1);
                    assert_eq!(recall, &baseline.recall);
                    assert_eq!(
                        observe_retrieval_assignment(cue, policy, input, recall)
                            .expect("complete owner recall before injected assignment failure"),
                        baseline.assignment
                    );
                    Err(error.clone())
                },
            },
        )
        .expect_err("failed assignment cannot publish partial owner execution");
        assert_eq!(calls.get(), 1);
        let message = match (actual, native) {
            (CognitiveStoreError::NativeBoundary(message), true)
            | (CognitiveStoreError::Conflict(message), false) => message,
            (actual, _) => panic!("changed assignment error category: {actual}"),
        };
        assert_eq!(message, error.to_string());
        assert_eq!(
            (&observation, &cut, &context),
            (&original.0, &original.1, &original.2)
        );
    }

    assert_eq!(
        store
            .lane_c_snapshot(&access, &scope, /*now_unix_seconds*/ 200)
            .await
            .expect("owner cut after failures"),
        original.1
    );
    assert_eq!(
        store
            .observe_memory_retrieval(&access, &request)
            .await
            .expect("owner observation after failures"),
        original.0
    );
    store.close().await;
}
