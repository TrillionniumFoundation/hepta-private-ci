use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_types::StableId;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::step_receipt;
use crate::adapter_context::digest_bytes;

fn digest_evaluator_result(result: &EvaluatorResultV1) -> Digest32 {
    let selected = result
        .selected_candidate
        .as_ref()
        .map_or(&[][..], |id| id.as_str().as_bytes());
    digest_bytes(
        b"hepta.cell-role.evaluator-output.v1",
        &[
            result.decision_receipt_digest.as_array(),
            result.calibration_artifact_digest.as_array(),
            result.ood_artifact_digest.as_array(),
            result.disposition_digest.as_array(),
            selected,
            &[u8::from(result.abstained)],
            &[u8::from(result.slow_path)],
        ],
    )
}

/// Typed evaluator/calibration result backed by intuition's complete-candidate
/// calibrated decision.  It remains advisory and cannot execute an action.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EvaluatorResultV1 {
    pub decision_receipt_digest: Digest32,
    pub calibration_artifact_digest: Digest32,
    pub ood_artifact_digest: Digest32,
    pub disposition_digest: Digest32,
    pub selected_candidate: Option<StableId>,
    pub abstained: bool,
    pub slow_path: bool,
}

pub struct EvaluatorAdapterV1;

impl EvaluatorAdapterV1 {
    pub const OWNER_MODULE: &'static str = "hepta-intuition::decide_calibrated";

    pub fn adapt(
        context: &CellAdapterContextV1,
        receipt: &CalibratedIntuitionReceiptV1,
        uncertainty_ppm: u32,
        ood_ppm: u32,
    ) -> Result<CellRoleStepV1<EvaluatorResultV1>, CellRoleAdapterErrorV1> {
        let (selected_candidate, abstained, slow_path) = match &receipt.disposition {
            CalibratedDispositionV1::Selected(id) => (Some(id.clone()), false, false),
            CalibratedDispositionV1::Abstained(_) => (None, true, false),
            CalibratedDispositionV1::SlowPath(_) => (None, false, true),
        };
        let disposition_digest = digest_bytes(
            b"hepta.cell-role.evaluator-disposition.v1",
            &[
                receipt.receipt_digest.as_array(),
                &[u8::from(abstained), u8::from(slow_path)],
            ],
        );
        let result = EvaluatorResultV1 {
            decision_receipt_digest: receipt.receipt_digest,
            calibration_artifact_digest: receipt.calibration_artifact_digest,
            ood_artifact_digest: receipt.ood_artifact_digest,
            disposition_digest,
            selected_candidate,
            abstained,
            slow_path,
        };
        if receipt.receipt_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("decision receipt"));
        }
        if receipt.calibration_artifact_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("calibration artifact"));
        }
        if receipt.ood_artifact_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("OOD artifact"));
        }
        let result_digest = digest_evaluator_result(&result);
        let status = if result.abstained {
            CellStepStatusV1::Abstained
        } else if result.slow_path {
            CellStepStatusV1::SlowPath
        } else {
            CellStepStatusV1::Accepted
        };
        let step = step_receipt(
            context,
            CellRoleV1::Evaluator,
            context.state_predecessor_digest,
            result_digest,
            uncertainty_ppm,
            ood_ppm,
            status,
        )?;
        Ok(CellRoleStepV1 {
            result,
            receipt: step,
        })
    }
}

