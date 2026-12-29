//! Full grant-request decision/projection through HIA. Existing digest encoders,
//! authenticated ingress, owner clocks and external authorization remain at
//! their original boundaries. This adapter never issues execution authority.
use super::FeasiblePlanReceiptV1;
use super::GlobalStateSnapshotV1;
use super::GrantRequestSetV1;
use super::PlannerError;
use super::PreparedPlanInputV1;
use codex_hepta_types::AuthorityPosture;

#[path = "grant_requests_native_admission.rs"]
mod admission;
#[path = "grant_requests_native_codec.rs"]
mod codec;

fn boundary<T>(result: Result<T, &'static str>) -> T {
    result.unwrap_or_else(|error| panic!("HIA Control grant-request boundary rejected: {error}"))
}

pub(super) fn request(
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    receipt: &FeasiblePlanReceiptV1,
    now_micros: u64,
) -> Result<GrantRequestSetV1, PlannerError> {
    let source = boundary(codec::encode(snapshot, prepared, receipt, now_micros));
    let mut output = vec![0; codec::REPLY];
    let mut workspace = vec![0; codec::WORK];
    let returned = boundary(
        codex_utils_hia_native::control_grant_requests(&source, &mut output, &mut workspace)
            .map_err(|_| "grant-request borrowed-buffer invocation"),
    );
    if returned as usize != codec::REPLY {
        panic!("HIA Control grant-request boundary rejected: unexpected native return");
    }
    let requests = boundary(admission::decode(&source, &output))?;
    let request_set_digest = super::digest_grant_requests(receipt.receipt_digest, &requests);
    Ok(GrantRequestSetV1 {
        plan_receipt_digest: receipt.receipt_digest,
        requests,
        request_set_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "grant_requests_native_tests.rs"]
mod tests;
