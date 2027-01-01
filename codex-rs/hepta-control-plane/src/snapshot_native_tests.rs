use std::error::Error;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::super::OwnerReadinessV1;
use super::super::OwnerSummaryV1;
use super::super::PlannerError;
use super::super::SnapshotRequestV1;
use super::admission;
use super::codec;

mod original {
    use super::super::super::*;
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/control_collect_snapshot/original_collect_function.rs.txt"
    ));
}

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

fn fixture() -> TestResult<(SnapshotRequestV1, Vec<OwnerSummaryV1>)> {
    let digest = Digest32::of_bytes(b"snapshot-test");
    let generation = Generation::new(1)?;
    let mut owners = Vec::new();
    for (name, expiry) in [("b", 190), ("a", 180)] {
        owners.push(OwnerSummaryV1 {
            owner_id: StableId::new(name)?,
            revision: Revision::new(1)?,
            objective_digest: digest,
            body_generation: generation,
            configuration_digest: digest,
            observed_at_micros: 95,
            expires_at_micros: expiry,
            readiness: OwnerReadinessV1::Ready,
            source_frontier_digest: digest,
            support_digest: digest,
        });
    }
    Ok((
        SnapshotRequestV1 {
            objective_digest: digest,
            body_generation: generation,
            configuration_digest: digest,
            revocation_frontier_digest: digest,
            snapshot_policy_digest: digest,
            collected_at_micros: 100,
            maximum_owner_age_micros: 10,
            expires_at_micros: 200,
            required_owner_ids: owners.iter().map(|owner| owner.owner_id.clone()).collect(),
        },
        owners,
    ))
}

