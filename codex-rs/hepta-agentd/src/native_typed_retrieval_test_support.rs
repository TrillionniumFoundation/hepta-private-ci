//! Actual owners with fixture physical claims. Live turn proof is tested by Worker integration.
use super::super::support::Capture;
use crate::cognitive_retrieval_learning::RetrievalCommitProgressV2;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::tests::sink_with_binding;
use crate::cognitive_retrieval_learning::wire;
use crate::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use std::sync::Arc;

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct TypedCapture {
    pub capture: Capture,
    pub _retrieval_root: tempfile::TempDir,
    pub sink: Arc<CognitiveRetrievalLearningSink>,
    pub input: NativeTypedRetrievalInputV3,
}
impl TypedCapture {
    pub async fn new() -> Self {
        let capture = Capture::new().await;
        let binding = digest("typed-retrieval-distinct-ledger");
        let (root, sink) = sink_with_binding(/*max_records*/ 64, binding);
        let sink = Arc::new(sink);
        let intent = digest("fixture-original-typed-intent");
        let operation =
            Digest32::of_parts(&[b"hepta.native-retrieval.operation.v1\0", intent.as_array()]);
        let query = RetrievalCommitQueryV2::for_request(
            capture.fixture.identity.agent_id.clone(),
            capture.fixture.identity.spawn_generation,
            StableId::new(format!("native.retrieval.v1:{operation}")).expect("stable operation"),
            binding,
            "original typed query",
            /*limit*/ 4,
        )
        .expect("actual typed key");
        let value = observation("typed-original");
        let mut progress = RetrievalCommitProgressV2::new(query, /*rpc_request_id*/ 7);
        sink.record_retrieval_once(
            &mut progress,
            &value,
            &value.selected_candidates,
            /*context_exposed*/ true,
            Some(digest("typed-owner-context")),
            /*downstream_policy_digest*/ None,
            ProbabilityQ32::ONE,
        )
        .await
        .expect("original owner acknowledged typed assignment");
        let input = NativeTypedRetrievalInputV3 {
            retrieval: wire::progress(&progress),
            native_use: NativeTypedRetrievalUseV3 {
                native_request_id: capture.observation.operation_id.to_string(),
                physical_record_digest: digest("fixture-physical").to_string(),
                intent_digest: intent.to_string(),
                preparation_digest: digest("fixture-prepare").to_string(),
                exchange_request_digest: digest("fixture-exchange-request").to_string(),
                exchange_reply_digest: digest("fixture-exchange-reply").to_string(),
                native_request_digest: digest("fixture-native-request").to_string(),
                native_dispatch_digest: digest("fixture-native-dispatch").to_string(),
                owner_context_digest: digest("typed-owner-context").to_string(),
                additional_context_digest: digest("fixture-additional-context").to_string(),
                turn_payload_digest: digest("fixture-original-turn-payload").to_string(),
                dispatch_revision: 2,
                started_revision: 3,
                terminal_revision: 4,
            },
        };
        capture
            .fixture
            .state
            .cognitive_retrieval_learning
            .set(Arc::clone(&sink))
            .map_err(|_| ())
            .expect("one configured owner");
        Self {
            capture,
            _retrieval_root: root,
            sink,
            input,
        }
    }
    pub fn request(&self, input: NativeTypedRetrievalInputV3) -> SharedTerminalRuntimeRequestV1 {
        SharedTerminalRuntimeRequestV1::PrepareNativeTypedRetrievalTerminal {
            policy_id: self.capture.source.policy_id().clone(),
            observation: Box::new(self.capture.observation.clone()),
            decision: Box::new(self.capture.original.clone()),
            input: Box::new(input),
        }
    }
    pub async fn prepare(&self) -> Box<PreparedNativeTypedRetrievalCaptureV3> {
        let SharedTerminalRuntimeReplyV1::NativeTypedRetrievalTerminalPrepared(prepared) = self
            .capture
            .fixture
            .handle
            .call(self.request(self.input.clone()))
            .await
            .expect("typed prepare")
        else {
            panic!("typed prepare reply");
        };
        prepared
    }
    pub fn signed(
        &self,
        binding: &NativeTypedRetrievalCaptureBindingV3,
    ) -> SignedNativeTerminalOutcomeV1 {
        let expires = self.capture.fixture.signing.now + 30_000;
        let mut signed = self
            .capture
            .signed(&binding.terminal, /*censored*/ true, expires);
        signed.outcome.support_digest = binding.outcome_support_digest().expect("typed support");
        signed.outcome_evidence = self.capture.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&signed.outcome),
            expires,
        );
        signed.relation_evidence = self.capture.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &native_typed_retrieval_outcome_relation_payload_v3(binding, &signed.outcome)
                .expect("typed relation"),
            expires,
        );
        signed
    }
    pub fn bytes(&self) -> Vec<Vec<u8>> {
        let (a, b) = self.sink.durable_bytes_for_test();
        let (c, d) = self
            .capture
            .fixture
            .learning
            .with_writer(LedgerWriter::durable_bytes_for_qualification)
            .expect("owner")
            .expect("original bytes");
        vec![a, b, c, d]
    }
}
