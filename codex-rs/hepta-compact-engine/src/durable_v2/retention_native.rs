//! HIA owns the ordered retention loop; Rust transports existing records.
use std::collections::BTreeSet;

use codex_hepta_types::StableId;

use super::CompactionInputRecordV2;
use super::CompactionPolicyV2;
use super::QualifiedCompactionError;
use super::Selection;

const HEADER_BYTES: usize = 64;
const ROW_BYTES: usize = 16;
const REPLY_PREFIX_BYTES: usize = 128;

#[cfg(feature = "hia-native")]
pub(super) fn select(
    live_heads: Vec<CompactionInputRecordV2>,
    policy: &CompactionPolicyV2,
    protected: &BTreeSet<StableId>,
) -> Result<Selection, QualifiedCompactionError> {
    let (source, mut workspace) = encode(&live_heads, policy, protected);
    let original_workspace = workspace.clone();
    let mut reply = vec![0xa5; REPLY_PREFIX_BYTES + live_heads.len() * 8];
    let written = codex_utils_hia_native::compact_retention(&source, &mut reply, &mut workspace)
        .unwrap_or_else(|error| panic!("HIA compaction retention ABI failed: {error}"));
    assert_eq!(
        workspace, original_workspace,
        "HIA compaction retention changed token input"
    );
    decode(live_heads, &source, &workspace, written, &reply)
}

pub(super) fn encode(
    live_heads: &[CompactionInputRecordV2],
    policy: &CompactionPolicyV2,
    protected: &BTreeSet<StableId>,
) -> (Vec<u8>, Vec<u8>) {
    assert!(live_heads.len() <= super::super::MAX_QUALIFIED_COMPACTION_INPUTS);
    let mut source = vec![0; ROW_BYTES * live_heads.len()];
    let mut workspace = vec![0; HEADER_BYTES + 8 * live_heads.len()];
    let header = [
        1,
        live_heads.len() as u64,
        u64::from(policy.maximum_retained_records),
        policy.maximum_retained_bytes,
        policy.maximum_retained_tokens,
    ];
    for (bytes, value) in workspace[..40].chunks_exact_mut(8).zip(header) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    for ((row, token), input) in source
        .chunks_exact_mut(ROW_BYTES)
        .zip(workspace[HEADER_BYTES..].chunks_exact_mut(8))
        .zip(live_heads)
    {
        row[..8].copy_from_slice(&input.encoded_bytes.to_le_bytes());
        row[8..]
            .copy_from_slice(&u64::from(protected.contains(&input.record.record_id)).to_le_bytes());
        token.copy_from_slice(&input.token_count.to_le_bytes());
    }
    (source, workspace)
}

pub(super) fn decode(
    live_heads: Vec<CompactionInputRecordV2>,
    source: &[u8],
    workspace: &[u8],
    written: u32,
    reply: &[u8],
) -> Result<Selection, QualifiedCompactionError> {
    let count = live_heads.len();
    assert!(
        reply.len() == REPLY_PREFIX_BYTES + count * 8
            && written as usize == reply.len()
            && source.len() == count * ROW_BYTES
            && workspace.len() == HEADER_BYTES + count * 8
            && reply[64..128] == workspace[..64],
        "HIA compaction retention reply framing differs"
    );
    let word = |index: usize| {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(&reply[index * 8..index * 8 + 8]);
        u64::from_le_bytes(bytes)
    };
    assert!(
        word(0) == 1 && word(2) == count as u64,
        "HIA compaction retention reply identity differs"
    );
    match word(1) {
        0 => {}
        status @ (1 | 2) => {
            assert!(
                reply[24..64].iter().all(|byte| *byte == 0)
                    && reply[128..].iter().all(|byte| *byte == 0),
                "HIA compaction retention error payload differs"
            );
            return Err(if status == 1 {
                QualifiedCompactionError::Arithmetic
            } else {
                QualifiedCompactionError::ProtectedReferencesExceedCapacity
            });
        }
        status => panic!("HIA compaction retention returned an unknown status: {status}"),
    }
    let policy_word = |index: usize| {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(&workspace[index * 8..index * 8 + 8]);
        u64::from_le_bytes(bytes)
    };
    let retained_count = word(3);
    assert!(
        retained_count <= count as u64
            && retained_count <= policy_word(2)
            && word(4) <= policy_word(3)
            && word(5) <= policy_word(4)
            && word(4) <= word(6)
            && word(5) <= word(7),
        "HIA compaction retention counters or policy budgets differ"
    );
    let mut retained_inputs = Vec::new();
    let mut omitted_inputs = Vec::new();
    for (index, input) in live_heads.into_iter().enumerate() {
        match word(16 + index) {
            0 => omitted_inputs.push(input),
            1 => retained_inputs.push(input),
            flag => panic!("HIA compaction retention returned an unknown disposition: {flag}"),
        }
    }
    assert_eq!(
        retained_inputs.len() as u64,
        retained_count,
        "HIA compaction retention disposition count differs"
    );
    Ok(Selection {
        retained_inputs,
        omitted_inputs,
        retained_bytes: word(4),
        retained_tokens: word(5),
        live_source_bytes: word(6),
        live_source_tokens: word(7),
    })
}
