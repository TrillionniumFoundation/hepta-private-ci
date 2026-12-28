use super::super::*;
use codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1;
use codex_hepta_cognitive_types::retrieval_assignment_record_id_v2;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::CognitiveRetrievalAssignmentSelectorV1;
use serde::Serialize;

use crate::CandidateSetCompleteness;
use crate::RetrievalOutcomeRelationRequestV1;
use crate::VerifiedRetrievalOutcomeRelationV1;

pub(super) const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
pub(super) const CAPTURE_DOMAIN: &[u8] = b"hepta.agentd.native-retrieval-terminal-capture.v2\0";

#[derive(Clone, Serialize)]
pub(super) struct FixtureCapture {
    pub schema_version: u32,
    pub terminal_v1_bytes: Vec<u8>,
    pub retrieval: FixtureCurrent,
    pub native_use: FixtureNativeUse,
    pub learning_ledger_binding_digest: String,
}

#[derive(Clone, Serialize)]
pub(super) struct FixtureCurrent {
    pub schema_version: u32,
    pub selector: CognitiveRetrievalAssignmentSelectorV1,
    pub witness_sequence: u64,
    pub witness_chain_digest: String,
}

#[derive(Clone, Serialize)]
pub(super) struct FixtureNativeUse {
    pub native_request_id: String,
    pub physical_record_digest: String,
    pub selector_binding_digest: String,
    pub native_request_digest: String,
    pub native_dispatch_digest: String,
    pub owner_context_digest: String,
    pub additional_context_digest: String,
    pub dispatch_revision: u64,
    pub started_revision: u64,
    pub terminal_revision: u64,
}

pub(super) struct Claims {
    pub capture: Vec<u8>,
    pub outcome_predecessor: Digest32,
    pub outcome: AuthenticatedOutcomeV1,
    pub outcome_evidence: SignedLearningEvidenceV1,
    pub relation_evidence: SignedLearningEvidenceV1,
}

impl Claims {
    pub fn request(&self) -> RetrievalOutcomeRelationRequestV1<'_> {
        RetrievalOutcomeRelationRequestV1 {
            capture_bytes: &self.capture,
            outcome_predecessor: self.outcome_predecessor,
            outcome: &self.outcome,
            outcome_evidence: &self.outcome_evidence,
            relation_evidence: &self.relation_evidence,
        }
    }
}

pub(super) struct RelationFixture {
    pub retrieval: LedgerWriter,
    pub learning: LedgerWriter,
    pub claims: Claims,
    pub capture: FixtureCapture,
    pub assignment: RetrievalAssignmentFact,
    pub decision_append: AppendReceipt,
    pub outcome_append: AppendReceipt,
    // File handles above are dropped before their private directories below.
    pub retrieval_files: Fixture,
    pub learning_files: Fixture,
}

pub(super) fn recover_readonly_append_witness(files: &Fixture) -> LedgerWitnessStore {
    // Recovery must sync through the writable owner before injecting the real
    // read-only append failure. Keep the original exclusive owner lock alive.
    let mut witness = must(LedgerWitnessStore::recover(
        files.file("witness"),
        binding(),
    ));
    witness.use_append_file_for_test(must(File::open(files.root.join("witness"))));
    witness
}

pub(super) fn owner_writer(files: &Fixture, binding: Digest32, reopen: bool) -> LedgerWriter {
    let witness = if reopen {
        must(LedgerWitnessStore::recover(files.file("witness"), binding))
    } else {
        must(LedgerWitnessStore::create(files.file("witness"), binding))
    };
    let ledger = if reopen {
        let frontier = must(witness.frontier());
        let recovery = if frontier.anchor.sequence == 0 {
            LedgerRecovery::Unacknowledged
        } else {
            LedgerRecovery::Acknowledged(frontier.anchor)
        };
        must(DurableLedger::recover(
            files.file("ledger"),
            binding,
            64,
            recovery,
        ))
    } else {
        must(DurableLedger::create(files.file("ledger"), binding, 64))
    };
    let directory = files.directory();
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ))
}

