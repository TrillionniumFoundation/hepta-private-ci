use codex_hepta_types::StableId;

use crate::ContextRealizedItemV2;
use crate::ContextRoleV2;

use super::RedactedRealizedItemV2;

#[test]
fn realized_item_debug_wrapper_never_prints_payload() {
    let item = ContextRealizedItemV2 {
        item_id: StableId::new("redacted-item".to_owned())
            .unwrap_or_else(|error| panic!("id: {error:?}")),
        role: ContextRoleV2::TrustedInstruction,
        content: b"top secret prompt bytes".to_vec(),
    };
    let rendered = format!("{:?}", RedactedRealizedItemV2(&item));
    assert!(!rendered.contains("top secret prompt bytes"));
    assert!(rendered.contains("content_digest"));
}
