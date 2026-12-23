//! Actual signed Objective and SQLite payloads cross the original Context V2
//! compiler and serializer. Context admission/model/utility below are explicitly
//! qualification fixtures; they do not certify production selection or use.

use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ContextRealizedItemV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ContextSerializerV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::MandatoryContextGroupV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::verify_admission_snapshot_v2;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::AgentdMemoryContextAdmissionV1;

use super::*;

struct FixtureBytes;

impl ExactTokenizerV2 for FixtureBytes {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("qualification.byte-tokenizer")
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        Ok(u64::try_from(bytes.len()).expect("bounded fixture bytes"))
    }
}

impl ContextSerializerV2 for FixtureBytes {
    fn serializer_digest(&self) -> Digest32 {
        digest("qualification.evidence-serializer")
    }
    fn template_digest(&self) -> Digest32 {
        digest("qualification.evidence-template")
    }
    fn tool_schema_digest(&self) -> Digest32 {
        digest("qualification.empty-tools")
    }

    fn serialize(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<Vec<u8>, ContextCompilerV2Error> {
        let mut bytes = Vec::new();
        for item in items {
            if item.role != ContextRoleV2::UntrustedEvidence {
                return Err(ContextCompilerV2Error::SelectedSetMismatch);
            }
            bytes.extend_from_slice(b"[evidence]");
            bytes.extend_from_slice(&item.content);
            bytes.extend_from_slice(b"[/evidence]");
        }
        Ok(bytes)
    }
}

struct AdmissionFixture {
    request: ContextCompilationRequestV2,
    raw_snapshot: ContextAdmissionSnapshotV2,
    record: ContextAdmissionRecordV2,
}

impl ContextAdmissionVerifierV2 for AdmissionFixture {
    fn verifier_digest(&self) -> Digest32 {
        digest("qualification.context-admission-owner")
    }
    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        record == &self.record
    }
    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        snapshot == &self.raw_snapshot
    }
}

impl AdmissionFixture {
    fn new(found: &AgentdOwnedMemoryCandidatesV1) -> Self {
        let observation = found.observation();
        let item = &observation.candidates[0];
        let item_id = id(&item.memory_id);
        let now = now_ms().expect("actual clock");
        let scope = digest("qualification.context-scope");
        let authority = digest("qualification.context-authority");
        let generation = digest("qualification.context-generation");
        let record = ContextAdmissionRecordV2::new(
            id("qualification.memory-admission"),
            ContextAdmissionBindingV2 {
                item_id: item_id.clone(),
                role: ContextRoleV2::UntrustedEvidence,
                content_digest: Digest32::of_bytes(item.content.as_bytes()),
                source_digest: observation
                    .candidate_receipt_digest
                    .parse()
                    .expect("actual read receipt"),
                generation_vector_digest: generation,
                scope_digest: scope,
                authority_domain_digest: authority,
                contains_secret: false,
            },
            now - 1,
            now + 10_000,
        )
        .expect("explicit fixture admission");
        let raw_snapshot = ContextAdmissionSnapshotV2::new(
            id("qualification.context-snapshot"),
            scope,
            authority,
            now,
            /*revocation_epoch*/ 1,
            Vec::new(),
            /*complete*/ true,
            /*predecessor*/ None,
        )
        .expect("explicit fixture snapshot");
        let request = ContextCompilationRequestV2 {
            compilation_id: id("qualification.memory-context"),
            objective_digest: observation
                .input
                .objective_digest
                .parse()
                .expect("actual Objective"),
            prompt_portfolio_digest: digest("qualification.prompt-portfolio"),
            generation_vector_digest: generation,
            scope_digest: scope,
            authority_domain_digest: authority,
            admission_verifier_digest: digest("qualification.context-admission-owner"),
            model_profile: ContextModelProfileV2 {
                model_digest: digest("qualification.model"),
                provider_id_digest: digest("qualification.provider"),
                provider_model_digest: digest("qualification.provider-model"),
                tokenizer_digest: FixtureBytes.tokenizer_digest(),
                serializer_digest: FixtureBytes.serializer_digest(),
                template_digest: FixtureBytes.template_digest(),
                tool_schema_digest: FixtureBytes.tool_schema_digest(),
                maximum_context_tokens: 256,
            },
            token_budget: 256,
            truncation_policy_digest: digest("qualification.truncation"),
            candidates: Vec::new(),
            mandatory_groups: vec![MandatoryContextGroupV2 {
                group_id: id("qualification.required-memory"),
                item_ids: vec![item_id],
                reason_digest: digest("qualification.required-evidence"),
            }],
        };
        Self {
            request,
            raw_snapshot,
            record,
        }
    }

