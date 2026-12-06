use std::path::Path;

use crate::AcceptanceError;
use crate::TimeWatermark;
use crate::WATERMARK_FILE;
use crate::WATERMARK_SCHEMA;
use crate::ceremony::path_present;
use crate::ceremony::random_hex;
use crate::durable::canonical_json;
use crate::durable::write_private_atomic_replace;
use crate::invalid;
use crate::model::AcceptanceChallenge;
use crate::receipt_store::read_canonical;

pub(super) fn validate_time_window(
    challenge: &AcceptanceChallenge,
    trusted_now: u64,
) -> Result<(), AcceptanceError> {
    if trusted_now < challenge.not_before_unix_seconds
        || trusted_now < challenge.issued_at_unix_seconds
        || trusted_now >= challenge.expires_at_unix_seconds
    {
        return Err(invalid(
            "trusted host time is outside the signed validity window",
        ));
    }
    Ok(())
}

pub(super) fn advance_time_watermark(
    sidecar: &Path,
    observed: u64,
    trust_policy_sha256: &str,
) -> Result<(), AcceptanceError> {
    let path = sidecar.join(WATERMARK_FILE);
    if path_present(&path)? {
        let (stored, _) = read_canonical::<TimeWatermark>(&path, "trusted-time watermark")?;
        if stored.schema != WATERMARK_SCHEMA
            || stored.schema_version != 1
            || stored.trust_policy_sha256 != trust_policy_sha256
        {
            return Err(invalid(
                "trusted-time watermark has a different policy scope",
            ));
        }
        if observed < stored.last_observed_unix_seconds {
            return Err(invalid(
                "trusted host clock moved behind its durable watermark",
            ));
        }
    }
    let watermark = TimeWatermark {
        last_observed_unix_seconds: observed,
        schema: WATERMARK_SCHEMA.to_string(),
        schema_version: 1,
        trust_policy_sha256: trust_policy_sha256.to_string(),
    };
    let temporary = sidecar.join(format!(
        ".operator-acceptance-watermark-{}.tmp",
        random_hex::<16>()?
    ));
    write_private_atomic_replace(&path, &temporary, &canonical_json(&watermark)?)
}
