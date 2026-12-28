//! Opt-in resource owner for the existing prepaid point-clock ledger.
//! One private counter survives every Plan/Refine/Emit boundary. Actual payment,
//! authority and task execution remain the original owners' separate contracts.

use std::error::Error;
use std::fmt;
use std::mem::size_of;

use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::RiccatiLedgerAttemptV1;
use super::RiccatiLedgerClockV1;
use super::RiccatiLedgerCompletionV1;
use super::RiccatiLedgerErrorV1;
use super::RiccatiLedgerOriginV1;
use super::RiccatiLedgerPaymentV1;
use super::RiccatiLedgerPhaseV1;
use super::RiccatiPortfolioLedgerV1;
use crate::CountedPortfolioContextV1;
use crate::EpisodeCountedPortfolioTableV1;
use crate::F32PortfolioInputV1;
use crate::F32PortfolioSessionV1;
use crate::InformationChargeV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::NduPreferenceAdoptionErrorV1;
use crate::NduPreferenceAdoptionReceiptV1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::episode_work_meter::EpisodeWorkMeter;

#[path = "modality_portfolio_episode_preference.rs"]
mod preference;
pub use preference::EpisodePreferenceUseV1;

/// The original information journal admits at most 128 fixed-size records.
/// This allowance covers one bounded ledger scan/hash/update, not CPU seconds.
const LEDGER_STEP_WORK: u64 = 4096 + 128 * (size_of::<InformationChargeV1>() as u64 + 64);
/// Original F32 layout: total latent width <= 4096, i64 words, fixed four blocks.
/// Includes the F32 trial clone and its original owner trial clone.
const EVALUATION_COPY_WORK: u64 = 8 * 4096
    + size_of::<F32PortfolioSessionV1>() as u64
    + size_of::<crate::modality_portfolio::SessionV1>() as u64
    + 4096;

#[derive(Debug)]
pub enum EpisodePortfolioErrorV1 {
    Work(EpisodeWorkFailureV1),
    Ledger(RiccatiLedgerErrorV1),
    Preference(NduPreferenceAdoptionErrorV1),
}
impl fmt::Display for EpisodePortfolioErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for EpisodePortfolioErrorV1 {}

/// No mutable inner accessor, Clone, account setter, or spent-report importer.
/// Inspection values may be copied by the caller but are never read back as
/// authority, resource history or an admitted graph continuation.
#[derive(Debug)]
pub struct EpisodePortfolioLedgerV1 {
    inner: RiccatiPortfolioLedgerV1,
    counter: EpisodeCounter,
    rejected_receipt: Option<EpisodeRejectedReceiptV1>,
}

/// One already-returned observation rejected before another ledger admission,
/// or an already-completed preference adoption followed by account failure.
/// Stored by move in a preallocated bounded slot, without scanning or hashing.
/// Additional caller input after the first failure remains the caller's evidence.
#[derive(Debug)]
pub enum EpisodeRejectedReceiptV1 {
    EvaluationPayment(RiccatiLedgerPaymentV1),
    EvaluationClock(RiccatiLedgerClockV1),
    ServicePayment(RiccatiLedgerPaymentV1),
    Completion(RiccatiLedgerCompletionV1),
    UnknownEffect(Digest32),
    PreferenceAdoption(NduPreferenceAdoptionReceiptV1),
}

// A caught provider unwind must reject the shared account while the caller
// still retains the ledger. This guard does not roll back the original ledger,
// authority, prepaid costs or the provider's partially written evidence.
struct CallbackGuard {
    account: EpisodeWorkAccountV1,
    failure: &'static str,
    returned: bool,
}
impl CallbackGuard {
    fn new(account: &EpisodeWorkAccountV1, failure: &'static str) -> Self {
        Self {
            account: account.clone(),
            failure,
            returned: false,
        }
    }
}
impl Drop for CallbackGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer(self.failure));
        }
    }
}

