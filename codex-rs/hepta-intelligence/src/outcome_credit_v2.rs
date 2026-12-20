//! Authenticated post-execution Outcome/Credit closure for intelligence runs.
//!
//! The learning ledger remains the sole fact owner. This adapter binds an
//! already-observed outcome to the exact active durable Decision for a run and
//! delegates every mutation to `LedgerWriter`. Outcome and CreditBatch are
//! separate durable facts: if credit admission fails after the outcome commit,
//! the error preserves the committed outcome receipt so reconciliation retries
//! the same identities and never redispatches the run.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CausalV2Error;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ObservedOutcomeRequestV2 {
    pub run_id: StableId,
    pub expected_ledger_head: Digest32,
    pub outcome: AuthenticatedOutcomeV1,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OutcomeCreditClosureRequestV2 {
    pub outcome: ObservedOutcomeRequestV2,
    pub credit: CreditAllocationBatchV1,
    pub credit_evidence: SignedLearningEvidenceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OutcomeCreditClosureReceiptV2 {
    pub run_id: StableId,
    pub episode_id: StableId,
    pub outcome: AppendReceipt,
    pub credit: AppendReceipt,
    pub closure_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Complete original inputs for a read of already-admitted history. Requiring
/// the original Decision prevents a caller-supplied run label from relabeling
/// an unrelated episode. This request supplies no current execution authority.
pub struct OutcomeCreditHistoryRequestV1<'a> {
    pub decision_predecessor: Digest32,
    pub decision: &'a ProductionDecisionV2,
    pub decision_evidence: &'a SignedLearningEvidenceV1,
    pub closure: &'a OutcomeCreditClosureRequestV2,
}

/// Facts in this validated owner only. An absent record is not proof of no
/// external work. A committed event may still be unacknowledged by the witness;
/// its retained HistoricalAppendStateV1 must not be upgraded by this adapter.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum OutcomeCreditHistoryStateV1 {
    DecisionAbsentRemainderUnknown,
    OutcomeAbsentCreditUnknown {
        decision: HistoricalAppendReceiptV1,
    },
    /// Only the requested batch ID is absent. Another batch for this Outcome
    /// may already exist; this observation does not permit new credit admission.
    OutcomeFoundRequestedCreditAbsent {
        decision: HistoricalAppendReceiptV1,
        outcome: HistoricalAppendReceiptV1,
    },
    OutcomeAndCredit {
        decision: HistoricalAppendReceiptV1,
        outcome: HistoricalAppendReceiptV1,
        credit: HistoricalAppendReceiptV1,
    },
}

/// Historical observation, not a new closure ACK, training grant or payment.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OutcomeCreditHistoryReceiptV1 {
    pub run_id: StableId,
    pub episode_id: StableId,
    pub observed_witness: LedgerWitnessFrontier,
    pub state: OutcomeCreditHistoryStateV1,
    pub authority: AuthorityPosture,
}

