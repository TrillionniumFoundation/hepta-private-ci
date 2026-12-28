//! Independent Observer fixture; physical completion remains censored usefulness.
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::native_app_server::NativeRunOutput;
use codex_hepta_infer_worker_host::native_app_server::NativeTerminalObserverV1;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use tokio::sync::Notify;

use super::owners::Signing;
use super::owners::digest;
use super::owners::id;
use super::owners::{self};

pub(super) enum ObserverMode {
    Censored,
    NeverReturns,
    /// Independent deterministic evaluation target for this test only. Physical
    /// completion alone still follows the unchanged Censored profile.
    /// A same-domain controlled Memory choice, tied to the original signed
    /// Decision. This is observed fixture task reward, not population utility.
    ExactContextChoiceFixture {
        expected: String,
        decision_record_id: codex_hepta_types::StableId,
        decision_support_digest: Digest32,
        value: FixedQ32,
    },
    ExactOutputFixture {
        expected: &'static str,
        value: FixedQ32,
    },
}

pub(super) struct Observer {
    signing: Arc<Signing>,
    mode: ObserverMode,
    pub entered: Notify,
    pub calls: AtomicUsize,
    pub active: AtomicBool,
    pub signed: AtomicBool,
    pub intent: Mutex<Option<NativeTerminalAppendIntentV1>>,
}

impl Observer {
    pub fn new(signing: Arc<Signing>, mode: ObserverMode) -> Arc<Self> {
        Arc::new(Self {
            signing,
            mode,
            entered: Notify::new(),
            calls: AtomicUsize::new(0),
            active: AtomicBool::new(false),
            signed: AtomicBool::new(false),
            intent: Mutex::new(None),
        })
    }

    pub async fn attest_retrieval(
        &self,
        binding: &NativeRetrievalTerminalCaptureBindingV2,
        expected_predecessor: Digest32,
        output: &NativeRunOutput,
    ) -> Result<SignedNativeTerminalOutcomeV1, String> {
        // Reuse the original fixture's actual output/correlation checks and
        // censored Outcome. The v2 result is signed over the complete relation.
        let mut signed = self
            .attest(&binding.terminal, expected_predecessor, output)
            .await?;
        signed.outcome.support_digest = binding
            .outcome_support_digest()
            .map_err(|error| error.to_string())?;
        let now = owners::now_ms().map_err(|error| error.to_string())?;
        signed.outcome_evidence = self
            .signing
            .sign_until(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&signed.outcome),
                now + 15_000,
            )
            .map_err(|error| error.to_string())?;
        signed.relation_evidence = self
            .signing
            .sign_until(
                LearningEvidenceRoleV1::Observer,
                &native_retrieval_terminal_outcome_relation_payload_v2(binding, &signed.outcome)
                    .map_err(|error| error.to_string())?,
                now + 15_000,
            )
            .map_err(|error| error.to_string())?;
        *self
            .intent
            .lock()
            .map_err(|_| "fixture signed intent lock poisoned".to_string())? =
            Some(NativeTerminalAppendIntentV1 {
                predecessor: expected_predecessor,
                outcome: signed.outcome.clone(),
                evidence: signed.outcome_evidence.clone(),
            });
        Ok(signed)
    }
}

struct ActiveCall<'a>(&'a AtomicBool);
impl Drop for ActiveCall<'_> {
    fn drop(&mut self) {
        self.0.store(false, Ordering::SeqCst);
    }
}

impl NativeTerminalObserverV1 for Observer {
    fn attest<'a>(
        &'a self,
        binding: &'a NativeTerminalCaptureBindingV1,
        expected_predecessor: Digest32,
        output: &'a NativeRunOutput,
    ) -> Pin<Box<dyn Future<Output = Result<SignedNativeTerminalOutcomeV1, String>> + Send + 'a>>
    {
        Box::pin(async move {
            self.calls.fetch_add(1, Ordering::SeqCst);
            self.active.store(true, Ordering::SeqCst);
            let _active = ActiveCall(&self.active);
            self.entered.notify_one();
            assert_eq!(
                binding.observation.output_digest,
                Digest32::of_bytes(output.output.as_bytes())
            );
            assert_eq!(
                binding.observation.correlation_digest.to_string(),
                output
                    .codex_terminal_correlation_digest
                    .as_deref()
                    .ok_or("actual correlation")?
            );
            if matches!(self.mode, ObserverMode::NeverReturns) {
                std::future::pending::<()>().await;
            }
            let now = owners::now_ms().map_err(|error| error.to_string())?;
            let target = match &self.mode {
                ObserverMode::ExactOutputFixture { expected, value } => {
                    if output.output != *expected {
                        return Err("independent fixture output evaluation refused".into());
                    }
                    Some(*value)
                }
                ObserverMode::ExactContextChoiceFixture {
                    expected,
                    decision_record_id,
                    decision_support_digest,
                    value,
                } => {
                    if output.output != *expected
                        || binding.decision_record_id != *decision_record_id
                        || binding.decision_support_digest != *decision_support_digest
                    {
                        return Err("original Decision/physical Memory choice differs".into());
                    }
                    Some(*value)
                }
                ObserverMode::Censored | ObserverMode::NeverReturns => None,
            };
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{}.outcome-record", binding.observation.run_id))
                    .map_err(|error| error.to_string())?,
                outcome_id: id(&format!("{}.outcome", binding.observation.run_id))
                    .map_err(|error| error.to_string())?,
                episode_id: binding.observation.run_id.clone(),
                observer: self.signing.principals[1].clone(),
                observed_at: target.map(|_| now),
                value: target,
                unit_profile_digest: digest("capture.units"),
                support_digest: binding
                    .outcome_support_digest()
                    .map_err(|error| error.to_string())?,
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now,
                    expected_delay_profile_digest: digest("capture.delay"),
                    terminality: if target.is_some() {
                        OutcomeTerminalityV1::Terminal
                    } else {
                        OutcomeTerminalityV1::Censored
                    },
                    censoring_reason: if target.is_none() {
                        Some(
                            id("usefulness-not-independently-observed")
                                .map_err(|error| error.to_string())?,
                        )
                    } else {
                        None
                    },
                    correction_predecessor: None,
                    finalized_at: Some(now),
                },
            };
            let evidence = self
                .signing
                .sign_until(
                    LearningEvidenceRoleV1::Observer,
                    &outcome_signing_payload_v2(&outcome),
                    now + 15_000,
                )
                .map_err(|error| error.to_string())?;
            let relation_evidence = self
                .signing
                .sign_until(
                    LearningEvidenceRoleV1::Observer,
                    &native_terminal_outcome_relation_payload_v1(binding, &outcome)
                        .map_err(|error| error.to_string())?,
                    now + 15_000,
                )
                .map_err(|error| error.to_string())?;
            *self
                .intent
                .lock()
                .map_err(|_| "fixture signed intent lock poisoned".to_string())? =
                Some(NativeTerminalAppendIntentV1 {
                    predecessor: expected_predecessor,
                    outcome: outcome.clone(),
                    evidence: evidence.clone(),
                });
            self.signed.store(true, Ordering::SeqCst);
            Ok(SignedNativeTerminalOutcomeV1 {
                outcome,
                outcome_evidence: evidence,
                relation_evidence,
            })
        })
    }
}