impl RelationFixture {
    pub fn new(
        exposed: bool,
        terminality: OutcomeTerminalityV1,
        mutate: impl FnOnce(&mut FixtureCapture),
    ) -> Self {
        let retrieval_files = Fixture::new();
        let learning_files = Fixture::new();
        let retrieval_binding = digest("retrieval-owner-ledger");
        let mut retrieval = owner_writer(&retrieval_files, retrieval_binding, false);
        let mut learning = owner_writer(&learning_files, binding(), false);
        let publication = digest("owner-incarnation-and-sequence");
        let assignment = RetrievalAssignmentFact {
            record_id: must(retrieval_assignment_record_id_v2(
                OWNER,
                7,
                900,
                publication,
            )),
            episode_id: id(&format!("retrieval-episode-v2:900:{publication}")),
            cue_digest: digest("cue"),
            policy_digest: digest("retrieval-policy"),
            source_completeness_digest: digest("source-completeness"),
            candidate_union_digest: digest("candidate-union"),
            recall_packet_digest: digest("recall-packet"),
            enumerated_candidate_digests: vec![digest("memory-candidate")],
            legal_candidate_indices: vec![0],
            selected_candidate_indices: vec![0],
            delivered_candidate_indices: if exposed { vec![0] } else { vec![] },
            context_exposed: exposed,
            published_context_digest: exposed.then(|| digest("native-owner-context")),
            omitted_by_policy_limits: 0,
            assignment_propensity: ProbabilityQ32::ONE,
            downstream_policy_digest: None,
            delivery_propensity: ProbabilityQ32::ONE,
            completeness: CandidateSetCompleteness::Complete,
            support_digest: digest("retrieval-support"),
        };
        let retrieval_append =
            must(retrieval.append_retrieval_assignment_current(assignment.clone()));
        let original = decision();
        let decision_evidence = sign(
            learning.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &must(decision_signing_payload_v2(&original)),
        );
        let decision_append =
            must(learning.append_decision(Digest32::ZERO, original, &decision_evidence, 50));
        let selector = CognitiveRetrievalAssignmentSelectorV1 {
            schema_version: 1,
            owner_agent_id: must(AgentId::parse(OWNER)),
            owner_generation: 7,
            publication_id: publication.to_string(),
            original_request_id: 900,
            ledger_binding_digest: retrieval_binding.to_string(),
            record_id: assignment.record_id.to_string(),
            episode_id: assignment.episode_id.to_string(),
            sequence: retrieval_append.sequence.get(),
            event_digest: retrieval_append.event_digest.to_string(),
            predecessor_chain_digest: Digest32::ZERO.to_string(),
            chain_digest: retrieval_append.chain_digest.to_string(),
            context_exposed: exposed,
            published_context_digest: assignment.published_context_digest.map(|d| d.to_string()),
        };
        let mut capture = FixtureCapture {
            schema_version: 2,
            terminal_v1_bytes: terminal_payload(&decision_append),
            retrieval: FixtureCurrent {
                schema_version: 1,
                selector,
                witness_sequence: retrieval_append.sequence.get(),
                witness_chain_digest: retrieval_append.chain_digest.to_string(),
            },
            native_use: FixtureNativeUse {
                native_request_id: "native-operation".to_string(),
                physical_record_digest: digest("physical-record").to_string(),
                selector_binding_digest: String::new(),
                native_request_digest: digest("native-request").to_string(),
                native_dispatch_digest: digest("native-dispatch").to_string(),
                owner_context_digest: digest("native-owner-context").to_string(),
                additional_context_digest: digest("native-additional-context").to_string(),
                dispatch_revision: 101,
                started_revision: 102,
                terminal_revision: 103,
            },
            learning_ledger_binding_digest: binding().to_string(),
        };
        mutate(&mut capture);
        let native = &mut capture.native_use;
        native.selector_binding_digest = must(native_retrieval_selector_binding_digest_v1(
            &native.native_request_id,
            native.dispatch_revision,
            &native.native_request_digest,
            &native.native_dispatch_digest,
            &native.owner_context_digest,
            &capture.retrieval.selector,
        ))
        .to_string();
        let mut bytes = CAPTURE_DOMAIN.to_vec();
        bytes.extend_from_slice(&must(serde_json::to_vec(&capture)));
        let mut observation = outcome("retrieval-outcome-record", "retrieval-outcome", None, -7);
        observation.support_digest = Digest32::of_bytes(&bytes);
        observation.watermark.terminality = terminality;
        match terminality {
            OutcomeTerminalityV1::Terminal => {}
            OutcomeTerminalityV1::Pending => {
                observation.observed_at = None;
                observation.value = None;
                observation.watermark.finalized_at = None;
            }
            OutcomeTerminalityV1::Censored => {
                observation.observed_at = None;
                observation.value = None;
                observation.watermark.censoring_reason = Some(id("not-observable"));
            }
        }
        let payload = outcome_signing_payload_v2(&observation);
        let outcome_evidence = sign(
            learning.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &payload,
        );
        let relation_evidence = sign(
            learning.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &relation_payload(Digest32::of_bytes(&bytes), Digest32::of_bytes(&payload)),
        );
        let outcome_append = must(learning.append_outcome(
            decision_append.chain_digest,
            observation.clone(),
            &outcome_evidence,
            50,
        ));
        let claims = Claims {
            capture: bytes,
            outcome_predecessor: decision_append.chain_digest,
            outcome: observation,
            outcome_evidence,
            relation_evidence,
        };
        Self {
            retrieval,
            learning,
            claims,
            capture,
            assignment,
            decision_append,
            outcome_append,
            retrieval_files,
            learning_files,
        }
    }

