//! Read-only projection of the original Root clock. It is not a clock owner.

use serde::Deserialize;
use serde::Serialize;

/// Public read-only projection, containing no signing material or grant.
/// `ceiling_unix_ms` is a durable upper bound, never a current timestamp. A
/// receiver must match the actual Linux boot ID, project elapsed BOOTTIME from
/// the anchor, and refuse observations beyond this ceiling. Feed freshness and
/// revocation-head/authority-epoch binding remain the host loader's responsibility.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostAuthorityClockProjection {
    pub schema_version: u32,
    pub boot_id: String,
    pub anchor_boottime_ns: u64,
    pub anchor_unix_ms: u64,
    pub ceiling_unix_ms: u64,
}
