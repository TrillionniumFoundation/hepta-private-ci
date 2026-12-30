//! Typed requests delegated to the existing production semantic transaction.
//!
//! This adapter never opens a writer or accepts a serialized authority. It does
//! not split a domain mutation from its lease admission, outbox terminal or
//! private atomic marker. Unknown outcomes propagate without an automatic retry.

use codex_hepta_types::Digest32;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStoreError;
use crate::ForgetMemoryDraft;
use crate::InventoryCellAddressV1;
use crate::InventoryCellOwnerV1;
use crate::InventoryCellRecordV1;
use crate::InventoryCellWriteModeV1;
use crate::KgFactSetDraft;
use crate::LedgerSourceKind;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::ProductionCognitiveMutation;
use crate::ProductionCognitiveMutationError;
use crate::ProductionCognitiveMutationReceiptV1;
use crate::SourceDraft;
use crate::StableMemoryId;
use crate::cognitive_store::unavailable;

use super::invalid;
use super::inventory_cell_stable_key;
use super::provenance_error;

impl InventoryCellOwnerV1 {
    /// Access and scope must still come from the authenticated host. A model
    /// proposal or an inventory payload does not mint the retained capability.
    pub async fn write_inventory_cell(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        record: &InventoryCellRecordV1,
        mode: InventoryCellWriteModeV1,
    ) -> Result<ProductionCognitiveMutationReceiptV1, ProductionCognitiveMutationError> {
        self.store().authorize(access, scope)?;
        let (source, draft) = revision_inputs(scope, record, mode)?;
        let facts = KgFactSetDraft::default();
        match mode {
            InventoryCellWriteModeV1::Create => {
                self.mutation
                    .remember_with_kg(access, &source, &draft, &facts)
                    .await
            }
            InventoryCellWriteModeV1::Correct { expected_revision } => {
                let id = StableMemoryId::for_key(self.owner_agent_id(), scope, &draft.stable_key);
                self.writer
                    .inventory_cell_committed_revision(
                        access,
                        &id,
                        expected_revision,
                        &record.address(),
                    )
                    .await
                    .map_err(provenance_error)?;
                self.mutation
                    .correct_with_kg(
                        access,
                        &id,
                        expected_revision,
                        &source,
                        &draft.revision,
                        &facts,
                    )
                    .await
            }
        }
    }

    /// A withdrawn address remains a tombstone. Neither a failed transaction
    /// nor an unproven legacy row becomes a fresh typed write authorization.
    pub async fn forget_inventory_cell(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        address: &InventoryCellAddressV1,
        expected_revision: u64,
        reason: &str,
        now_unix_seconds: i64,
    ) -> Result<ProductionCognitiveMutationReceiptV1, ProductionCognitiveMutationError> {
        self.store().authorize(access, scope)?;
        let (source, draft) =
            forget_inputs(scope, address, expected_revision, reason, now_unix_seconds)?;
        let id = StableMemoryId::for_key(
            self.owner_agent_id(),
            scope,
            &inventory_cell_stable_key(address)?,
        );
        self.writer
            .inventory_cell_committed_revision(access, &id, expected_revision, address)
            .await
            .map_err(provenance_error)?;
        self.mutation
            .forget_with_kg(access, &id, expected_revision, &source, &draft)
            .await
    }
}

/// Pure canonical inputs shared by the write adapter and historical readback.
/// Constructing these values conveys no capability and performs no I/O.
pub(crate) fn revision_inputs(
    scope: &CognitiveScope,
    record: &InventoryCellRecordV1,
    mode: InventoryCellWriteModeV1,
) -> Result<(SourceDraft, MemoryDraft), CognitiveStoreError> {
    record.validate().map_err(invalid)?;
    let stable_key = inventory_cell_stable_key(&record.address())?;
    let revision = match mode {
        InventoryCellWriteModeV1::Create => 1,
        InventoryCellWriteModeV1::Correct { expected_revision } => expected_revision
            .checked_add(/*rhs*/ 1)
            .filter(|revision| *revision > 1)
            .ok_or_else(|| invalid("memory revision overflow or zero predecessor"))?,
    };
    let content = serde_json::to_string(record).map_err(unavailable)?;
    let source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: format!("{stable_key}:revision:{revision}"),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: record.effective_at as i64,
    };
    let revision = MemoryRevisionDraft {
        scope: scope.clone(),
        content,
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: record.effective_at as i64,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    };
    Ok((
        source,
        MemoryDraft {
            stable_key,
            revision,
        },
    ))
}

pub(crate) fn forget_inputs(
    scope: &CognitiveScope,
    address: &InventoryCellAddressV1,
    expected_revision: u64,
    reason: &str,
    now_unix_seconds: i64,
) -> Result<(SourceDraft, ForgetMemoryDraft), CognitiveStoreError> {
    if expected_revision == 0
        || now_unix_seconds < 0
        || reason.trim().is_empty()
        || reason.len() > 256
        || reason.contains('\0')
    {
        return Err(invalid("memory withdrawal predecessor, time or reason"));
    }
    let stable_key = inventory_cell_stable_key(address)?;
    let source = SourceDraft {
        scope: scope.clone(),
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: format!(
            "{stable_key}:withdraw:{expected_revision}:{}",
            Digest32::of_bytes(reason.as_bytes())
        ),
        content: reason.as_bytes().to_vec(),
        observed_at_unix_seconds: now_unix_seconds,
    };
    let draft = ForgetMemoryDraft {
        scope: scope.clone(),
        reason: reason.to_owned(),
        valid_from_unix_seconds: now_unix_seconds,
        citations: Vec::new(),
    };
    Ok((source, draft))
}
