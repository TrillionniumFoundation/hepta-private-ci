use super::*;
use crate::CellHeadV1;
use crate::HeadRidgePriorV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_ridge_v1;
use crate::head_ridge_objective_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const Q24: i64 = 1 << 24;

fn fixture() -> Result<(HeadLearningContractV1, HeadRidgePriorV1, CellHeadV1)> {
    let action_ids = vec![StableId::new("action:a")?, StableId::new("action:b")?];
    let prior = HeadRidgePriorV1::new(
        /*feature_width*/ 2,
        action_ids.clone(),
        /*lambda*/ 1.0,
        vec![0.0; 6],
    )?;
    let contract = HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"fixed-independent-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"features:x:y"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"utility:q24"),
        objective_digest: head_ridge_objective_digest_v1(),
        prior_digest: prior.digest(),
        generation: Generation::new(/*value*/ 1)?,
        feature_width: 2,
        action_ids,
    };
    let cell_id = StableId::new("cell:ledger")?;
    let weights = vec![0; 8];
    let bias = vec![0, 0, Q24 / 4, Q24 / 8];
    let digest = canonical_cell_head_digest_v1(
        &cell_id,
        contract.generation,
        contract.encoder_digest,
        contract.feature_width,
        contract.action_ids.len(),
        &weights,
        &bias,
        Q24 / 16,
    );
    let head = CellHeadV1::new(
        cell_id,
        contract.generation,
        contract.encoder_digest,
        digest,
        contract.feature_width,
        contract.action_ids.len(),
        weights,
        bias,
        Q24 / 16,
    )?;
    Ok((contract, prior, head))
}

fn row(id: u32) -> HeadTrainingRowV1 {
    let features = vec![
        (i64::from(id % 3) - 1) * Q24,
        (i64::from(id / 3 % 3) - 1) * Q24,
    ];
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&id.to_be_bytes()),
        targets_q24: features.clone(),
        features_q24: features,
    }
}

fn statistics(contract: &HeadLearningContractV1, ids: &[u32]) -> Result<HeadStatisticsV1> {
    Ok(HeadStatisticsV1::from_rows(
        contract.clone(),
        &ids.iter().copied().map(row).collect::<Vec<_>>(),
    )?)
}

fn append(
    ledger: &HeadLearningLedgerV1,
    source: &[u8],
    statistics: HeadStatisticsV1,
) -> Result<HeadLearningLedgerV1> {
    Ok(ledger.append(
        ledger.digest()?,
        Digest32::of_bytes(source),
        Digest32::of_parts(&[b"source-manifest:", source]),
        statistics,
    )?)
}

#[test]
fn append_order_has_one_canonical_state_and_one_centralized_native_fit() -> Result<()> {
    let (contract, prior, head) = fixture()?;
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 3)?;
    let first = statistics(&contract, &[0, 1])?;
    let second = statistics(&contract, &[3, 4])?;
    let forward = append(
        &append(&initial, b"a", first.clone())?,
        b"b",
        second.clone(),
    )?;
    let reverse = append(&append(&initial, b"b", second)?, b"a", first)?;
    let centralized = statistics(&contract, &[0, 1, 3, 4])?;
    assert_eq!(forward, reverse);
    assert_eq!(forward.digest()?, reverse.digest()?);
    assert_eq!(forward.statistics(), Some(&centralized));
    assert_eq!(
        compile_head_ridge_v1(forward.statistics().ok_or("no statistics")?, &prior, &head)?,
        compile_head_ridge_v1(&centralized, &prior, &head)?
    );
    assert_eq!(
        initial,
        HeadLearningLedgerV1::new(contract, /*maximum_sources*/ 3)?
    );
    Ok(())
}

#[test]
fn withdrawing_middle_source_equals_fresh_retained_only_fit() -> Result<()> {
    let (contract, prior, head) = fixture()?;
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 3)?;
    let first = append(&initial, b"first", statistics(&contract, &[0, 1])?)?;
    let middle = append(&first, b"middle", statistics(&contract, &[3, 4])?)?;
    let all = append(&middle, b"last", statistics(&contract, &[7])?)?;
    let before = all.clone();
    let old_snapshot = all.digest()?;
    let retained = all.withdraw(
        old_snapshot,
        Digest32::of_bytes(b"middle"),
        Digest32::of_bytes(b"withdrawal:middle"),
    )?;
    let fresh = statistics(&contract, &[0, 1, 7])?;
    assert_eq!(retained.statistics(), Some(&fresh));
    let fitted =
        compile_head_ridge_v1(retained.statistics().ok_or("no statistics")?, &prior, &head)?;
    assert_eq!(fitted, compile_head_ridge_v1(&fresh, &prior, &head)?);
    assert_eq!(&fitted.head.weights_q24()[4..], &head.weights_q24()[4..]);
    assert_eq!(&fitted.head.bias_q24()[2..], &head.bias_q24()[2..]);
    assert_eq!(all, before);
    assert_eq!(
        retained.require_current(old_snapshot),
        Err(HeadLearningLedgerErrorV1::StaleSnapshot)
    );
    assert_eq!(
        (
            retained.active_source_count(),
            retained.withdrawn_source_count(),
            retained.lifetime_sample_count()
        ),
        (2, 1, 5)
    );
    Ok(())
}