fn reply(
    request: &SnapshotRequestV1,
    owners: &[OwnerSummaryV1],
    public: bool,
) -> TestResult<(Vec<u8>, Vec<u8>)> {
    let source = codec::encode(request, owners, public);
    let mut output = vec![0; codec::REPLY];
    let mut workspace = vec![0; codec::WORK];
    let returned =
        codex_utils_hia_native::control_collect_snapshot(&source, &mut output, &mut workspace)
            .map_err(|error| std::io::Error::other(format!("{error:?}")))?;
    assert_eq!(returned as usize, codec::REPLY);
    Ok((source, output))
}
fn put_index(output: &mut [u8], at: usize, value: u32) {
    output[at..at + 4].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn full_original_snapshots_preserve_all_objects_and_digest_at_original_limits() -> TestResult {
    let (mut request, seed) = fixture()?;
    request.body_generation = Generation::new(u64::MAX)?;
    request.collected_at_micros = u64::MAX - 10;
    request.maximum_owner_age_micros = u64::MAX;
    request.expires_at_micros = u64::MAX;
    let mut owners = Vec::new();
    for index in 0..32 {
        let mut owner = seed[0].clone();
        owner.owner_id = StableId::new(format!("owner-{index:02}-{}", "X".repeat(119)))?;
        assert_eq!(owner.owner_id.as_str().len(), 128);
        owner.revision = Revision::new(u64::MAX - index)?;
        owner.body_generation = request.body_generation;
        owner.observed_at_micros = request.collected_at_micros - index;
        owner.expires_at_micros = match index % 4 {
            0 => u64::MAX,
            1 => 0,
            2 => request.collected_at_micros,
            _ => u64::MAX - 5,
        };
        owner.readiness = match index % 3 {
            0 => OwnerReadinessV1::Ready,
            1 => OwnerReadinessV1::Degraded,
            _ => OwnerReadinessV1::Unavailable,
        };
        owner.support_digest = Digest32::of_bytes(&index.to_be_bytes());
        owners.push(owner);
    }
    request.required_owner_ids = owners
        .iter()
        .map(|owner| owner.owner_id.clone())
        .rev()
        .collect();
    owners.reverse();
    for count in [32, 17, 0] {
        let selected = owners[..count].to_vec();
        let expected = original::collect_snapshot(request.clone(), selected.clone());
        for public in [false, true] {
            assert_eq!(
                super::collect(request.clone(), selected.clone(), public),
                expected
            );
        }
    }
    request.required_owner_ids.clear();
    assert_eq!(
        super::collect(request.clone(), Vec::new(), true),
        original::collect_snapshot(request, Vec::new()),
    );
    Ok(())
}

#[test]
fn public_limit_and_membership_keep_their_original_priority() -> TestResult {
    let (mut request, owners) = fixture()?;
    request.objective_digest = Digest32::ZERO;
    let mut oversized = owners.clone();
    oversized.resize(33, owners[0].clone());
    assert_eq!(
        super::collect(request.clone(), oversized.clone(), true),
        Err(PlannerError::LimitExceeded("owners"))
    );
    assert_eq!(
        super::collect(request.clone(), oversized, false),
        Err(PlannerError::EmptyDigest("objective"))
    );
    request.required_owner_ids.clear();
    assert_eq!(
        super::collect(request.clone(), owners.clone(), true),
        Err(PlannerError::IncompleteSnapshot)
    );
    assert_eq!(
        super::collect(request, owners, false),
        Err(PlannerError::EmptyDigest("objective"))
    );
    Ok(())
}

#[test]
fn original_first_errors_and_age_equality_are_preserved() -> TestResult {
    let (request, owners) = fixture()?;
    for case in 0..14 {
        let mut request = request.clone();
        let mut owners = owners.clone();
        match case {
            0 => {
                request.objective_digest = Digest32::ZERO;
                request.configuration_digest = Digest32::ZERO;
            }
            1 => request.configuration_digest = Digest32::ZERO,
            2 => request.revocation_frontier_digest = Digest32::ZERO,
            3 => request.snapshot_policy_digest = Digest32::ZERO,
            4 => request.maximum_owner_age_micros = 0,
            5 => request.expires_at_micros = request.collected_at_micros,
            6 => request
                .required_owner_ids
                .push(request.required_owner_ids[0].clone()),
            7 => owners.push(owners[0].clone()),
            8 => owners[1].configuration_digest = Digest32::ZERO,
            9 => owners[1].source_frontier_digest = Digest32::ZERO,
            10 => owners[1].support_digest = Digest32::ZERO,
            11 => owners[1].objective_digest = Digest32::ZERO,
            12 => owners[1].body_generation = Generation::new(u64::MAX)?,
            _ => owners[1].observed_at_micros = u64::MAX,
        }
        assert_eq!(
            super::collect(request.clone(), owners.clone(), false),
            original::collect_snapshot(request, owners),
        );
    }
    let mut equality = owners.clone();
    equality[0].observed_at_micros = request.collected_at_micros - request.maximum_owner_age_micros;
    equality[1].observed_at_micros = equality[0].observed_at_micros - 1;
    assert_eq!(
        super::collect(request.clone(), equality.clone(), false),
        original::collect_snapshot(request, equality),
    );
    Ok(())
}

#[test]
fn coordinated_expiry_origin_and_value_cannot_hide_an_earlier_minimum() -> TestResult {
    let (request, owners) = fixture()?;
    let (source, mut output) = reply(&request, &owners, false)?;
    assert!(admission::decode(&request, &owners, false, &source, &output)?.is_ok());
    codec::put(&mut output, 32, 1);
    codec::put(&mut output, 40, 190);
    assert!(admission::decode(&request, &owners, false, &source, &output).is_err());
    Ok(())
}

#[test]
fn correct_frame_rejects_false_classifications_and_membership() -> TestResult {
    let (request, owners) = fixture()?;
    let before = owners.clone();
    let (source, output) = reply(&request, &owners, false)?;
    for (at, value) in [
        (codec::MISSING, 1),
        (codec::FLAGS, 3),
        (codec::OWNER_REQUIRED, 2),
        (codec::REQUIRED_OWNER, 2),
        (codec::OWNER_ORDER, 1),
    ] {
        let mut changed = output.clone();
        put_index(&mut changed, at, value);
        assert!(admission::decode(&request, &owners, false, &source, &changed).is_err());
    }
    assert_eq!(owners, before);
    Ok(())
}

#[test]
fn complete_echo_binds_revision_and_support_even_when_policy_does_not_compare_them() -> TestResult {
    let (request, owners) = fixture()?;
    let (source, output) = reply(&request, &owners, false)?;
    for offset in [codec::OWNERS + 136, codec::OWNERS + 272] {
        let mut changed_source = source.clone();
        changed_source[offset] ^= 1;
        let mut changed_output = output.clone();
        changed_output[64 + offset] ^= 1;
        assert!(
            admission::decode(&request, &owners, false, &changed_source, &changed_output).is_err()
        );
        assert!(admission::decode(&request, &owners, false, &source, &changed_output).is_err());
    }
    Ok(())
}

#[test]
fn domain_error_reply_must_prove_the_original_first_error() -> TestResult {
    let (mut request, owners) = fixture()?;
    request.objective_digest = Digest32::ZERO;
    request.configuration_digest = Digest32::ZERO;
    let (source, mut output) = reply(&request, &owners, false)?;
    assert_eq!(codec::word(&output, 8), 1);
    codec::put(&mut output, 8, 2);
    assert!(admission::decode(&request, &owners, false, &source, &output).is_err());
    request.required_owner_ids.clear();
    let (source, mut output) = reply(&request, &owners, true)?;
    assert_eq!(codec::word(&output, 8), 18);
    codec::put(&mut output, 8, 1);
    codec::put(&mut output, 16, 0);
    assert!(admission::decode(&request, &owners, true, &source, &output).is_err());
    Ok(())
}

#[test]
fn equal_id_permutations_remain_stable_even_on_duplicate_errors() -> TestResult {
    let (mut request, _) = fixture()?;
    request.required_owner_ids = vec![StableId::new("same")?, StableId::new("same")?];
    let (source, mut output) = reply(&request, &[], false)?;
    assert_eq!(codec::word(&output, 8), 8);
    put_index(&mut output, codec::REQUIRED_ORDER, 2);
    put_index(&mut output, codec::REQUIRED_ORDER + 4, 1);
    assert!(admission::decode(&request, &[], false, &source, &output).is_err());
    Ok(())
}
