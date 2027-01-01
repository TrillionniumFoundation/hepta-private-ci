//! Bind the final product fold's declared marginal lineage sets to released data.
//!
//! This is a membership commitment, not an authentication of row identities,
//! outcomes, joint lineage relations, or statistical independence.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::push_id;

pub(super) fn cohort_digest(mut groups: [Vec<&StableId>; 6]) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.final-cohort.v1".to_vec();
    for group in &mut groups {
        group.sort_unstable();
        group.dedup();
        bytes.extend_from_slice(&(group.len() as u64).to_be_bytes());
        for value in group {
            push_id(&mut bytes, value);
        }
    }
    Digest32::of_bytes(&bytes)
}
