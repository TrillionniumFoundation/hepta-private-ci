//! Reuse the original locked, fsynced, witnessed store with a distinct domain.
use super::super::CellHeadTrainingErrorV1 as E;
use super::super::frame_store;
use super::types::CellHeadDualTrainingOwnerBindingV1;
use super::types::CellHeadDualTrainingStatusV1;

pub(super) struct Profile;
pub(super) type Store<W> = frame_store::Store<Profile, W>;
impl frame_store::Profile for Profile {
    type Owners = CellHeadDualTrainingOwnerBindingV1;
    type Status = CellHeadDualTrainingStatusV1;
    const MAGIC: &'static [u8; 8] = b"HPTCDS01";
    const FRAME_DOMAIN: &'static [u8] = b"hepta.cell-head-training.strict-dual-source.frame.v1";
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        super::codec::owners_bytes(owners)
    }
    fn maximum_payload(owners: &Self::Owners) -> u64 {
        owners.budget.maximum_frame_payload_bytes
    }
    fn empty() -> Self::Status {
        CellHeadDualTrainingStatusV1::Empty
    }
    fn append(
        status: Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E> {
        match status {
            CellHeadDualTrainingStatusV1::Empty => {
                Ok(CellHeadDualTrainingStatusV1::AdmittedUnknown(Box::new(
                    super::codec::decode_admission(payload, owners)?,
                )))
            }
            CellHeadDualTrainingStatusV1::AdmittedUnknown(admission) => {
                let outcome = super::outcome::decode(payload, owners, &admission)?;
                Ok(CellHeadDualTrainingStatusV1::OutcomeRecorded {
                    admission,
                    outcome: Box::new(outcome),
                })
            }
            CellHeadDualTrainingStatusV1::OutcomeRecorded { .. } => Err(E::JournalCorrupt),
        }
    }
}
