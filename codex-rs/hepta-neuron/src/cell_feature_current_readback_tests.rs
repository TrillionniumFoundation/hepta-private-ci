use super::*;
use crate::CellOwnerJournalReadbackV1;
use pretty_assertions::assert_eq;
use std::io::Write;

struct CountedWitness {
    inner: FileAnchorWitnessStore,
    calls: Arc<AtomicU64>,
    refuse_sequence: u64,
}
impl AnchorWitnessStore for CountedWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        before: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if next.sequence == self.refuse_sequence {
            return Err(WitnessStoreError::Unavailable);
        }
        self.inner.compare_and_swap(before, next)
    }
}

#[test]
fn published_feature_readonly_reopens_exact_ack_cut_without_witness_cas()
-> Result<(), Box<dyn std::error::Error>> {
    let files = Files::new()?;
    let (specs, binding) = profile()?;
    let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
    let mut owner = CellOwnerJournalV1::open_guarded(
        files.file("journal")?,
        files.witness()?,
        specs.clone(),
        /*max_records*/ 16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    let proposed = cell::proposal(&mut owner, cell::input("feature"));
    let receipt = commit_cell_step(&mut owner, proposed, /*now_micros*/ 13).unwrap();
    let snapshot = owner.snapshot(&receipt.scope).unwrap();
    drop(owner);
    let before = (files.bytes()?, fs::read(files.0.join("witness")).unwrap());
    let calls = Arc::new(AtomicU64::new(/*v*/ 0));
    let reader = CellOwnerJournalReadbackV1::open_guarded(
        files.file("journal")?,
        CountedWitness {
            inner: files.witness()?,
            calls: calls.clone(),
            refuse_sequence: u64::MAX,
        },
        specs.clone(),
        /*max_records*/ 16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    assert_eq!(
        reader
            .lookup(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest
            )
            .unwrap(),
        Some(receipt.clone())
    );
    assert_eq!(reader.snapshot(&receipt.scope).unwrap(), snapshot);
    assert_eq!(reader.pending_inference(&receipt.scope).unwrap(), None);
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    drop(reader);
    assert_eq!(
        (files.bytes()?, fs::read(files.0.join("witness")).unwrap()),
        before
    );
    OpenOptions::new()
        .append(true)
        .open(files.0.join("journal"))
        .unwrap()
        .write_all(&[1])
        .unwrap();
    let torn = files.bytes()?;
    assert!(
        CellOwnerJournalReadbackV1::open_guarded(
            files.file("journal")?,
            CountedWitness {
                inner: files.witness()?,
                calls: calls.clone(),
                refuse_sequence: u64::MAX,
            },
            specs,
            /*max_records*/ 16,
            binding,
            current
        )
        .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        (files.bytes()?, fs::read(files.0.join("witness")).unwrap()),
        (torn, before.1)
    );
    Ok(())
}

#[test]
fn published_feature_readonly_refuses_unacknowledged_completion_and_empty_files()
-> Result<(), Box<dyn std::error::Error>> {
    let files = Files::new()?;
    let (specs, binding) = profile()?;
    let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
    assert!(
        CellOwnerJournalReadbackV1::open_guarded(
            files.file("journal")?,
            files.witness()?,
            specs.clone(),
            /*max_records*/ 16,
            binding.clone(),
            current.clone()
        )
        .is_err()
    );
    assert!(files.bytes()?.is_empty());
    let calls = Arc::new(AtomicU64::new(/*v*/ 0));
    let mut owner = CellOwnerJournalV1::open_guarded(
        files.file("journal")?,
        CountedWitness {
            inner: files.witness()?,
            calls: calls.clone(),
            refuse_sequence: 2,
        },
        specs.clone(),
        /*max_records*/ 16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    let proposed = cell::proposal(&mut owner, cell::input("feature"));
    assert_eq!(
        commit_cell_step(&mut owner, proposed, /*now_micros*/ 13),
        Err(CellExecutionError::CommitUncertain)
    );
    drop(owner);
    let before = (files.bytes()?, fs::read(files.0.join("witness")).unwrap());
    calls.store(/*val*/ 0, Ordering::SeqCst);
    assert!(
        CellOwnerJournalReadbackV1::open_guarded(
            files.file("journal")?,
            CountedWitness {
                inner: files.witness()?,
                calls: calls.clone(),
                refuse_sequence: u64::MAX,
            },
            specs,
            /*max_records*/ 16,
            binding,
            current
        )
        .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        (files.bytes()?, fs::read(files.0.join("witness")).unwrap()),
        before
    );
    Ok(())
}

#[test]
fn guarded_and_heterogeneous_cj04_keep_distinct_recovery_profiles()
-> Result<(), Box<dyn std::error::Error>> {
    let (specs, binding) = profile()?;
    let current = Arc::new(Current(Mutex::new((Some(binding.clone()), None))));
    let guarded = Files::new()?;
    let mut owner = CellOwnerJournalV1::open_guarded(
        guarded.file("journal")?,
        guarded.witness()?,
        specs.clone(),
        /*max_records*/ 16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    let proposed = cell::proposal(&mut owner, cell::input("feature"));
    let receipt = commit_cell_step(&mut owner, proposed, /*now_micros*/ 13).unwrap();
    let snapshot = owner.snapshot(&receipt.scope).unwrap();
    drop(owner);
    let before = (guarded.bytes()?, fs::read(guarded.0.join("witness"))?);
    assert_eq!(&before.0[..8], b"HPTACJ04");
    assert!(
        CellOwnerJournalV1::open_heterogeneous(
            guarded.file("journal")?,
            guarded.witness()?,
            specs.iter().cloned().map(crate::CellJournalPartitionV2::Sparse).collect(),
            /*max_records*/ 16,
        )
        .is_err()
    );
    assert_eq!((guarded.bytes()?, fs::read(guarded.0.join("witness"))?), before);
    let reader = CellOwnerJournalReadbackV1::open_guarded(
        guarded.file("journal")?,
        guarded.witness()?,
        specs.clone(),
        /*max_records*/ 16,
        binding.clone(),
        current.clone(),
    )
    .unwrap();
    assert_eq!(reader.snapshot(&receipt.scope).unwrap(), snapshot);
    drop(reader);
    assert_eq!((guarded.bytes()?, fs::read(guarded.0.join("witness"))?), before);

    let mixed = Files::new()?;
    let mut owner = CellOwnerJournalV1::open_heterogeneous(
        mixed.file("journal")?,
        mixed.witness()?,
        specs.iter().cloned().map(crate::CellJournalPartitionV2::Sparse).collect(),
        /*max_records*/ 16,
    )
    .unwrap();
    let proposed = cell::proposal(&mut owner, cell::input("feature"));
    commit_cell_step(&mut owner, proposed, /*now_micros*/ 13).unwrap();
    drop(owner);
    let mixed_before = (mixed.bytes()?, fs::read(mixed.0.join("witness"))?);
    assert_eq!(&mixed_before.0[..8], b"HPTACJ04");
    assert_ne!(&mixed_before.0[..40], &before.0[..40]);
    assert!(
        CellOwnerJournalV1::open_guarded(
            mixed.file("journal")?,
            mixed.witness()?,
            specs.clone(),
            /*max_records*/ 16,
            binding.clone(),
            current.clone(),
        )
        .is_err()
    );
    assert!(
        CellOwnerJournalReadbackV1::open_guarded(
            mixed.file("journal")?,
            mixed.witness()?,
            specs,
            /*max_records*/ 16,
            binding,
            current,
        )
        .is_err()
    );
    assert_eq!((mixed.bytes()?, fs::read(mixed.0.join("witness"))?), mixed_before);
    Ok(())
}