    fn snapshot(&self) -> VerifiedAdmissionSnapshotV2 {
        verify_admission_snapshot_v2(self.raw_snapshot.clone(), self)
            .expect("original snapshot verifier")
    }

    fn admissions(&self) -> Vec<AgentdMemoryContextAdmissionV1> {
        vec![AgentdMemoryContextAdmissionV1 {
            admission: self.record.clone(),
            expected_value: FixedQ32::ONE,
        }]
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_memory_content_enters_context_and_serialization_as_untrusted_evidence() {
    let (test, _source, found) = start_probe().await;
    let fixture = AdmissionFixture::new(&found);
    let before = cut_digest(&test).await;
    let compiled = found
        .compile_context(
            fixture.request.clone(),
            fixture.admissions(),
            &fixture.snapshot(),
            &fixture,
            &FixtureBytes,
        )
        .expect("actual Memory content through original Context compiler");
    let item = &found.observation().candidates[0];
    assert_eq!(compiled.memory_observation(), found.observation());
    assert_eq!(
        compiled.memory_realizations(),
        &[ContextRealizedItemV2 {
            item_id: id(&item.memory_id),
            role: ContextRoleV2::UntrustedEvidence,
            content: item.content.as_bytes().to_vec(),
        }]
    );
    let selected = compiled.compiled().selected_candidates();
    assert_eq!(selected.len(), 1);
    assert_eq!(selected[0].item_id, id(&item.memory_id));
    assert_eq!(selected[0].role, ContextRoleV2::UntrustedEvidence);
    assert_eq!(
        selected[0].content_digest,
        Digest32::of_bytes(item.content.as_bytes())
    );
    assert_eq!(
        selected[0].source_digest.to_string(),
        found.observation().candidate_receipt_digest
    );
    assert_eq!(
        selected[0].tokenization.token_count(),
        u64::try_from(item.content.len()).expect("actual content bytes")
    );
    assert_eq!(
        compiled.compiled().receipt().authority(),
        AuthorityPosture::DENY_ALL
    );
    // The real generator includes its real clock in the observation digest.
    // Cross an actual second without changing the signed request or any owner
    // input. Bound the wait so a clock failure cannot hang the original suite.
    let observed_second = found.observation().observed_at_unix_seconds;
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while i64::try_from(now_ms().expect("actual owner clock") / 1_000).expect("actual seconds")
            <= observed_second
        {
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("actual observation clock advances within the original signed deadline");
    let serialized = compiled
        .serialize(
            id("qualification.memory-serialization"),
            Vec::new(),
            &FixtureBytes,
            &FixtureBytes,
        )
        .await
        .expect("same actual payload after live Memory revalidation");
    assert_eq!(
        serialized.context().payload(),
        b"[evidence]lemon orchard evidence[/evidence]"
    );
    assert_eq!(
        serialized.context().receipt().authority(),
        AuthorityPosture::DENY_ALL
    );
    let revalidated = serialized.memory_revalidation();
    assert_eq!(revalidated.original_observation(), found.observation());
    let current = revalidated.current_observation();
    assert!(current.observed_at_unix_seconds > observed_second);
    assert_eq!(&current.input, &found.observation().input);
    assert_ne!(
        current.generator_observation_digest,
        found.observation().generator_observation_digest
    );
    assert_ne!(
        current.candidate_receipt_digest,
        found.observation().candidate_receipt_digest
    );
    assert_eq!(
        current.memory_snapshot_digest,
        found.observation().memory_snapshot_digest
    );
    assert_eq!(
        current.memory_read_receipt_digest,
        found.observation().memory_read_receipt_digest
    );
    assert_eq!(
        current.memory_cut_digest,
        found.observation().memory_cut_digest
    );
    assert_eq!(&current.candidates, &found.observation().candidates);
    assert_eq!(
        current.candidate_receipt_digest,
        current
            .recompute_candidate_receipt()
            .expect("distinct real current receipt")
    );
    assert_eq!(cut_digest(&test).await, before);
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual runtime")
            .is_none()
    );
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_learning
            .get()
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn memory_context_requires_exact_admission_and_rejects_owner_payload_changes() {
    let (test, _source, found) = start_probe().await;
    for fault in [
        "role",
        "content",
        "source",
        "generation",
        "secret",
        "deadline",
        "objective",
        "value",
    ] {
        let mut fixture = AdmissionFixture::new(&found);
        match fault {
            "role" => fixture.record.role = ContextRoleV2::TrustedInstruction,
            "content" => fixture.record.content_digest = digest("different Memory content"),
            "source" => fixture.record.source_digest = digest("different owner receipt"),
            "generation" => {
                fixture.record.generation_vector_digest = digest("different generation")
            }
            "secret" => fixture.record.contains_secret = true,
            "deadline" => {
                fixture.record.expires_unix_ms = found.observation().input.deadline_unix_ms + 1
            }
            "objective" => fixture.request.objective_digest = digest("different Objective"),
            "value" => {}
            _ => unreachable!(),
        }
        fixture.record.record_digest = fixture.record.compute_digest();
        let mut admissions = fixture.admissions();
        if fault == "value" {
            admissions[0].expected_value = FixedQ32::from_raw(2_i64 << 32);
        }
        assert!(
            found
                .compile_context(
                    fixture.request.clone(),
                    admissions,
                    &fixture.snapshot(),
                    &fixture,
                    &FixtureBytes
                )
                .is_err(),
            "{fault}"
        );
    }
    let fixture = AdmissionFixture::new(&found);
    let compiled = found
        .compile_context(
            fixture.request.clone(),
            fixture.admissions(),
            &fixture.snapshot(),
            &fixture,
            &FixtureBytes,
        )
        .expect("original owner observation");
    seed_memory_value(
        &test,
        "second-context-lemon",
        "lemon changed actual owner candidates",
    )
    .await;
    let after_mutation = cut_digest(&test).await;
    assert_ne!(
        after_mutation.to_string(),
        found.observation().memory_cut_digest
    );
    let error = compiled
        .serialize(
            id("qualification.stale-memory"),
            Vec::new(),
            &FixtureBytes,
            &FixtureBytes,
        )
        .await
        .err()
        .expect("actual changed owner refuses serialization")
        .to_string();
    assert!(error.contains("changed before Context use"), "{error}");
    assert_eq!(cut_digest(&test).await, after_mutation);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn memory_context_preserves_original_complete_serialized_token_budget() {
    let (test, _source, found) = start_probe().await;
    let mut fixture = AdmissionFixture::new(&found);
    fixture.request.token_budget =
        u64::try_from(found.observation().candidates[0].content.len()).expect("actual bytes");
    let compiled = found
        .compile_context(
            fixture.request.clone(),
            fixture.admissions(),
            &fixture.snapshot(),
            &fixture,
            &FixtureBytes,
        )
        .expect("raw payload fits original budget");
    let error = compiled
        .serialize(
            id("qualification.framed-memory"),
            Vec::new(),
            &FixtureBytes,
            &FixtureBytes,
        )
        .await
        .err()
        .expect("original serializer counts framing too")
        .to_string();
    assert!(error.contains("SerializedTokenBudgetExceeded"), "{error}");
    test.stop().await;
}
