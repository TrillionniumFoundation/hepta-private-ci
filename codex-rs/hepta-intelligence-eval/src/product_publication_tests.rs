use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::IndependentEvaluationDecisionV1;
use crate::IndependentEvaluationDispositionV1;

static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);

pub(crate) struct TempFile(PathBuf);

impl TempFile {
    pub(crate) fn new() -> Self {
        Self(std::env::temp_dir().join(format!(
            "hepta-product-publication-{}-{}",
            std::process::id(),
            NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed)
        )))
    }

    pub(crate) fn create(&self) -> io::Result<File> {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.0)
    }

    pub(crate) fn open(&self) -> io::Result<File> {
        OpenOptions::new().read(true).write(true).open(&self.0)
    }
}

impl Drop for TempFile {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

fn decision() -> Result<SignedEvaluationDecisionV1, Box<dyn StdError>> {
    Ok(SignedEvaluationDecisionV1 {
        decision: IndependentEvaluationDecisionV1 {
            evaluation_id: StableId::new("evaluation")?,
            candidate_id: StableId::new("candidate")?,
            baseline_id: StableId::new("baseline")?,
            disposition: IndependentEvaluationDispositionV1::Ineligible,
            failed_metrics: vec![StableId::new("utility")?, StableId::new("cost")?],
            evidence_digest: Digest32::of_bytes(b"evidence"),
            authority: AuthorityPosture::DENY_ALL,
        },
        trust_digest: Digest32::of_bytes(b"trust"),
        authentication_digest: Digest32::of_bytes(b"authentication"),
    })
}

#[test]
fn publication_reopens_exact_decisions_and_idempotent_retries() -> Result<(), Box<dyn StdError>> {
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"owner-namespace-epoch");
    let execution = Digest32::of_bytes(b"execution");
    let decision = decision()?;
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    let initial = sink.checkpoint()?;
    assert_eq!(
        sink.lookup(execution, &decision)?,
        ProductPublicationLookupV1::NotObserved(initial)
    );
    let digest = sink.persist(execution, &decision)?;
    let committed = sink.checkpoint()?;
    assert_eq!(sink.persist(execution, &decision)?, digest);
    assert_eq!(sink.checkpoint()?, committed);
    let observed = sink.lookup(execution, &decision)?;
    drop(sink);
    let mut recovered = LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, committed)?;
    assert_eq!(recovered.lookup(execution, &decision)?, observed);
    assert_eq!(recovered.persist(execution, &decision)?, digest);
    assert_eq!(recovered.checkpoint()?, committed);
    Ok(())
}

#[test]
fn publication_retains_earlier_observations_under_later_checkpoints()
-> Result<(), Box<dyn StdError>> {
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"retained-prefix");
    let first = Digest32::of_bytes(b"first");
    let second = Digest32::of_bytes(b"second");
    let decision = decision()?;
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    sink.persist(first, &decision)?;
    let minimum = sink.checkpoint()?;
    let first_observation = sink.lookup(first, &decision)?;
    sink.persist(second, &decision)?;
    let latest = sink.checkpoint()?;
    drop(sink);
    let mut recovered = LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, minimum)?;
    assert_eq!(recovered.checkpoint()?, latest);
    assert_eq!(recovered.lookup(first, &decision)?, first_observation);
    Ok(())
}

#[test]
fn publication_requires_exact_terminal_decision_identity() -> Result<(), Box<dyn StdError>> {
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"identity");
    let execution = Digest32::of_bytes(b"execution");
    let decision = decision()?;
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    sink.persist(execution, &decision)?;
    let checkpoint = sink.checkpoint()?;
    let mut different_baseline = decision.clone();
    different_baseline.decision.baseline_id = StableId::new("next-baseline")?;
    assert_eq!(
        sink.lookup(execution, &different_baseline),
        Err(Error::Conflict)
    );
    assert_eq!(
        sink.persist(execution, &different_baseline),
        Err(ProductEvidenceSinkErrorV1::Rejected)
    );
    let mut different_order = decision.clone();
    different_order.decision.failed_metrics.reverse();
    assert_eq!(
        sink.lookup(execution, &different_order),
        Err(Error::Conflict)
    );
    assert_eq!(sink.checkpoint()?, checkpoint);
    Ok(())
}

#[test]
fn publication_requires_exclusive_owner_and_retained_namespace() -> Result<(), Box<dyn StdError>> {
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"exclusive-owner");
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    let checkpoint = sink.checkpoint()?;
    assert!(matches!(
        LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, checkpoint),
        Err(Error::Busy)
    ));
    drop(sink);
    assert!(matches!(
        LockedFileProductEvidenceSinkV1::recover(
            file.open()?,
            Digest32::of_bytes(b"other-owner"),
            checkpoint
        ),
        Err(Error::Binding)
    ));
    assert!(LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, checkpoint).is_ok());
    Ok(())
}

#[test]
fn publication_observation_is_not_available_beyond_retained_prefix() -> Result<(), Box<dyn StdError>>
{
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"minimum-prefix");
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    let mut minimum = sink.checkpoint()?;
    minimum.sequence = 1;
    minimum.head_digest = Digest32::of_bytes(b"retained-later-commit");
    drop(sink);
    assert!(matches!(
        LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, minimum),
        Err(Error::Rollback)
    ));
    Ok(())
}

#[test]
fn publication_capacity_keeps_committed_retry_available() -> Result<(), Box<dyn StdError>> {
    let file = TempFile::new();
    let binding = Digest32::of_bytes(b"bounded-publications");
    let decision = decision()?;
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    let mut first = None;
    for index in 0_u64..1024 {
        let execution = Digest32::of_bytes(&index.to_be_bytes());
        let digest = sink.persist(execution, &decision)?;
        first.get_or_insert((execution, digest));
    }
    let checkpoint = sink.checkpoint()?;
    assert_eq!(
        sink.persist(Digest32::of_bytes(b"next-execution"), &decision),
        Err(ProductEvidenceSinkErrorV1::Rejected)
    );
    let (execution, digest) = first.ok_or("missing first publication")?;
    assert_eq!(sink.persist(execution, &decision)?, digest);
    assert_eq!(sink.checkpoint()?, checkpoint);
    Ok(())
}