impl EpisodePortfolioLedgerV1 {
    /// Initialization/model execution before this boundary remains in the
    /// original admitted prefix. This account covers this declared reasoning
    /// pipeline, not all arbitrary computation in the calling process.
    pub fn new(
        account: &EpisodeWorkAccountV1,
        session: F32PortfolioSessionV1,
        origin: RiccatiLedgerOriginV1,
    ) -> Result<Self, EpisodePortfolioErrorV1> {
        let mut counter = account.counter().map_err(EpisodePortfolioErrorV1::Work)?;
        counter
            .charge(LEDGER_STEP_WORK)
            .map_err(EpisodePortfolioErrorV1::Work)?;
        let inner = RiccatiPortfolioLedgerV1::new(session, origin).map_err(|error| {
            counter.reject(EpisodeWorkFailureV1::Consumer("ledger origin"));
            EpisodePortfolioErrorV1::Ledger(error)
        })?;
        Ok(Self {
            inner,
            counter,
            rejected_receipt: None,
        })
    }

    pub fn snapshot(&self) -> ModalityPortfolioSnapshotV1 {
        self.inner.snapshot()
    }
    pub fn phase(&self) -> RiccatiLedgerPhaseV1 {
        self.inner.phase()
    }
    pub fn pending(&self) -> Option<&RiccatiLedgerAttemptV1> {
        self.inner.pending()
    }
    pub fn history(&self) -> &[RiccatiLedgerAttemptV1] {
        self.inner.history()
    }
    pub fn known_paid_cost(&self) -> Option<FixedQ32> {
        self.inner.known_paid_cost()
    }
    pub fn last_committed_clock(&self) -> u8 {
        self.inner.last_committed_clock()
    }
    pub fn local_spent_units(&self) -> u64 {
        self.counter.spent()
    }
    pub fn rejected_receipt(&self) -> Option<&EpisodeRejectedReceiptV1> {
        self.rejected_receipt.as_ref()
    }
    pub fn latents(&self) -> &[crate::F32PortfolioLatentV1; 4] {
        self.inner.latents()
    }
    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.inner.output_digests()
    }
    pub fn journal(&self) -> &crate::InformationCostJournalV1 {
        self.inner.journal()
    }
    pub fn valuation_context(&self) -> Result<&CountedPortfolioContextV1, RiccatiLedgerErrorV1> {
        self.inner.valuation_context()
    }

    fn begin(&mut self, units: u64) -> Result<(), EpisodePortfolioErrorV1> {
        self.counter
            .charge(units)
            .map_err(EpisodePortfolioErrorV1::Work)
    }

    fn complete<T>(
        &mut self,
        result: Result<T, RiccatiLedgerErrorV1>,
        stage: &'static str,
    ) -> Result<T, EpisodePortfolioErrorV1> {
        let value = result.map_err(|error| {
            self.counter.reject(EpisodeWorkFailureV1::Consumer(stage));
            EpisodePortfolioErrorV1::Ledger(error)
        })?;
        // An already-admitted operation may finish after another scope failed.
        // Keep its actual return in the original ledger; do not admit new work.
        self.counter
            .checkpoint()
            .map_err(EpisodePortfolioErrorV1::Work)?;
        Ok(value)
    }

    pub fn reserve_evaluation(
        &mut self,
        expected: ModalityPortfolioSnapshotV1,
        intent: Digest32,
        fee_upper: FixedQ32,
        projected_clock: u8,
    ) -> Result<Digest32, EpisodePortfolioErrorV1> {
        self.begin(LEDGER_STEP_WORK)?;
        let result = self
            .inner
            .reserve_evaluation(expected, intent, fee_upper, projected_clock);
        self.complete(result, "reserve evaluation")
    }

    pub fn record_evaluation_payment(
        &mut self,
        payment: RiccatiLedgerPaymentV1,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        if let Err(error) = self.begin(LEDGER_STEP_WORK) {
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::EvaluationPayment(payment));
            return Err(error);
        }
        let result = self.inner.record_evaluation_payment(payment);
        self.complete(result, "evaluation payment")
    }

    pub fn evaluate(
        &mut self,
        model: &JointWorldModelV1,
        table: &EpisodeCountedPortfolioTableV1,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        self.begin(LEDGER_STEP_WORK)?;
        if !table.belongs_to(self.counter.account()) {
            let error = self.counter.reject(EpisodeWorkFailureV1::CounterBinding);
            return Err(EpisodePortfolioErrorV1::Work(error));
        }
        self.begin(EVALUATION_COPY_WORK)?;
        let initial = self.inner.pending().map_or(0, |p| p.work.cumulative_units);
        let mut meter = EpisodeWorkMeter::new(&mut self.counter, initial).map_err(meter_error)?;
        let result = self
            .inner
            .evaluate_metered(model, table.table(), &mut meter);
        self.complete(result, "complete counted menu")?;
        if let Err(error) = self.counter.checkpoint() {
            // The completed menu and proposed trial remain retained. The actual
            // task owner has not crossed confirm_evaluation's commit point.
            self.inner
                .block("episode work failed after retained numerical return");
            return Err(EpisodePortfolioErrorV1::Work(error));
        }
        Ok(())
    }

    pub fn confirm_evaluation(
        &mut self,
        observed: RiccatiLedgerClockV1,
    ) -> Result<Digest32, EpisodePortfolioErrorV1> {
        if let Err(error) = self.begin(LEDGER_STEP_WORK) {
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::EvaluationClock(observed));
            return Err(error);
        }
        let result = self.inner.confirm_evaluation(observed);
        self.complete(result, "evaluation clock")
    }

    pub fn record_service_payment(
        &mut self,
        payment: RiccatiLedgerPaymentV1,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        if let Err(error) = self.begin(LEDGER_STEP_WORK) {
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::ServicePayment(payment));
            return Err(error);
        }
        let result = self.inner.record_service_payment(payment);
        self.complete(result, "service payment")
    }

    /// The account covers this wrapper's bounded structural dispatch. The
    /// original encoder's admitted MACs and real host work are separate; neither
    /// is priced by these structural units. No model execution is hidden here.
    pub fn run_refinement<D: SharedEncoderDriver>(
        &mut self,
        encoder: &mut SharedEncoderOwnerV1<D>,
        input: F32PortfolioInputV1<'_>,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        self.begin(LEDGER_STEP_WORK)?;
        let mut guard = CallbackGuard::new(self.counter.account(), "unwound ledger refinement");
        let result = self.inner.run_refinement(encoder, input);
        let result = self.complete(result, "refinement return");
        guard.returned = true;
        result
    }

    pub fn begin_output(&mut self) -> Result<(), EpisodePortfolioErrorV1> {
        self.begin(LEDGER_STEP_WORK)?;
        let result = self.inner.begin_output();
        self.complete(result, "output intent")
    }

    pub fn record_outputs(&mut self, outputs: [&[u8]; 4]) -> Result<(), EpisodePortfolioErrorV1> {
        self.begin(LEDGER_STEP_WORK)?;
        if outputs.iter().any(|bytes| bytes.len() > 1 << 20) {
            self.counter
                .reject(EpisodeWorkFailureV1::Consumer("output shape"));
            return Err(EpisodePortfolioErrorV1::Ledger(
                RiccatiLedgerErrorV1::Binding,
            ));
        }
        let bytes = outputs.iter().map(|b| b.len() as u64).sum();
        self.begin(bytes)?;
        let result = self.inner.record_outputs(outputs);
        self.complete(result, "output bytes")
    }

    pub fn confirm_service(
        &mut self,
        observed: RiccatiLedgerCompletionV1,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        if let Err(error) = self.begin(LEDGER_STEP_WORK) {
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::Completion(observed));
            return Err(error);
        }
        let result = self.inner.confirm_service(observed);
        self.complete(result, "service completion")
    }

    pub fn record_unknown_effect(
        &mut self,
        receipt_digest: Digest32,
    ) -> Result<(), EpisodePortfolioErrorV1> {
        if let Err(error) = self.begin(LEDGER_STEP_WORK) {
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::UnknownEffect(receipt_digest));
            return Err(error);
        }
        let result = self.inner.record_unknown_effect(receipt_digest);
        self.complete(result, "unknown effect")
    }
}

impl Drop for EpisodePortfolioLedgerV1 {
    fn drop(&mut self) {
        if self.inner.phase() != RiccatiLedgerPhaseV1::Sealed {
            self.counter
                .reject(EpisodeWorkFailureV1::Consumer("unfinished ledger dropped"));
        }
    }
}

fn meter_error(error: crate::episode_work_meter::WorkMeterError) -> EpisodePortfolioErrorV1 {
    use crate::episode_work_meter::WorkMeterError;
    EpisodePortfolioErrorV1::Work(match error {
        WorkMeterError::Control(error) => EpisodeWorkFailureV1::Control(error),
        WorkMeterError::Arithmetic => EpisodeWorkFailureV1::Arithmetic,
        WorkMeterError::Episode(error) => error,
    })
}
