use std::fmt;

use codex_hepta_types::Digest32;

use crate::ContextRealizedItemV2;
use crate::SerializedContextV2;

pub struct RedactedRealizedItemV2<'a>(pub &'a ContextRealizedItemV2);

impl fmt::Debug for RedactedRealizedItemV2<'_> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContextRealizedItemV2")
            .field("item_id", &self.0.item_id)
            .field("role", &self.0.role)
            .field("content_bytes", &self.0.content.len())
            .field("content_digest", &Digest32::of_bytes(&self.0.content))
            .finish()
    }
}

pub struct RedactedSerializedContextV2<'a>(pub &'a SerializedContextV2);

impl fmt::Debug for RedactedSerializedContextV2<'_> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("SerializedContextV2")
            .field("payload_bytes", &self.0.payload().len())
            .field("payload_digest", &self.0.receipt().payload_digest())
            .field(
                "serialized_token_count",
                &self.0.receipt().serialized_token_count(),
            )
            .field("receipt_digest", &self.0.receipt().receipt_digest())
            .finish()
    }
}

#[cfg(test)]
#[path = "redacted_tests.rs"]
mod tests;
