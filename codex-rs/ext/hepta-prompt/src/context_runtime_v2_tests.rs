use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ContextCompilerRuntimeAttachmentV2;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn attachment_debug_is_redacted_and_source_binding_is_closed() {
    let payload = "sensitive developer policy".to_owned();
    let attachment = ContextCompilerRuntimeAttachmentV2::new(
        StableId::new("compilation-v2".to_owned()).unwrap_or_else(|error| panic!("id: {error:?}")),
        digest("attachment"),
        digest("preparation"),
        Digest32::of_bytes(payload.as_bytes()),
        digest("provider"),
        digest("model"),
        7,
        u64::MAX,
        payload,
    )
    .unwrap_or_else(|error| panic!("attachment: {error}"));
    let rendered = format!("{attachment:?}");
    assert!(!rendered.contains("sensitive developer policy"));
    let (metadata, _) = attachment.into_parts();
    metadata
        .validate()
        .unwrap_or_else(|error| panic!("metadata: {error}"));
}