#[test]
fn removing_last_source_keeps_tombstones_and_rejects_reintroduction() -> Result<()> {
    let (contract, _, _) = fixture()?;
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 3)?;
    let first = append(&initial, b"first", statistics(&contract, &[0])?)?;
    let empty = first.withdraw(
        first.digest()?,
        Digest32::of_bytes(b"first"),
        Digest32::of_bytes(b"withdrawal"),
    )?;
    assert_eq!(empty.statistics(), None);
    assert_ne!(empty.digest()?, initial.digest()?);
    for (source, ids, error) in [
        (
            b"first".as_slice(),
            vec![1],
            HeadLearningLedgerErrorV1::SourceWithdrawn,
        ),
        (
            b"alias".as_slice(),
            vec![0],
            HeadLearningLedgerErrorV1::DuplicateSample,
        ),
    ] {
        assert_eq!(
            empty.append(
                empty.digest()?,
                Digest32::of_bytes(source),
                Digest32::of_bytes(b"manifest"),
                statistics(&contract, &ids)?
            ),
            Err(error)
        );
    }
    let fresh = statistics(&contract, &[1])?;
    assert_eq!(
        append(&empty, b"independent", fresh.clone())?.statistics(),
        Some(&fresh)
    );
    Ok(())
}

#[test]
fn failures_leave_state_unchanged_and_require_current_contract() -> Result<()> {
    let (contract, _, _) = fixture()?;
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 3)?;
    let current = append(&initial, b"first", statistics(&contract, &[0])?)?;
    let before = current.clone();
    let snapshot = current.digest()?;
    let next = statistics(&contract, &[1])?;
    let source = Digest32::of_bytes(b"next");
    let manifest = Digest32::of_bytes(b"manifest");
    for (expected, source, manifest, error) in [
        (
            initial.digest()?,
            source,
            manifest,
            HeadLearningLedgerErrorV1::StaleSnapshot,
        ),
        (
            snapshot,
            Digest32::ZERO,
            manifest,
            HeadLearningLedgerErrorV1::InvalidIdentity,
        ),
        (
            snapshot,
            source,
            Digest32::ZERO,
            HeadLearningLedgerErrorV1::InvalidIdentity,
        ),
        (
            snapshot,
            Digest32::of_bytes(b"first"),
            manifest,
            HeadLearningLedgerErrorV1::SourceAlreadyPresent,
        ),
    ] {
        assert_eq!(
            current.append(expected, source, manifest, next.clone()),
            Err(error)
        );
    }
    for (expected, source, event, error) in [
        (
            initial.digest()?,
            source,
            manifest,
            HeadLearningLedgerErrorV1::StaleSnapshot,
        ),
        (
            snapshot,
            source,
            Digest32::ZERO,
            HeadLearningLedgerErrorV1::InvalidIdentity,
        ),
        (
            snapshot,
            source,
            manifest,
            HeadLearningLedgerErrorV1::UnknownSource,
        ),
    ] {
        assert_eq!(current.withdraw(expected, source, event), Err(error));
    }
    let mut changed = contract;
    changed.generation = changed.generation.next()?;
    assert_eq!(
        current.append(snapshot, source, manifest, statistics(&changed, &[1])?),
        Err(HeadLearningLedgerErrorV1::Statistics(
            HeadLearningErrorV1::ContractMismatch
        ))
    );
    assert_eq!(current, before);
    Ok(())
}

#[test]
fn statistics_identity_binds_samples_and_contract_even_when_moments_coincide() -> Result<()> {
    let (contract, _, _) = fixture()?;
    let first = statistics(&contract, &[0])?;
    let same_moments = statistics(&contract, &[9])?;
    assert_eq!(first.gram_q48(), same_moments.gram_q48());
    assert_eq!(first.rhs_q48(), same_moments.rhs_q48());
    assert_ne!(first.digest()?, same_moments.digest()?);
    assert_eq!(
        statistics(&contract, &[0, 1])?.digest()?,
        statistics(&contract, &[1, 0])?.digest()?
    );
    let mut changed = contract;
    changed.target_units_digest = Digest32::of_bytes(b"different-units");
    assert_ne!(first.digest()?, statistics(&changed, &[0])?.digest()?);
    Ok(())
}

