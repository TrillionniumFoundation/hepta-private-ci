//! Real signed-host/Agentd serving regressions for the native parity handoff.
//!
//! Faults are injected only after the real native entry returns. They prove
//! owner error/receipt propagation, not a spontaneous failure of the HIA kernel.
//! The private hook is thread-local, scoped and absent from production builds.

use std::cell::RefCell;
use std::marker::PhantomData;
use std::rc::Rc;

use anyhow::Context as _;
use anyhow::Result;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_types::ProbabilityQ32;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::ParityBoundaryError;
use codex_utils_hia_native::ParityOutcome;
use pretty_assertions::assert_eq;

use super::authenticate_canonical_intuition;
use crate::AgentdError;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::AgentdIntuitionServiceErrorV1;
use crate::intelligence_product::AgentdIntelligenceProductOutcomeV1;

#[path = "intuition_policy_parity_admission_fixture.rs"]
mod fixture;
use fixture::Fixture;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Fault {
    None,
    BeforeCommit,
    AfterCommit,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
struct Observation {
    actual_native_results: Vec<Result<ParityOutcome, ParityBoundaryError>>,
    committed: Vec<AgentdIntuitionDecisionReceiptV2>,
    injected: Vec<Fault>,
}

struct Hook {
    fault: Fault,
    observed: Observation,
}

thread_local! {
    static HOOK: RefCell<Option<Hook>> = const { RefCell::new(/*value*/ None) };
}

const BEFORE_COMMIT_CALL: usize = 1;
const AFTER_COMMIT_CALL: usize = 2;

struct Guard(PhantomData<Rc<()>>);

impl Guard {
    fn start(fault: Fault) -> Self {
        HOOK.with(|slot| {
            let mut slot = slot.borrow_mut();
            assert!(slot.is_none(), "nested owner fault scope");
            *slot = Some(Hook {
                fault,
                observed: Observation::default(),
            });
        });
        Self(PhantomData)
    }

    fn observed(&self) -> Observation {
        HOOK.with(|slot| {
            slot.borrow()
                .as_ref()
                .expect("active owner hook")
                .observed
                .clone()
        })
    }
}

impl Drop for Guard {
    fn drop(&mut self) {
        HOOK.with(|slot| {
            slot.borrow_mut().take();
        });
    }
}

/// Called only after the normal bridge has completed its real native invocation.
pub(super) fn after_native(
    result: Result<ParityOutcome, ParityBoundaryError>,
) -> Result<ParityOutcome, ParityBoundaryError> {
    HOOK.with(|slot| {
        let mut slot = slot.borrow_mut();
        let Some(hook) = slot.as_mut() else {
            return result;
        };
        hook.observed.actual_native_results.push(result);
        let target = match hook.fault {
            Fault::None => None,
            Fault::BeforeCommit => Some(BEFORE_COMMIT_CALL),
            Fault::AfterCommit => Some(AFTER_COMMIT_CALL),
        };
        if target == Some(hook.observed.actual_native_results.len())
            && result == Ok(ParityOutcome::Match)
        {
            hook.observed.injected.push(hook.fault);
            return Err(ParityBoundaryError::Native(
                NativeAbiError::InsufficientBuffer,
            ));
        }
        result
    })
}

/// Observe the actual acknowledged value before the ordinary postcommit check.
pub(super) fn record_committed(receipt: &AgentdIntuitionDecisionReceiptV2) {
    HOOK.with(|slot| {
        if let Some(hook) = slot.borrow_mut().as_mut() {
            hook.observed.committed.push(receipt.clone());
        }
    });
}

const BOUNDARY_ERROR: &str = "agentd.intuition.service.native_parity_boundary: parity native ABI: native module requires a larger buffer";

#[tokio::test]
async fn signed_owner_parity_rejects_changed_canonical_propensity_before_commit() -> Result<()> {
    let value = Fixture::new().await?;
    let before = value.disk_bytes()?;
    let mut changed = value.canonical.clone();
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &mut changed else {
        anyhow::bail!("real canonical owner did not prepare Ready");
    };
    let AdvisoryDecisionV1::Selected { propensity, .. } = &mut prepared.envelope.decision.decision
    else {
        anyhow::bail!("real canonical owner did not select");
    };
    *propensity = ProbabilityQ32::ZERO;
    let guard = Guard::start(Fault::None);
    let error = authenticate_canonical_intuition(
        &value.state,
        Some(value.invocation()),
        Some(value.request.clone()),
        value.episode_id.clone(),
        value.run_snapshot_digest,
        &changed,
        value.now,
    )
    .expect_err("actual native parity must reject the changed propensity");
    let AgentdError::Protocol(detail) = error else {
        anyhow::bail!("lost precommit parity error");
    };
    assert_eq!(
        detail,
        "agentd.intuition.service.advisory_disposition_mismatch"
    );
    assert_eq!(
        guard.observed(),
        Observation {
            actual_native_results: vec![Ok(ParityOutcome::Mismatch)],
            ..Observation::default()
        }
    );
    assert_eq!(value.disk_bytes()?, before);
    assert_eq!(value.ledger_len()?, 0);
    Ok(())
}

#[tokio::test]
async fn signed_owner_native_boundary_failure_before_commit_does_not_append() -> Result<()> {
    let value = Fixture::new().await?;
    let before = value.disk_bytes()?;
    let guard = Guard::start(Fault::BeforeCommit);
    let error = authenticate_canonical_intuition(
        &value.state,
        Some(value.invocation()),
        Some(value.request.clone()),
        value.episode_id.clone(),
        value.run_snapshot_digest,
        &value.canonical,
        value.now,
    )
    .expect_err("injected error follows the first real native Match");
    let AgentdError::Protocol(detail) = error else {
        anyhow::bail!("lost native boundary error");
    };
    assert_eq!(detail, BOUNDARY_ERROR);
    assert_eq!(
        guard.observed(),
        Observation {
            actual_native_results: vec![Ok(ParityOutcome::Match)],
            committed: Vec::new(),
            injected: vec![Fault::BeforeCommit],
        }
    );
    assert_eq!(value.disk_bytes()?, before);
    assert_eq!(value.ledger_len()?, 0);
    Ok(())
}

#[tokio::test]
async fn signed_owner_postcommit_boundary_failure_retains_complete_real_receipt() -> Result<()> {
    let value = Fixture::new().await?;
    let guard = Guard::start(Fault::AfterCommit);
    let error = authenticate_canonical_intuition(
        &value.state,
        Some(value.invocation()),
        Some(value.request.clone()),
        value.episode_id.clone(),
        value.run_snapshot_digest,
        &value.canonical,
        value.now,
    )
    .expect_err("injected error follows the second real native Match");
    let observation = guard.observed();
    let expected = observation
        .committed
        .first()
        .context("actual commit was observed")?
        .clone();
    let AgentdError::IntuitionPolicy(service) = error else {
        anyhow::bail!("lost committed receipt classification");
    };
    assert_eq!(service.acknowledged_policy_receipt(), Some(&expected));
    let AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy { receipt, source } = *service
    else {
        anyhow::bail!("postcommit native failure must retain AdmissionFailedAfterPolicy");
    };
    assert_eq!(receipt, expected);
    let AgentdError::Protocol(detail) = *source else {
        anyhow::bail!("lost native boundary cause");
    };
    assert_eq!(detail, BOUNDARY_ERROR);
    assert_eq!(
        observation,
        Observation {
            actual_native_results: vec![Ok(ParityOutcome::Match), Ok(ParityOutcome::Match)],
            committed: vec![expected.clone()],
            injected: vec![Fault::AfterCommit],
        }
    );
    let append = expected
        .learning
        .as_ref()
        .context("real durable append receipt")?;
    assert_eq!(
        (append.disposition, append.sequence.get()),
        (AppendDisposition::Appended, 1)
    );
    assert_eq!(value.ledger_len()?, 1);
    drop(guard);
    value.verify_reopen(&expected)?;
    Ok(())
}

#[tokio::test]
async fn signed_owner_success_uses_both_real_native_checks_and_returns_the_commit() -> Result<()> {
    let value = Fixture::new().await?;
    let guard = Guard::start(Fault::None);
    let receipt = authenticate_canonical_intuition(
        &value.state,
        Some(value.invocation()),
        Some(value.request.clone()),
        value.episode_id.clone(),
        value.run_snapshot_digest,
        &value.canonical,
        value.now,
    )?
    .context("production profile cannot bypass its host")?;
    assert_eq!(
        guard.observed(),
        Observation {
            actual_native_results: vec![Ok(ParityOutcome::Match), Ok(ParityOutcome::Match)],
            committed: vec![receipt.clone()],
            injected: Vec::new(),
        }
    );
    assert_eq!(value.ledger_len()?, 1);
    Ok(())
}

#[tokio::test]
async fn signed_owner_rejects_changed_runtime_signature_before_native_or_commit() -> Result<()> {
    let value = Fixture::new().await?;
    let before = value.disk_bytes()?;
    let mut product = value.invocation();
    product.runtime_evidence.signature[0] ^= 1;
    let guard = Guard::start(Fault::None);
    let error = authenticate_canonical_intuition(
        &value.state,
        Some(product),
        Some(value.request.clone()),
        value.episode_id.clone(),
        value.run_snapshot_digest,
        &value.canonical,
        value.now,
    )
    .expect_err("the ordinary signed-host verifier must run");
    let AgentdError::IntuitionPolicy(service) = error else {
        anyhow::bail!("lost signed-host policy error");
    };
    assert_eq!(service.acknowledged_policy_receipt(), None);
    assert!(matches!(*service, AgentdIntuitionServiceErrorV1::Policy(_)));
    assert_eq!(guard.observed(), Observation::default());
    assert_eq!(value.disk_bytes()?, before);
    assert_eq!(value.ledger_len()?, 0);
    Ok(())
}
