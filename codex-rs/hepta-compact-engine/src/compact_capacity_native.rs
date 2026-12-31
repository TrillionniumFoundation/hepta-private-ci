//! Native capacity decision; the durable owner retains all resource ownership.
use super::CompactionCapacityUsageV2;
use super::CompactionCapacityViolationV2;

const SOURCE_BYTES: usize = 64;
const REPLY_BYTES: usize = 96;

#[cfg(feature = "hia-native")]
pub(super) fn validate(
    usage: CompactionCapacityUsageV2,
) -> Result<(), CompactionCapacityViolationV2> {
    let source = encode(usage);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::compact_capacity(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA compaction capacity ABI failed: {error}"));
    decode(&source, written, &reply)
}

pub(super) fn encode(usage: CompactionCapacityUsageV2) -> [u8; SOURCE_BYTES] {
    let counts = [
        usage.semantic_payload_bytes,
        usage.source_metadata_bytes,
        usage.receipts_and_proof_bytes,
        usage.archive_bytes,
        usage.durable_transaction_bytes,
        usage.transient_memory_bytes,
    ];
    let mut source = [0; SOURCE_BYTES];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    for (bytes, count) in source[8..56].chunks_exact_mut(8).zip(counts) {
        let count = u64::try_from(count)
            .unwrap_or_else(|_| panic!("usize fits the locked HIA u64 profile"));
        bytes.copy_from_slice(&count.to_le_bytes());
    }
    source
}

pub(super) fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), CompactionCapacityViolationV2> {
    assert!(
        written == REPLY_BYTES as u32
            && reply[..8] == 1_u64.to_le_bytes()
            && reply[16..80] == source[..]
            && reply[80..] == [0; 16],
        "HIA compaction capacity reply framing differs"
    );
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(bytes) {
        0 => Ok(()),
        1 => Err(CompactionCapacityViolationV2::SemanticPayload),
        2 => Err(CompactionCapacityViolationV2::SourceMetadata),
        3 => Err(CompactionCapacityViolationV2::ReceiptsAndProof),
        4 => Err(CompactionCapacityViolationV2::Archive),
        5 => Err(CompactionCapacityViolationV2::DurableTransaction),
        6 => Err(CompactionCapacityViolationV2::TransientMemory),
        status => panic!("HIA compaction capacity returned an unknown status: {status}"),
    }
}
