use crate::training_wire;
use crate::{ScalarCreditCompletionV1, TemporalCreditOwnerBindingV1, TemporalCreditStatusV1};
use codex_hepta_neuron::{CellHeadTrainingErrorV1 as E, CellTrainingDataProfileV1};

pub(crate) struct TemporalProfile;
impl CellTrainingDataProfileV1 for TemporalProfile {
    type Owners = TemporalCreditOwnerBindingV1;
    type Status = TemporalCreditStatusV1;
    const PROFILE_ID: &'static str = "hepta.cell-head-training.extension.scalar-credit";
    const SCHEMA_VERSION: u32 = 1;
    const MAXIMUM_PAYLOAD_BYTES: u32 = 1_048_576;
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        training_wire::owners_bytes(owners)
    }
    fn empty() -> Self::Status {
        TemporalCreditStatusV1::Empty
    }
    fn transition(
        status: &Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E> {
        match status {
            TemporalCreditStatusV1::Empty => Ok(TemporalCreditStatusV1::AdmittedUnknown(Box::new(
                training_wire::decode_admission(owners, payload)?,
            ))),
            TemporalCreditStatusV1::AdmittedUnknown(admission) => {
                training_wire::validate_admission(owners, admission)?;
                let completion =
                    ScalarCreditCompletionV1::from_bytes(payload, &admission.material)?;
                Ok(TemporalCreditStatusV1::Completed {
                    admission: admission.clone(),
                    completion: Box::new(completion),
                })
            }
            TemporalCreditStatusV1::Completed { .. } => Err(E::AttemptAlreadyAdmitted),
        }
    }
}
