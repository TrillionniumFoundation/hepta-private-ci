# v2/notification.rs — full semantic read

85f blob 8cca97ccd163b132a705f91135260a0bfe473812; 2194 bytes; lines 1–67 EOF. The six structs are DeprecationNoticeNotification, WarningNotification, GuardianWarningNotification, StrictReviewRequiredNotification, ErrorNotification and ServerRequestResolvedNotification. Error preserves typed TurnError, will_retry, thread_id and turn_id. The retry comment promises a transient event does not interrupt a turn; the actual sender/state behavior belongs to the previously read bespoke handler. StrictReviewRequired carries a millisecond timestamp; Resolved carries the original RequestId.

This is serde/TS/schema surface, not delivery, persistence, process completion, media encoding, billing or NDU evaluation. One file is credited; referenced types are not. Fixed main e336fc408c75453cd1f33fc5e8ca0b0b34c4896b is byte-identical. No tests or execution.
