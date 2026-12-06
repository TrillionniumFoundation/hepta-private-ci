//! Ordered schema definitions verified before accepting a durable store.

pub(super) const MATRIX_DISPATCH_SCHEMA_SOURCES: &[&str] = &[
    include_str!("../migrations/0006_matrix_dispatch_ledger.sql"),
    include_str!("../migrations/0007_matrix_claim_fencing.sql"),
    include_str!("../migrations/0008_matrix_content_binding.sql"),
    include_str!("../migrations/0009_matrix_legacy_content_holds.sql"),
    include_str!("../migrations/0010_matrix_entered_use_proofs.sql"),
    include_str!("../migrations/0011_matrix_legacy_hold_remediation.sql"),
    include_str!("../migrations/0012_matrix_terminal_any_entered_attempt.sql"),
    include_str!("../migrations/0013_matrix_inbox_recovery.sql"),
    include_str!("../migrations/0014_active_redaction_quarantine.sql"),
    include_str!("../migrations/0015_matrix_turn_recovery.sql"),
];