/// Reconcile the existing two-event product path without a write or an invented
/// historical `now`. Every retained request, signature commitment, predecessor,
/// ledger binding and witness frontier must match. Conflicts or unreadable state
/// are errors, never converted into absence or a successful acknowledgement.
///
/// Revoked/expired records remain historical facts. This function does not say
/// that the run is still active, that its output was useful, or that the adapter
/// was the original caller. Current admission and FinalUse remain separate.
pub fn read_outcome_credit_history_v1(
    ledger: &LedgerWriter,
    request: OutcomeCreditHistoryRequestV1<'_>,
) -> Result<OutcomeCreditHistoryReceiptV1, ProductionLedgerError> {
    let closure = request.closure;
    validate_terminal_request(closure)
        .map_err(|_| ProductionLedgerError::Binding("historical terminal request"))?;
    if request.decision.record_id != closure.outcome.run_id
        || request.decision.episode_id != closure.outcome.outcome.episode_id
    {
        return Err(ProductionLedgerError::Binding(
            "historical run/episode request",
        ));
    }
    let witness = ledger.witness_frontier()?;
    let state = match ledger.historical_decision_receipt(
        request.decision_predecessor,
        request.decision,
        request.decision_evidence,
    )? {
        None => OutcomeCreditHistoryStateV1::DecisionAbsentRemainderUnknown,
        Some(decision) => {
            if decision.witness != witness {
                return Err(ProductionLedgerError::Binding("historical witness changed"));
            }
            match ledger.historical_outcome_receipt(
                closure.outcome.expected_ledger_head,
                &closure.outcome.outcome,
                &closure.outcome.evidence,
            )? {
                None => OutcomeCreditHistoryStateV1::OutcomeAbsentCreditUnknown { decision },
                Some(outcome) => {
                    if outcome.witness != witness
                        || outcome.ledger_binding_digest != decision.ledger_binding_digest
                        || outcome.append.sequence.get() <= decision.append.sequence.get()
                    {
                        return Err(ProductionLedgerError::Binding("historical outcome lineage"));
                    }
                    match ledger.historical_credit_batch_receipt_at_recorded_predecessor(
                        &closure.credit,
                        &closure.credit_evidence,
                    )? {
                        None => OutcomeCreditHistoryStateV1::OutcomeFoundRequestedCreditAbsent {
                            decision,
                            outcome,
                        },
                        Some(credit) => {
                            validate_historical_credit_lineage(&outcome, &credit)?;
                            OutcomeCreditHistoryStateV1::OutcomeAndCredit {
                                decision,
                                outcome,
                                credit,
                            }
                        }
                    }
                }
            }
        }
    };
    if ledger.witness_frontier()? != witness {
        return Err(ProductionLedgerError::Binding("historical witness changed"));
    }
    Ok(OutcomeCreditHistoryReceiptV1 {
        run_id: closure.outcome.run_id.clone(),
        episode_id: closure.outcome.outcome.episode_id.clone(),
        observed_witness: witness,
        state,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn validate_historical_credit_lineage(
    outcome: &HistoricalAppendReceiptV1,
    credit: &HistoricalAppendReceiptV1,
) -> Result<(), ProductionLedgerError> {
    if credit.witness != outcome.witness
        || credit.ledger_binding_digest != outcome.ledger_binding_digest
        || credit.append.sequence.get() <= outcome.append.sequence.get()
    {
        return Err(ProductionLedgerError::Binding("historical credit lineage"));
    }
    Ok(())
}

#[derive(Debug)]
pub enum OutcomeCreditClosureErrorV2 {
    Binding(&'static str),
    InvalidCredit(CausalV2Error),
    Outcome(ProductionLedgerError),
    Credit {
        outcome: AppendReceipt,
        error: ProductionLedgerError,
    },
}

impl fmt::Display for OutcomeCreditClosureErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for OutcomeCreditClosureErrorV2 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Binding(_) => None,
            Self::InvalidCredit(error) => Some(error),
            Self::Outcome(error) => Some(error),
            Self::Credit { error, .. } => Some(error),
        }
    }
}

/// Append one independently authenticated observed outcome after proving that
/// the run identity still names an active authenticated Decision for the same
/// episode. Corrections use the same operation with a correction predecessor.
pub fn append_observed_outcome_v2(
    ledger: &mut LedgerWriter,
    request: ObservedOutcomeRequestV2,
    now: u64,
) -> Result<AppendReceipt, OutcomeCreditClosureErrorV2> {
    if request.expected_ledger_head.is_zero() {
        return Err(OutcomeCreditClosureErrorV2::Binding(
            "missing decision/outcome predecessor",
        ));
    }
    ledger
        .verify_active_decision_binding(&request.run_id, &request.outcome.episode_id)
        .map_err(OutcomeCreditClosureErrorV2::Outcome)?;
    ledger
        .append_outcome(
            request.expected_ledger_head,
            request.outcome,
            &request.evidence,
            now,
        )
        .map_err(OutcomeCreditClosureErrorV2::Outcome)
}

/// Close a terminal learning episode with one authenticated terminal/corrected
/// Outcome followed by one authenticated conserved CreditBatch. Deterministic
/// request binding is checked before the first append. Signature/trust failure
/// on credit may occur after the outcome is durable; that partial commit is
/// returned explicitly and is safe to reconcile by retrying the same request.
pub fn append_outcome_credit_v2(
    ledger: &mut LedgerWriter,
    request: OutcomeCreditClosureRequestV2,
    now: u64,
) -> Result<OutcomeCreditClosureReceiptV2, OutcomeCreditClosureErrorV2> {
    validate_terminal_request(&request)?;
    // Reject malformed or nonconserved allocations before committing an Outcome.
    // This is structural validation only; the ledger still authenticates the
    // allocator and checks its independence against the actual durable facts.
    finalize_credit_batch(request.credit.clone(), now)
        .map_err(OutcomeCreditClosureErrorV2::InvalidCredit)?;
    let run_id = request.outcome.run_id.clone();
    let episode_id = request.outcome.outcome.episode_id.clone();

    let outcome_receipt = append_observed_outcome_v2(ledger, request.outcome, now)?;
    let credit_receipt = ledger
        .append_credit_batch_current(request.credit, &request.credit_evidence, now)
        .map_err(|error| OutcomeCreditClosureErrorV2::Credit {
            outcome: outcome_receipt.clone(),
            error,
        })?;

    let mut bytes = b"hepta.intelligence.outcome-credit-closure.v2\0".to_vec();
    push_id(&mut bytes, &run_id)?;
    push_id(&mut bytes, &episode_id)?;
    bytes.extend_from_slice(outcome_receipt.event_digest.as_array());
    bytes.extend_from_slice(outcome_receipt.chain_digest.as_array());
    bytes.extend_from_slice(credit_receipt.event_digest.as_array());
    bytes.extend_from_slice(credit_receipt.chain_digest.as_array());

    Ok(OutcomeCreditClosureReceiptV2 {
        run_id,
        episode_id,
        outcome: outcome_receipt,
        credit: credit_receipt,
        closure_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "outcome_credit_preflight_tests.rs"]
mod preflight_tests;

fn validate_terminal_request(
    request: &OutcomeCreditClosureRequestV2,
) -> Result<(), OutcomeCreditClosureErrorV2> {
    if request.outcome.expected_ledger_head.is_zero() {
        return Err(OutcomeCreditClosureErrorV2::Binding(
            "missing decision/outcome predecessor",
        ));
    }
    if request.outcome.outcome.watermark.terminality != OutcomeTerminalityV1::Terminal {
        return Err(OutcomeCreditClosureErrorV2::Binding("non-terminal outcome"));
    }
    let Some(terminal_value) = request.outcome.outcome.value else {
        return Err(OutcomeCreditClosureErrorV2::Binding("non-terminal outcome"));
    };
    if request.credit.episode_id != request.outcome.outcome.episode_id {
        return Err(OutcomeCreditClosureErrorV2::Binding("episode"));
    }
    if request.credit.outcome_id != request.outcome.outcome.outcome_id {
        return Err(OutcomeCreditClosureErrorV2::Binding("outcome"));
    }
    if request.credit.terminal_outcome != terminal_value {
        return Err(OutcomeCreditClosureErrorV2::Binding("terminal value"));
    }
    if !request.credit.finalized {
        return Err(OutcomeCreditClosureErrorV2::Binding("credit not finalized"));
    }
    Ok(())
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) -> Result<(), OutcomeCreditClosureErrorV2> {
    let raw = value.as_str().as_bytes();
    let length = u32::try_from(raw.len())
        .map_err(|_| OutcomeCreditClosureErrorV2::Binding("identifier length"))?;
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(raw);
    Ok(())
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
    use codex_hepta_learning_ledger::AppendDisposition;
    use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
    use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
    use codex_hepta_learning_ledger::CreditAllocationV1;
    use codex_hepta_learning_ledger::DurableLedger;
    use codex_hepta_learning_ledger::DurableLedgerError;
    use codex_hepta_learning_ledger::HistoricalAppendStateV1;
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
    use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
    use codex_hepta_learning_ledger::LearningTrustDistributionV1;
    use codex_hepta_learning_ledger::LearningTrustRootV1;
    use codex_hepta_learning_ledger::LedgerRecovery;
    use codex_hepta_learning_ledger::LedgerSnapshot;
    use codex_hepta_learning_ledger::LedgerWitnessStore;
    use codex_hepta_learning_ledger::OutcomeWatermarkV1;
    use codex_hepta_learning_ledger::ProductionDecisionV2;
    use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
    use codex_hepta_learning_ledger::TrustedLearningSignerV1;
    use codex_hepta_learning_ledger::activate_learning_trust;
    use codex_hepta_learning_ledger::candidate_ids_digest_v2;
    use codex_hepta_learning_ledger::candidate_order_digest_v2;
    use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
    use codex_hepta_learning_ledger::decision_signing_payload_v2;
    use codex_hepta_learning_ledger::finalize_credit_batch;
    use codex_hepta_learning_ledger::outcome_signing_payload_v2;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::ProbabilityQ32;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use pretty_assertions::assert_eq;
    use std::fs::File;
    use std::fs::OpenOptions;
    use std::path::PathBuf;

    pub(crate) fn id(value: &str) -> StableId {
        StableId::new(value.to_owned()).expect("fixture id")
    }

    pub(crate) fn digest(value: &str) -> Digest32 {
        Digest32::of_bytes(value.as_bytes())
    }

    fn trusted(
        name: &str,
        controller: &str,
        seed: u8,
        role: LearningEvidenceRoleV1,
    ) -> TrustedLearningSignerV1 {
        let key = SigningKey::from_bytes(&[seed; 32]);
        TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(&format!("{name}-credential")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("scope"),
                authority_epoch: 7,
                authenticated_at: 10,
                expires_at: 100,
            },
            controller_id: id(controller),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        }
    }

    fn trust() -> LearningEvidenceTrustV1 {
        LearningEvidenceTrustV1 {
            scope_digest: digest("scope"),
            objective_digest: digest("objective"),
            authority_epoch: 7,
            signers: vec![
                trusted(
                    "generator",
                    "generator-controller",
                    1,
                    LearningEvidenceRoleV1::Generator,
                ),
                trusted(
                    "observer",
                    "observer-controller",
                    2,
                    LearningEvidenceRoleV1::Observer,
                ),
                trusted(
                    "allocator",
                    "allocator-controller",
                    3,
                    LearningEvidenceRoleV1::CreditAllocator,
                ),
            ],
        }
    }

    pub(crate) fn principal(name: &str) -> AuthenticatedPrincipalV1 {
        trust()
            .signers
            .into_iter()
            .find(|signer| signer.principal.principal_id == id(name))
            .expect("principal")
            .principal
    }

    fn activated_trust() -> ActivatedLearningTrustV1 {
        let root_key = SigningKey::from_bytes(&[99; 32]);
        let root = LearningTrustRootV1 {
            root_id: id("learning-root"),
            scope_digest: digest("scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: 1,
            expires_at: 200,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("trust-distribution"),
                generation: 1,
                effective_at: 20,
                trust: trust(),
            },
            root_id: root.root_id.clone(),
            issued_at: 15,
            expires_at: 90,
            signature: [0; 64],
        };
        signed.signature = root_key
            .sign(&signed.signing_bytes().expect("trust payload"))
            .to_bytes();
        activate_learning_trust(&root, signed, None, 50).expect("activated trust")
    }

    fn seed(name: &str) -> u8 {
        match name {
            "generator" => 1,
            "observer" => 2,
            "allocator" => 3,
            _ => panic!("unknown signer"),
        }
    }

    pub(crate) fn sign(
        verifier: &LearningEvidenceVerifierV1,
        name: &str,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> SignedLearningEvidenceV1 {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("evidence-{name}-{}", Digest32::of_bytes(payload))),
            principal_id: id(name),
            role,
            trust_digest: verifier.trust_digest(),
            scope_digest: digest("scope"),
            objective_digest: digest("objective"),
            authority_epoch: 7,
            issued_at: 20,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = SigningKey::from_bytes(&[seed(name); 32])
            .sign(&evidence.signing_bytes())
            .to_bytes();
        evidence
    }

    pub(crate) struct Fixture {
        _temp: tempfile::TempDir,
        ledger_path: PathBuf,
        witness_path: PathBuf,
    }

    impl Fixture {
        pub(crate) fn new() -> Self {
            let temp = tempfile::tempdir().expect("tempdir");
            let ledger_path = temp.path().join("ledger");
            let witness_path = temp.path().join("witness");
            File::create(&ledger_path).expect("ledger file");
            File::create(&witness_path).expect("witness file");
            Self {
                _temp: temp,
                ledger_path,
                witness_path,
            }
        }

        fn open(path: &PathBuf) -> File {
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(path)
                .expect("open fixture")
        }

        fn directory(&self) -> File {
            #[cfg(windows)]
            {
                use std::os::windows::fs::OpenOptionsExt;
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .custom_flags(0x0200_0000 | 0x0020_0000) // BACKUP_SEMANTICS | OPEN_REPARSE_POINT
                    .open(self._temp.path())
                    .unwrap_or_else(|err| panic!("open outcome credit directory: {err}"))
            }
            #[cfg(not(windows))]
            {
                File::open(self._temp.path())
                    .unwrap_or_else(|err| panic!("open outcome credit directory: {err}"))
            }
        }

        pub(crate) fn writer(&self) -> LedgerWriter {
            let binding = digest("production-ledger-binding");
            let ledger =
                DurableLedger::create(Self::open(&self.ledger_path), binding, 32).expect("ledger");
            let witness = LedgerWitnessStore::create(Self::open(&self.witness_path), binding)
                .expect("witness");
            let ledger_directory = self.directory();
            let witness_directory = self.directory();
            LedgerWriter::from_durable(
                ledger,
                witness,
                activated_trust(),
                &ledger_directory,
                &witness_directory,
            )
            .expect("writer")
        }
    }

    fn history_request<'a>(
        original_decision: &'a ProductionDecisionV2,
        decision_evidence: &'a SignedLearningEvidenceV1,
        closure: &'a OutcomeCreditClosureRequestV2,
    ) -> OutcomeCreditHistoryRequestV1<'a> {
        OutcomeCreditHistoryRequestV1 {
            decision_predecessor: Digest32::ZERO,
            decision: original_decision,
            decision_evidence,
            closure,
        }
    }

    fn history_persistent_state(
        _fixture: &Fixture,
        writer: &mut LedgerWriter,
    ) -> (Vec<u8>, Vec<u8>, LedgerSnapshot) {
        let (ledger, witness) = writer
            .durable_file_bytes_for_qualification()
            .expect("same locked owner bytes");
        (ledger, witness, writer.snapshot().expect("ledger snapshot"))
    }

    enum WitnessAccess {
        ReadWrite,
        #[cfg(unix)]
        ReadOnly,
    }

    fn reopen_history_writer(fixture: &Fixture, access: WitnessAccess) -> LedgerWriter {
        let binding = digest("production-ledger-binding");
        let file = match access {
            WitnessAccess::ReadWrite => Fixture::open(&fixture.witness_path),
            #[cfg(unix)]
            WitnessAccess::ReadOnly => File::open(&fixture.witness_path).expect("readonly witness"),
        };
        let witness = LedgerWitnessStore::recover(file, binding).expect("recover witness");
        let frontier = witness.frontier().expect("witness frontier");
        let recovery = if frontier.anchor.sequence == 0 {
            LedgerRecovery::Unacknowledged
        } else {
            LedgerRecovery::Acknowledged(frontier.anchor)
        };
        let ledger = DurableLedger::recover(
            Fixture::open(&fixture.ledger_path),
            binding,
            /*max_records*/ 32,
            recovery,
        )
        .expect("recover ledger");
        let directory = fixture.directory();
        LedgerWriter::from_durable(ledger, witness, activated_trust(), &directory, &directory)
            .expect("recover existing owner")
    }

    pub(crate) fn decision() -> ProductionDecisionV2 {
        let candidates = vec![id("action"), id("abstain")];
        ProductionDecisionV2 {
            record_id: id("run-v2"),
            episode_id: id("episode-v2"),
            run_snapshot_digest: digest("run-snapshot"),
            objective_digest: digest("objective"),
            policy_digest: digest("policy"),
            candidate_ids: candidates.clone(),
            selected_candidate_id: id("action"),
            selected_propensity: ProbabilityQ32::ONE,
            completeness: CandidateSetCompletenessReceiptV1 {
                set_id: id("candidate-set"),
                state_digest: digest("state"),
                generator_id: id("generator"),
                generator_code_digest: digest("generator-code"),
                grammar_digest: digest("grammar"),
                hard_filter_digest: digest("hard-filter"),
                truncation_digest: digest("truncation"),
                candidates_digest: candidate_ids_digest_v2(&candidates),
                candidate_count: 2,
                omitted_count_bound: 0,
                canonical_order_digest: candidate_order_digest_v2(&candidates),
                complete_for_generator: true,
            },
            support_digest: digest("decision-support"),
        }
    }

    pub(super) fn append_decision(writer: &mut LedgerWriter) -> AppendReceipt {
        let request = decision();
        let payload = decision_signing_payload_v2(&request).expect("decision payload");
        let evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &payload,
        );
        writer
            .append_decision(Digest32::ZERO, request, &evidence, 50)
            .expect("decision")
    }

    pub(crate) fn outcome(
        record_id: &str,
        outcome_id: &str,
        predecessor: Option<&str>,
        value: i64,
    ) -> AuthenticatedOutcomeV1 {
        AuthenticatedOutcomeV1 {
            record_id: id(record_id),
            outcome_id: id(outcome_id),
            episode_id: id("episode-v2"),
            observer: principal("observer"),
            observed_at: Some(40),
            value: Some(FixedQ32::from_raw(value)),
            unit_profile_digest: digest("reward-unit"),
            support_digest: digest("outcome-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: 45,
                expected_delay_profile_digest: digest("delay-profile"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: predecessor.map(id),
                finalized_at: Some(46),
            },
        }
    }

    pub(crate) fn observed_request(
        writer: &LedgerWriter,
        expected: Digest32,
        value: AuthenticatedOutcomeV1,
    ) -> ObservedOutcomeRequestV2 {
        let payload = outcome_signing_payload_v2(&value);
        let evidence = sign(
            writer.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &payload,
        );
        ObservedOutcomeRequestV2 {
            run_id: id("run-v2"),
            expected_ledger_head: expected,
            outcome: value,
            evidence,
        }
    }

    pub(super) fn credit(outcome_id: &str, value: i64) -> CreditAllocationBatchV1 {
        CreditAllocationBatchV1 {
            batch_id: id(&format!("credit-{outcome_id}")),
            episode_id: id("episode-v2"),
            outcome_id: id(outcome_id),
            allocator: principal("allocator"),
            terminal_outcome: FixedQ32::from_raw(value),
            allocations: vec![CreditAllocationV1 {
                target_id: id("artifact-a"),
                credit: FixedQ32::from_raw(value),
            }],
            conservation_residual: FixedQ32::ZERO,
            support_digest: digest("credit-support"),
            finalized: true,
        }
    }

    pub(super) fn closure_request(
        writer: &LedgerWriter,
        expected: Digest32,
        outcome: AuthenticatedOutcomeV1,
        credit: CreditAllocationBatchV1,
    ) -> OutcomeCreditClosureRequestV2 {
        let observed = observed_request(writer, expected, outcome);
        let batch_digest = finalize_credit_batch(credit.clone(), 50)
            .expect("credit finalize")
            .batch_digest;
        let payload = credit_batch_signing_payload_v2(&credit, batch_digest);
        let evidence = sign(
            writer.verifier(),
            "allocator",
            LearningEvidenceRoleV1::CreditAllocator,
            &payload,
        );
        OutcomeCreditClosureRequestV2 {
            outcome: observed,
            credit,
            credit_evidence: evidence,
        }
    }

    #[test]
    fn historical_closure_distinguishes_absence_partial_and_complete_without_writes() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let original_decision = decision();
        let decision_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&original_decision).expect("decision payload"),
        );
        let mut request = closure_request(
            &writer,
            digest("original-predecessor-not-observed-yet"),
            outcome(
                "history-outcome",
                "history-terminal",
                None,
                /*value*/ 100,
            ),
            credit("history-terminal", /*value*/ 100),
        );
        let before = history_persistent_state(&fixture, &mut writer);
        let absent = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("absence is an observation");
        assert_eq!(
            absent.state,
            OutcomeCreditHistoryStateV1::DecisionAbsentRemainderUnknown
        );
        assert_eq!(absent.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);

        let decision_receipt = writer
            .append_decision(
                Digest32::ZERO,
                original_decision.clone(),
                &decision_evidence,
                /*now*/ 50,
            )
            .expect("admit original decision");
        request.outcome.expected_ledger_head = decision_receipt.chain_digest;
        let before = history_persistent_state(&fixture, &mut writer);
        let absent = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("no outcome yet");
        assert!(matches!(
            absent.state,
            OutcomeCreditHistoryStateV1::OutcomeAbsentCreditUnknown { .. }
        ));
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);

        append_observed_outcome_v2(&mut writer, request.outcome.clone(), /*now*/ 50)
            .expect("only original outcome is durable");
        let before = history_persistent_state(&fixture, &mut writer);
        let partial = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("partial history");
        assert!(matches!(
            partial.state,
            OutcomeCreditHistoryStateV1::OutcomeFoundRequestedCreditAbsent { .. }
        ));
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);

        append_outcome_credit_v2(&mut writer, request.clone(), /*now*/ 50)
            .expect("existing product writer completes the exact two-event request");
        let before = history_persistent_state(&fixture, &mut writer);
        let complete = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("complete history");
        assert!(matches!(
            complete.state,
            OutcomeCreditHistoryStateV1::OutcomeAndCredit { .. }
        ));
        assert_eq!(complete.authority, AuthorityPosture::DENY_ALL);
        assert!(append_outcome_credit_v2(&mut writer, request.clone(), /*now*/ 101).is_err());
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        drop(writer);
        let mut writer = reopen_history_writer(&fixture, WitnessAccess::ReadWrite);
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        assert_eq!(
            read_outcome_credit_history_v1(
                &writer,
                history_request(&original_decision, &decision_evidence, &request),
            )
            .expect("same exact history after cold owner reopen"),
            complete,
        );
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
    }

    #[test]
    fn historical_closure_rejects_relabelled_or_conflicting_original_inputs() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let original_decision = decision();
        let decision_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&original_decision).expect("decision payload"),
        );
        let decision_receipt = writer
            .append_decision(
                Digest32::ZERO,
                original_decision.clone(),
                &decision_evidence,
                /*now*/ 50,
            )
            .expect("decision");
        let request = closure_request(
            &writer,
            decision_receipt.chain_digest,
            outcome(
                "history-outcome",
                "history-terminal",
                None,
                /*value*/ 100,
            ),
            credit("history-terminal", /*value*/ 100),
        );
        append_outcome_credit_v2(&mut writer, request.clone(), /*now*/ 50).expect("closure");
        let before = history_persistent_state(&fixture, &mut writer);
        let mut wrong_run = request.clone();
        wrong_run.outcome.run_id = id("different-run");
        let mut wrong_predecessor = request.clone();
        wrong_predecessor.outcome.expected_ledger_head = digest("different-predecessor");
        let mut changed_credit = request.clone();
        changed_credit.credit.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 101);
        changed_credit.credit.conservation_residual = FixedQ32::from_raw(/*raw*/ -1);
        let mut changed_evidence = request.clone();
        changed_evidence.credit_evidence.signature[0] ^= 1;
        for conflicting in [
            wrong_run,
            wrong_predecessor,
            changed_credit,
            changed_evidence,
        ] {
            assert!(
                read_outcome_credit_history_v1(
                    &writer,
                    history_request(&original_decision, &decision_evidence, &conflicting),
                )
                .is_err()
            );
            assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        }
        let mut relabelled_decision = original_decision;
        relabelled_decision.support_digest = digest("different-original-decision");
        assert!(
            read_outcome_credit_history_v1(
                &writer,
                history_request(&relabelled_decision, &decision_evidence, &request),
            )
            .is_err()
        );
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
    }

    #[cfg(unix)]
    #[test]
    fn historical_closure_preserves_credit_commit_and_unacknowledged_witness() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let original_decision = decision();
        let decision_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&original_decision).expect("decision payload"),
        );
        let decision_receipt = writer
            .append_decision(
                Digest32::ZERO,
                original_decision.clone(),
                &decision_evidence,
                /*now*/ 50,
            )
            .expect("decision");
        let request = closure_request(
            &writer,
            decision_receipt.chain_digest,
            outcome(
                "history-outcome",
                "history-terminal",
                None,
                /*value*/ 100,
            ),
            credit("history-terminal", /*value*/ 100),
        );
        append_observed_outcome_v2(&mut writer, request.outcome.clone(), /*now*/ 50)
            .expect("acknowledged outcome");
        drop(writer);
        let mut writer = reopen_history_writer(&fixture, WitnessAccess::ReadOnly);
        assert!(matches!(
            append_outcome_credit_v2(&mut writer, request.clone(), /*now*/ 50),
            Err(OutcomeCreditClosureErrorV2::Credit {
                error: ProductionLedgerError::IndeterminateAfterLedgerCommit { .. },
                ..
            })
        ));
        let before = history_persistent_state(&fixture, &mut writer);
        assert!(matches!(
            read_outcome_credit_history_v1(
                &writer,
                history_request(&original_decision, &decision_evidence, &request),
            ),
            Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
        ));
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        drop(writer);
        let mut writer = reopen_history_writer(&fixture, WitnessAccess::ReadWrite);
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        let history = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("read existing unacknowledged credit after recovery");
        let OutcomeCreditHistoryStateV1::OutcomeAndCredit {
            outcome, credit, ..
        } = history.state
        else {
            panic!("both original events must be retained");
        };
        assert_eq!(
            (
                outcome.state,
                credit.state,
                history.observed_witness.anchor.sequence,
                history.authority
            ),
            (
                HistoricalAppendStateV1::WitnessAcknowledged,
                HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
                2,
                AuthorityPosture::DENY_ALL
            ),
        );
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        assert_eq!(
            writer
                .witness_frontier()
                .expect("unchanged witness")
                .anchor
                .sequence,
            2
        );
    }

    #[test]
    fn historical_closure_missing_requested_id_does_not_deny_another_committed_batch() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let original_decision = decision();
        let decision_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&original_decision).expect("decision payload"),
        );
        let decision_receipt = writer
            .append_decision(
                Digest32::ZERO,
                original_decision.clone(),
                &decision_evidence,
                /*now*/ 50,
            )
            .expect("decision");
        let request = closure_request(
            &writer,
            decision_receipt.chain_digest,
            outcome(
                "history-outcome",
                "history-terminal",
                None,
                /*value*/ 100,
            ),
            credit("history-terminal", /*value*/ 100),
        );
        let mut other_batch = request.credit.clone();
        other_batch.batch_id = id("different-batch-already-committed");
        let other_request = closure_request(
            &writer,
            decision_receipt.chain_digest,
            request.outcome.outcome.clone(),
            other_batch,
        );
        let committed = append_outcome_credit_v2(&mut writer, other_request, /*now*/ 50)
            .expect("ordinary authorized commit under a different batch ID");
        let records = writer.records().expect("retained facts");
        assert_eq!(records.len(), 3);
        assert_eq!(
            records.last().expect("credit record").chain_digest,
            committed.credit.chain_digest
        );
        let before = history_persistent_state(&fixture, &mut writer);
        let history = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("only the requested batch ID is missing");
        assert!(matches!(
            history.state,
            OutcomeCreditHistoryStateV1::OutcomeFoundRequestedCreditAbsent { .. }
        ));
        assert_eq!(history.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(history.observed_witness.anchor.sequence, 3);
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        assert_eq!(writer.records().expect("facts after read"), records);
    }

    #[test]
    fn historical_closure_uses_recorded_credit_predecessor_across_unrelated_facts() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let original_decision = decision();
        let decision_evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&original_decision).expect("decision payload"),
        );
        let admitted = writer
            .append_decision(
                Digest32::ZERO,
                original_decision.clone(),
                &decision_evidence,
                50,
            )
            .expect("original decision");
        let request = closure_request(
            &writer,
            admitted.chain_digest,
            outcome("history-outcome", "history-terminal", None, 100),
            credit("history-terminal", 100),
        );
        let observed = append_observed_outcome_v2(&mut writer, request.outcome.clone(), 50)
            .expect("original outcome before unrelated progress");
        let mut unrelated = decision();
        unrelated.record_id = id("unrelated-history-run");
        unrelated.episode_id = id("unrelated-history-episode");
        let evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&unrelated).expect("unrelated decision payload"),
        );
        let intervening = writer
            .append_decision(observed.chain_digest, unrelated, &evidence, 50)
            .expect("normal unrelated fact");
        let closed = append_outcome_credit_v2(&mut writer, request.clone(), 50)
            .expect("current product path completes credit after unrelated progress");
        assert_eq!(closed.outcome.sequence.get(), 2);
        assert_eq!(closed.credit.sequence.get(), 4);
        let before = history_persistent_state(&fixture, &mut writer);
        let history = read_outcome_credit_history_v1(
            &writer,
            history_request(&original_decision, &decision_evidence, &request),
        )
        .expect("exact nonadjacent history");
        let OutcomeCreditHistoryStateV1::OutcomeAndCredit {
            decision,
            outcome,
            credit,
        } = &history.state
        else {
            panic!("all three original facts remain");
        };
        assert_eq!(credit.append.chain_digest, closed.credit.chain_digest);
        assert_eq!(credit.witness, history.observed_witness);
        assert_eq!(history.authority, AuthorityPosture::DENY_ALL);
        assert!(
            writer
                .historical_credit_batch_receipt(
                    observed.chain_digest,
                    &request.credit,
                    &request.credit_evidence,
                )
                .is_err()
        );
        assert_eq!(
            writer
                .historical_credit_batch_receipt(
                    intervening.chain_digest,
                    &request.credit,
                    &request.credit_evidence,
                )
                .expect("explicit original predecessor still matches"),
            Some(credit.clone()),
        );
        let mut wrong_outcome = request.clone();
        wrong_outcome.credit.outcome_id = id("different-terminal-outcome");
        assert!(
            read_outcome_credit_history_v1(
                &writer,
                history_request(&original_decision, &decision_evidence, &wrong_outcome),
            )
            .is_err()
        );
        let mut wrong_witness = credit.clone();
        wrong_witness.witness.anchor.chain_digest = digest("different-witness");
        assert!(validate_historical_credit_lineage(outcome, &wrong_witness).is_err());
        let mut wrong_binding = credit.clone();
        wrong_binding.ledger_binding_digest = digest("different-ledger");
        assert!(validate_historical_credit_lineage(outcome, &wrong_binding).is_err());
        for sequence in [outcome.append.sequence, decision.append.sequence] {
            let mut not_after = credit.clone();
            not_after.append.sequence = sequence;
            assert!(validate_historical_credit_lineage(outcome, &not_after).is_err());
        }
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        drop(writer);
        let mut writer = reopen_history_writer(&fixture, WitnessAccess::ReadWrite);
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
        assert_eq!(
            read_outcome_credit_history_v1(
                &writer,
                history_request(&original_decision, &decision_evidence, &request),
            )
            .expect("same original nonadjacent history after cold reopen"),
            history,
        );
        assert_eq!(history_persistent_state(&fixture, &mut writer), before);
    }

    #[test]
    fn product_path_records_outcome_correction_then_conserved_credit() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let decision = append_decision(&mut writer);

        let initial = outcome("outcome-record-1", "outcome-1", None, 100);
        let initial_request = observed_request(&writer, decision.chain_digest, initial);
        let first =
            append_observed_outcome_v2(&mut writer, initial_request, 50).expect("initial outcome");

        let corrected = outcome("outcome-record-2", "outcome-2", Some("outcome-1"), 120);
        let request = closure_request(
            &writer,
            first.chain_digest,
            corrected,
            credit("outcome-2", 120),
        );
        let receipt = append_outcome_credit_v2(&mut writer, request.clone(), 50)
            .expect("corrected terminal closure");
        assert_eq!(receipt.outcome.disposition, AppendDisposition::Appended);
        assert_eq!(receipt.credit.disposition, AppendDisposition::Appended);
        assert!(!receipt.authority.grants_any());
        assert_eq!(
            writer.witness_frontier().expect("frontier").anchor.sequence,
            4
        );

        let replay = append_outcome_credit_v2(&mut writer, request, 50).expect("replay");
        assert_eq!(
            replay.outcome.disposition,
            AppendDisposition::IdempotentReplay
        );
        assert_eq!(
            replay.credit.disposition,
            AppendDisposition::IdempotentReplay
        );
        assert_eq!(replay.closure_digest, receipt.closure_digest);
    }

    #[test]
    fn credit_failure_preserves_outcome_for_exact_reconciliation() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let decision = append_decision(&mut writer);
        let terminal = outcome("outcome-record-1", "outcome-1", None, 100);
        let mut request = closure_request(
            &writer,
            decision.chain_digest,
            terminal,
            credit("outcome-1", 100),
        );
        request.credit_evidence.signature[0] ^= 0x80;
        let error = append_outcome_credit_v2(&mut writer, request.clone(), 50)
            .expect_err("credit signature must fail");
        let committed = match error {
            OutcomeCreditClosureErrorV2::Credit { outcome, .. } => outcome,
            other => panic!("expected partial credit failure, got {other:?}"),
        };
        assert_eq!(committed.disposition, AppendDisposition::Appended);
        assert_eq!(
            writer.witness_frontier().expect("frontier").anchor.sequence,
            2
        );

        let batch_digest = finalize_credit_batch(request.credit.clone(), 50)
            .expect("credit finalize")
            .batch_digest;
        let payload = credit_batch_signing_payload_v2(&request.credit, batch_digest);
        request.credit_evidence = sign(
            writer.verifier(),
            "allocator",
            LearningEvidenceRoleV1::CreditAllocator,
            &payload,
        );
        let reconciled = append_outcome_credit_v2(&mut writer, request, 50)
            .expect("reconcile exact outcome then credit");
        assert_eq!(
            reconciled.outcome.disposition,
            AppendDisposition::IdempotentReplay
        );
        assert_eq!(reconciled.credit.disposition, AppendDisposition::Appended);
        assert_eq!(
            writer.witness_frontier().expect("frontier").anchor.sequence,
            3
        );
    }

    #[test]
    fn run_episode_mismatch_rejects_before_any_outcome_append() {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        let decision = append_decision(&mut writer);
        let terminal = outcome("outcome-record-1", "outcome-1", None, 100);
        let mut observed = observed_request(&writer, decision.chain_digest, terminal);
        observed.run_id = id("different-run");

        assert!(matches!(
            append_observed_outcome_v2(&mut writer, observed, 50),
            Err(OutcomeCreditClosureErrorV2::Outcome(
                ProductionLedgerError::Binding("active decision run/episode binding")
            ))
        ));
        assert_eq!(
            writer.witness_frontier().expect("frontier").anchor.sequence,
            1
        );
    }
}
