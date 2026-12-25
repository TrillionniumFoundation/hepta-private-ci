//! Compatibility exports for the original root Memory Cell projection API.
//!
//! The historical shadow namespace and root exports use the same types and
//! validation. The original wire contracts and projection tests remain active.

pub use crate::memory_cell_shadow::MAX_MEMORY_CELL_ACTIVE_CELLS;
pub use crate::memory_cell_shadow::MAX_MEMORY_CELL_MODALITIES;
pub use crate::memory_cell_shadow::MAX_MEMORY_CELL_POPULATIONS;
pub use crate::memory_cell_shadow::MAX_MEMORY_CELL_STATE_BYTES;
pub use crate::memory_cell_shadow::MAX_MEMORY_CELL_TRANSIENT_BYTES;
pub use crate::memory_cell_shadow::MEMORY_CELL_MANIFEST_SCHEMA_VERSION;
pub use crate::memory_cell_shadow::MEMORY_CELL_RECEIPT_SCHEMA_VERSION;
pub use crate::memory_cell_shadow::MEMORY_CELL_SPLIT_CHILDREN;
pub use crate::memory_cell_shadow::MEMORY_CELL_SPLIT_SCHEMA_VERSION;
pub use crate::memory_cell_shadow::MEMORY_CELL_TICK_SCHEMA_VERSION;
pub use crate::memory_cell_shadow::MemoryCellManifestV1;
pub use crate::memory_cell_shadow::MemoryCellResourceUsageV1;
pub use crate::memory_cell_shadow::MemoryCellRoleV1;
pub use crate::memory_cell_shadow::MemoryCellSplitProposalV1;
pub use crate::memory_cell_shadow::MemoryCellStatusV1;
pub use crate::memory_cell_shadow::MemoryCellTickInputV1;
pub use crate::memory_cell_shadow::MemoryCellTickReceiptV1;

#[cfg(test)]
#[path = "memory_cell_projection_tests.rs"]
mod tests;
