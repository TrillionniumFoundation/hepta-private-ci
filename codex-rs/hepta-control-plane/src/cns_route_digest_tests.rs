use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::CnsRouteV1;
use crate::OrganPathV1;
use crate::cns_route_digest_v1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable fixture identity")
}

fn path(suffix: &str) -> OrganPathV1 {
    OrganPathV1 {
        system: id(&format!("system.{suffix}")),
        organ: id(&format!("organ.{suffix}")),
        driver: id(&format!("driver.{suffix}")),
    }
}

fn route() -> CnsRouteV1 {
    const HIERARCHY_BYTES: [u8; 32] = [3; 32];
    CnsRouteV1 {
        cns: id(/*value*/ "cns"),
        generation: Generation::new(/*value*/ 7).expect("fixture generation"),
        hierarchy_digest: Digest32::from_array(HIERARCHY_BYTES),
        source: path(/*suffix*/ "source"),
        output_port: 2,
        targets: vec![path(/*suffix*/ "a"), path(/*suffix*/ "b")],
    }
}

#[test]
fn route_digest_matches_original_canonical_vector() {
    // Independently encoded domain, u64-BE lengths/integers and ordered UTF-8
    // identities. Keep this constant stable across module moves.
    let expected = [
        0x0f, 0xc7, 0x85, 0xb2, 0xa9, 0x39, 0x22, 0xc5, 0x84, 0x27, 0x0f, 0xd5, 0x76, 0xdf, 0xfb,
        0x34, 0x26, 0x1e, 0x7d, 0xcf, 0x05, 0x12, 0xe6, 0xd9, 0xf4, 0xf2, 0xf1, 0x13, 0x28, 0xea,
        0x5d, 0x84,
    ];
    assert_eq!(
        cns_route_digest_v1(&route()),
        Digest32::from_array(expected)
    );
}

#[test]
fn route_digest_preserves_target_order() {
    let original = route();
    let mut reordered = original.clone();
    reordered.targets.reverse();
    assert_ne!(
        cns_route_digest_v1(&original),
        cns_route_digest_v1(&reordered)
    );
}