    pub fn verify(
        &self,
        now: u64,
    ) -> Result<VerifiedRetrievalOutcomeRelationV1<'_>, ProductionLedgerError> {
        self.learning.current_retrieval_outcome_relation(
            &self.retrieval,
            self.claims.request(),
            now,
        )
    }

    pub fn bytes(&mut self) -> [Vec<u8>; 4] {
        let LedgerBackend::Durable(retrieval) = &mut self.retrieval.backend else {
            panic!("relation fixture requires a durable retrieval ledger");
        };
        let LedgerBackend::Durable(learning) = &mut self.learning.backend else {
            panic!("relation fixture requires a durable learning ledger");
        };
        [
            must(retrieval.bytes_for_test()),
            must(self.retrieval.witness.bytes_for_test()),
            must(learning.bytes_for_test()),
            must(self.learning.witness.bytes_for_test()),
        ]
    }

    pub fn reopen(self) -> Self {
        let Self {
            retrieval,
            learning,
            claims,
            capture,
            assignment,
            decision_append,
            outcome_append,
            retrieval_files,
            learning_files,
        } = self;
        drop(retrieval);
        drop(learning);
        let retrieval = owner_writer(&retrieval_files, digest("retrieval-owner-ledger"), true);
        let learning = owner_writer(&learning_files, binding(), true);
        Self {
            retrieval,
            learning,
            claims,
            capture,
            assignment,
            decision_append,
            outcome_append,
            retrieval_files,
            learning_files,
        }
    }
}

pub(super) fn relation_payload(capture: Digest32, outcome: Digest32) -> Vec<u8> {
    let mut bytes = b"hepta.agentd.native-retrieval-terminal-outcome-relation.v2\0".to_vec();
    bytes.extend_from_slice(capture.as_array());
    bytes.extend_from_slice(outcome.as_array());
    bytes
}

// Independent transcription of the original V1 serializer's fixed field order.
// Native revisions above intentionally differ from the Agentd run below.
fn terminal_payload(decision_append: &AppendReceipt) -> Vec<u8> {
    let original = decision();
    let mut bytes = b"hepta.agentd.native-terminal-capture.v1\0".to_vec();
    for value in [
        OWNER,
        original.episode_id.as_str(),
        "native-operation",
        "thread",
        "turn",
        "model",
        "provider",
        original.record_id.as_str(),
        "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13",
        OWNER,
        OWNER,
        "parameter-scope",
    ] {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    for value in [
        digest("agentd-context"),
        digest("envelope"),
        digest("native-payload"),
        digest("codex-request"),
        digest("source-admission"),
        digest("correlation"),
        digest("output"),
        digest("run-fence"),
        decision_append.event_digest,
        original.support_digest,
        original.run_snapshot_digest,
        digest("source-policy"),
        digest("source-support"),
        digest("consumer-workspace"),
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    for value in [7_u64, 20, 21, 3, 7, 1000, 9] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.push(1);
    bytes.extend_from_slice(&17_u64.to_be_bytes());
    bytes.push(0);
    bytes.push(0);
    bytes
}