#[test]
fn withdrawal_does_not_reset_source_or_sample_lifetime_capacity() -> Result<()> {
    let (contract, _, _) = fixture()?;
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 1)?;
    let full = append(&initial, b"first", statistics(&contract, &[0])?)?;
    let empty = full.withdraw(
        full.digest()?,
        Digest32::of_bytes(b"first"),
        Digest32::of_bytes(b"event"),
    )?;
    assert_eq!(
        empty.append(
            empty.digest()?,
            Digest32::of_bytes(b"second"),
            Digest32::of_bytes(b"manifest"),
            statistics(&contract, &[1])?
        ),
        Err(HeadLearningLedgerErrorV1::Capacity)
    );
    let ids = (0..u32::try_from(MAX_ROWS)?).collect::<Vec<_>>();
    let initial = HeadLearningLedgerV1::new(contract.clone(), /*maximum_sources*/ 2)?;
    let full = append(&initial, b"all", statistics(&contract, &ids)?)?;
    let empty = full.withdraw(
        full.digest()?,
        Digest32::of_bytes(b"all"),
        Digest32::of_bytes(b"event"),
    )?;
    assert_eq!(empty.lifetime_sample_count(), MAX_ROWS);
    assert_eq!(
        empty.append(
            empty.digest()?,
            Digest32::of_bytes(b"next"),
            Digest32::of_bytes(b"manifest"),
            statistics(&contract, &[u32::try_from(MAX_ROWS)?])?
        ),
        Err(HeadLearningLedgerErrorV1::Capacity)
    );
    assert_eq!(
        HeadLearningLedgerV1::new(contract, /*maximum_sources*/ 0),
        Err(HeadLearningLedgerErrorV1::InvalidSourceLimit)
    );
    Ok(())
}

#[test]
fn withdrawal_does_not_erase_a_prior_previously_fitted_on_the_removed_source() -> Result<()> {
    let (independent_contract, independent_prior, head) = fixture()?;
    let source_row = HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(b"removed-observation"),
        features_q24: vec![Q24, 0],
        targets_q24: vec![Q24, 0],
    };
    let retained_row = HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(b"retained-observation"),
        features_q24: vec![0, 0],
        targets_q24: vec![0, 0],
    };
    let source_fit = compile_head_ridge_v1(
        &HeadStatisticsV1::from_rows(
            independent_contract.clone(),
            std::slice::from_ref(&source_row),
        )?,
        &independent_prior,
        &head,
    )?;
    let contaminated_prior = HeadRidgePriorV1::new(
        independent_contract.feature_width,
        independent_contract.action_ids.clone(),
        /*lambda*/ 1.0,
        source_fit.parameters_f64,
    )?;
    let mut contaminated_contract = independent_contract.clone();
    contaminated_contract.prior_digest = contaminated_prior.digest();
    let initial =
        HeadLearningLedgerV1::new(contaminated_contract.clone(), /*maximum_sources*/ 2)?;
    let source = append(
        &initial,
        b"removed-source",
        HeadStatisticsV1::from_rows(contaminated_contract.clone(), &[source_row])?,
    )?;
    let both = append(
        &source,
        b"retained-source",
        HeadStatisticsV1::from_rows(contaminated_contract, std::slice::from_ref(&retained_row))?,
    )?;
    let withdrawn = both.withdraw(
        both.digest()?,
        Digest32::of_bytes(b"removed-source"),
        Digest32::of_bytes(b"withdrawal"),
    )?;
    let fitted = compile_head_ridge_v1(
        withdrawn.statistics().ok_or("no statistics")?,
        &contaminated_prior,
        &head,
    )?;
    let independent = compile_head_ridge_v1(
        &HeadStatisticsV1::from_rows(independent_contract, &[retained_row])?,
        &independent_prior,
        &head,
    )?;
    assert!((fitted.parameters_f64[0] - 1.0 / 3.0).abs() < 1e-14);
    assert!((fitted.parameters_f64[2] - 1.0 / 6.0).abs() < 1e-14);
    assert_eq!(independent.parameters_f64, vec![0.0; 6]);
    assert_ne!(fitted.head, independent.head);
    Ok(())
}
