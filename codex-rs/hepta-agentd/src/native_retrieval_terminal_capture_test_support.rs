//! Real distinct Ledger/Memory owners with explicit fixture native claims.
//! These coordinates are not an external provider or native Started proof;
//! the Worker integration separately obtains that view from its real journal.

use std::sync::Arc;

use codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;

use crate::CognitiveRetrievalAssignmentSelectorV1;
use crate::CognitiveRetrievalLearningSink;
use crate::NativeRetrievalTerminalCaptureBindingV2;
use crate::NativeRetrievalTerminalInputV1;
use crate::NativeRetrievalTerminalUseV1;
use crate::PreparedNativeRetrievalTerminalCaptureV2;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedNativeTerminalOutcomeV1;
use crate::cognitive_retrieval_learning::tests::LedgerFileProbes;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::tests::sink_with_binding_and_file_probes;
use crate::native_retrieval_terminal_outcome_relation_payload_v2;

use super::super::support::Capture;

pub(super) fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

pub(super) fn assignment(
    sink: &CognitiveRetrievalLearningSink,
    owner: &AgentId,
    generation: u64,
    wire_id: u64,
    publication: &str,
    exposed: bool,
) -> CognitiveRetrievalAssignmentSelectorV1 {
    let fact = assignment_fact(owner, generation, wire_id, publication, exposed);
    sink.append_prepared_assignment(fact)
        .expect("actual durable retrieval append")
        .selector(owner, generation)
        .expect("original owner selector")
}

fn assignment_fact(
    owner: &AgentId,
    generation: u64,
    wire_id: u64,
    publication: &str,
    exposed: bool,
) -> RetrievalAssignmentFact {
    let observation = observation(publication);
    let delivered = if exposed {
        observation.selected_candidates.clone()
    } else {
        Vec::new()
    };
    CognitiveRetrievalLearningSink::prepare_assignment(
        owner,
        generation,
        wire_id,
        digest(publication),
        &observation,
        &delivered,
        exposed,
        exposed.then(|| digest("retrieval-owner-context")),
        None,
        ProbabilityQ32::ONE,
    )
    .expect("actual retrieval fact")
}

pub(super) fn rebind(input: &mut NativeRetrievalTerminalInputV1) {
    let value = &mut input.native_use;
    value.selector_binding_digest = native_retrieval_selector_binding_digest_v1(
        &value.native_request_id,
        value.dispatch_revision,
        &value.native_request_digest,
        &value.native_dispatch_digest,
        &value.owner_context_digest,
        &input.selector,
    )
    .expect("canonical fixture native binding")
    .to_string();
}

pub(super) struct RetrievalCapture {
    pub retrieval_file_probes: LedgerFileProbes,
    pub capture: Capture,
    pub retrieval_root: tempfile::TempDir,
    pub sink: Arc<CognitiveRetrievalLearningSink>,
    pub input: NativeRetrievalTerminalInputV1,
}

impl RetrievalCapture {
    pub async fn new(exposed: bool) -> Self {
        let capture = Capture::new().await;
        let (retrieval_root, sink, retrieval_file_probes) = sink_with_binding_and_file_probes(
            64,
            digest("retrieval-ledger-distinct-from-learning"),
        );
        let sink = Arc::new(sink);
        let owner = &capture.fixture.identity.agent_id;
        let generation = capture.fixture.identity.spawn_generation;
        let selector = assignment(&sink, owner, generation, 7, "first-publication", exposed);
        let mut input = NativeRetrievalTerminalInputV1 {
            selector,
            native_use: NativeRetrievalTerminalUseV1 {
                native_request_id: capture.observation.operation_id.as_str().to_string(),
                physical_record_digest: digest("fixture-native-physical-record").to_string(),
                selector_binding_digest: Digest32::ZERO.to_string(),
                native_request_digest: digest("fixture-native-request").to_string(),
                native_dispatch_digest: digest("fixture-native-dispatch").to_string(),
                owner_context_digest: digest("retrieval-owner-context").to_string(),
                additional_context_digest: digest("additional-context-container").to_string(),
                dispatch_revision: 2,
                started_revision: 3,
                terminal_revision: 4,
            },
        };
        rebind(&mut input);
        input
            .validate(&capture.observation)
            .expect("fixture native relation");
        capture
            .fixture
            .state
            .cognitive_retrieval_learning
            .set(Arc::clone(&sink))
            .map_err(|_| ())
            .expect("one configured retrieval owner");
        Self {
            retrieval_file_probes,
            capture,
            retrieval_root,
            sink,
            input,
        }
    }

    pub fn prepare_request(&self, input: NativeRetrievalTerminalInputV1) -> Request {
        Request::PrepareNativeRetrievalTerminal {
            policy_id: self.capture.source.policy_id().clone(),
            observation: Box::new(self.capture.observation.clone()),
            decision: Box::new(self.capture.original.clone()),
            retrieval: Box::new(input),
        }
    }

    pub async fn prepare(&self) -> Box<PreparedNativeRetrievalTerminalCaptureV2> {
        let Reply::NativeRetrievalTerminalPrepared(prepared) = self
            .capture
            .fixture
            .handle
            .call(self.prepare_request(self.input.clone()))
            .await
            .expect("actual v2 Prepare")
        else {
            panic!("v2 Prepare reply");
        };
        prepared
    }

    pub fn signed(
        &self,
        binding: &NativeRetrievalTerminalCaptureBindingV2,
    ) -> SignedNativeTerminalOutcomeV1 {
        let expires = self.capture.fixture.signing.now + 30_000;
        // The original test credentials and explicitly synthetic outcome value
        // are reused; production receives its Observer's independent signature.
        let mut signed = self.capture.signed(&binding.terminal, true, expires);
        signed.outcome.support_digest = binding
            .outcome_support_digest()
            .expect("v2 complete support");
        signed.outcome_evidence = self.capture.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&signed.outcome),
            expires,
        );
        signed.relation_evidence = self.capture.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &native_retrieval_terminal_outcome_relation_payload_v2(binding, &signed.outcome)
                .expect("v2 complete relation"),
            expires,
        );
        signed
    }

    /// A real failing append poisons the original witness. Merely changing an
    /// external file is not claimed to invalidate the owner's cached frontier.
    pub fn fail_retrieval_witness_with_real_append(&self) {
        self.sink
            .with_readonly_writer(|_writer| {
                self.retrieval_file_probes
                    .witness
                    .set_len(0)
                    .expect("inject short witness");
            })
            .expect("serialize the real witness fault with the original owner");
        let fact = assignment_fact(
            &self.capture.fixture.identity.agent_id,
            self.capture.fixture.identity.spawn_generation,
            8,
            "post-prepare-witness-failure",
            true,
        );
        assert!(self.sink.append_prepared_assignment(fact).is_err());
        assert!(
            self.sink
                .current_assignment_selector(
                    &self.capture.fixture.identity.agent_id,
                    &self.input.selector,
                )
                .is_err()
        );
    }

    pub fn bytes(&self) -> Vec<Vec<u8>> {
        let (retrieval, retrieval_witness) = self.retrieval_file_probes.bytes(&self.sink);
        let (learning, learning_witness) = self
            .capture
            .fixture
            .learning
            .with_writer(|_writer| {
                let probes = &self.capture.fixture.learning_file_probes;
                (
                    LedgerFileProbes::file_bytes(&probes.ledger),
                    LedgerFileProbes::file_bytes(&probes.witness),
                )
            })
            .expect("serialize the full read with the original learning owner");
        vec![retrieval, retrieval_witness, learning, learning_witness]
    }
}
