use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ContextAdmissionRecordV2;
use crate::ContextAdmissionSnapshotV2;
use crate::ContextAdmissionVerifierV2;

use super::VerifiedSnapshotLineageV2;

#[derive(Clone, Copy)]
struct Verifier;

impl ContextAdmissionVerifierV2 for Verifier {
    fn verifier_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"lineage-verifier")
    }

    fn verify_record(&self, _record: &ContextAdmissionRecordV2) -> bool {
        true
    }

    fn verify_snapshot(&self, _snapshot: &ContextAdmissionSnapshotV2) -> bool {
        true
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap_or_else(|error| panic!("valid id: {error:?}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn lineage_requires_the_exact_predecessor() {
    let root_snapshot = ContextAdmissionSnapshotV2::new(
        id("snapshot-root"),
        digest("scope"),
        digest("authority"),
        10,
        1,
        Vec::new(),
        true,
        None,
    )
    .unwrap_or_else(|error| panic!("root: {error:?}"));
    let lineage = VerifiedSnapshotLineageV2::root(root_snapshot, &Verifier)
        .unwrap_or_else(|error| panic!("lineage: {error:?}"));
    let successor = ContextAdmissionSnapshotV2::new(
        id("snapshot-next"),
        digest("scope"),
        digest("authority"),
        20,
        2,
        vec![id("revoked")],
        true,
        Some(lineage.current().snapshot_digest()),
    )
    .unwrap_or_else(|error| panic!("successor: {error:?}"));
    let advanced = lineage
        .advance(successor, &Verifier)
        .unwrap_or_else(|error| panic!("advance: {error:?}"));
    assert_eq!(advanced.depth(), 1);
    assert_ne!(advanced.lineage_digest(), lineage.lineage_digest());

    let fork = ContextAdmissionSnapshotV2::new(
        id("snapshot-fork"),
        digest("scope"),
        digest("authority"),
        30,
        3,
        vec![id("revoked")],
        true,
        Some(lineage.current().snapshot_digest()),
    )
    .unwrap_or_else(|error| panic!("fork: {error:?}"));
    assert!(advanced.advance(fork, &Verifier).is_err());
}
