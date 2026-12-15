//! Canonical route identity shared with semantic cell-role adapters.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CnsRouteV1;

/// Canonical digest of the concrete CNS route identity used by the binding.
pub fn cns_route_digest_v1(route: &CnsRouteV1) -> Digest32 {
    let mut bytes = b"hepta.cns.cell-route.v1\0".to_vec();
    push_id(&mut bytes, &route.cns);
    bytes.extend_from_slice(&route.generation.get().to_be_bytes());
    bytes.extend_from_slice(route.hierarchy_digest.as_array());
    push_id(&mut bytes, &route.source.system);
    push_id(&mut bytes, &route.source.organ);
    push_id(&mut bytes, &route.source.driver);
    bytes.extend_from_slice(&(route.output_port as u64).to_be_bytes());
    bytes.extend_from_slice(&(route.targets.len() as u64).to_be_bytes());
    for target in &route.targets {
        push_id(&mut bytes, &target.system);
        push_id(&mut bytes, &target.organ);
        push_id(&mut bytes, &target.driver);
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u64).to_be_bytes());
    bytes.extend_from_slice(raw);
}
