use super::*;
use pretty_assertions::assert_eq;

#[test]
fn observed_manifest_is_still_fresh_and_rejections_do_not_count_as_verified_reads() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("floor");
    let telemetry = Arc::new(crate::AgentdIntelligenceTelemetryV1::new(
        /*worker_slots*/ 1,
    ));
    let (mut file, verifier, key) = manifest();
    write_signed(&path, &mut file, &key);
    let mut oracle = FileBackedFreshnessOracleV1::new(path.clone(), verifier, Arc::clone(&floor))
        .with_telemetry(Arc::clone(&telemetry));
    let owner = StableId::new(OWNER_IDS[0]).expect("owner");
    assert_eq!(
        oracle
            .current(&owner)
            .expect("first current")
            .authority_epoch,
        11
    );
    assert_eq!(telemetry.snapshot().authority_manifest_reads, 1);
    let checkpoint = floor.current().expect("floor");
    let valid = file.clone();
    file.owners[6].generation = 0;
    write_signed(&path, &mut file, &key);
    assert!(oracle.current(&owner).is_err());
    assert_eq!(telemetry.snapshot().authority_manifest_reads, 1);
    assert_eq!(floor.current().expect("same floor"), checkpoint);
    file = valid;
    file.authority_epoch += 1;
    file.owners[0].generation += 1;
    write_signed(&path, &mut file, &key);
    let newer = oracle.current(&owner).expect("fresh replacement");
    assert_eq!((newer.authority_epoch, newer.generation.get()), (12, 2));
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.authority_manifest_reads, 2);
    assert_eq!(snapshot.last_authority_epoch, 12);
    assert_eq!(snapshot.manifest_verification_observations, 2);
}
