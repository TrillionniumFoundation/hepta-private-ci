use codex_hepta_memory_retrieval::RetrievalReceipt;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::step_receipt;
use crate::adapter_context::append_field;
use crate::adapter_context::append_digest_field;
use crate::adapter_context::digest_bytes;

fn digest_retrieval_result(receipt: &RetrievalReceipt) -> Digest32 {
    let result_count = u64::try_from(receipt.results.len()).unwrap_or(u64::MAX);
    let omitted_count = u64::try_from(receipt.omitted_count).unwrap_or(u64::MAX);
    let result_count_bytes = result_count.to_be_bytes();
    let omitted_count_bytes = omitted_count.to_be_bytes();
    let mut bytes = b"hepta.cell-role.memory-read-output.v1".to_vec();
    append_digest_field(&mut bytes, receipt.snapshot_digest);
    append_digest_field(&mut bytes, receipt.receipt_digest);
    append_field(&mut bytes, result_count_bytes.as_slice());
    append_field(&mut bytes, omitted_count_bytes.as_slice());
    for result in &receipt.results {
        let total_score = result.total_score.raw().to_be_bytes();
        let lexical_score = result.lexical_score.raw().to_be_bytes();
        let graph_score = result.graph_score.raw().to_be_bytes();
        let freshness_score = result.freshness_score.raw().to_be_bytes();
        append_field(&mut bytes, result.record_id.as_str().as_bytes());
        append_digest_field(&mut bytes, result.record_digest);
        append_field(&mut bytes, total_score.as_slice());
        append_field(&mut bytes, lexical_score.as_slice());
        append_field(&mut bytes, graph_score.as_slice());
        append_field(&mut bytes, freshness_score.as_slice());
    }
    Digest32::of_bytes(&bytes)
}

/// Typed memory recall result backed by `hepta-memory-retrieval`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadResultV1 {
    pub recall_receipt_digest: Digest32,
    pub snapshot_digest: Digest32,
    pub result_count: u32,
    pub omitted_count: u32,
    pub freshness_bound_digest: Digest32,
}

pub struct MemoryReadAdapterV1;

impl MemoryReadAdapterV1 {
    pub const OWNER_MODULE: &'static str = "hepta-memory-retrieval::retrieve";

    pub fn adapt(
        context: &CellAdapterContextV1,
        receipt: &RetrievalReceipt,
    ) -> Result<CellRoleStepV1<MemoryReadResultV1>, CellRoleAdapterErrorV1> {
        let freshness_bound_digest = digest_bytes(
            b"hepta.cell-role.memory-read-freshness.v1",
            &[
                receipt.snapshot_digest.as_array(),
                receipt.receipt_digest.as_array(),
            ],
        );
        if receipt.snapshot_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("snapshot"));
        }
        if receipt.receipt_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("retrieval receipt"));
        }
        let result_digest = digest_retrieval_result(receipt);
        let result = MemoryReadResultV1 {
            recall_receipt_digest: receipt.receipt_digest,
            snapshot_digest: receipt.snapshot_digest,
            result_count: u32::try_from(receipt.results.len()).unwrap_or(u32::MAX),
            omitted_count: u32::try_from(receipt.omitted_count).unwrap_or(u32::MAX),
            freshness_bound_digest,
        };
        let step = step_receipt(
            context,
            CellRoleV1::MemoryRead,
            context.state_predecessor_digest,
            result_digest,
            0,
            0,
            CellStepStatusV1::Accepted,
        )?;
        Ok(CellRoleStepV1 {
            result,
            receipt: step,
        })
    }
}

