//! Original raw profile over the common two-frame witnessed store.

use super::frame_store;
use super::*;

pub(super) struct RawProfile;
pub(super) type Store<W> = frame_store::Store<RawProfile, W>;

impl frame_store::Profile for RawProfile {
    type Owners = CellHeadTrainingOwnerBindingV1;
    type Status = CellHeadTrainingStatusV1;
    const MAGIC: &'static [u8; 8] = b"HPTCTB01";
    const FRAME_DOMAIN: &'static [u8] = b"hepta.cell-head-training.budgeted-raw.frame.v1";

    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        codec::owners_bytes(owners)
    }
    fn maximum_payload(owners: &Self::Owners) -> u64 {
        owners.budget.maximum_frame_payload_bytes
    }
    fn empty() -> Self::Status {
        CellHeadTrainingStatusV1::Empty
    }
    fn append(
        status: Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E> {
        match status {
            CellHeadTrainingStatusV1::Empty => Ok(CellHeadTrainingStatusV1::AdmittedUnknown(
                Box::new(codec::decode_admission(payload, owners)?),
            )),
            CellHeadTrainingStatusV1::AdmittedUnknown(admission) => {
                let completion = Box::new(super::completion::decode(payload, &admission)?);
                Ok(CellHeadTrainingStatusV1::Completed {
                    admission,
                    completion,
                })
            }
            CellHeadTrainingStatusV1::Completed { .. } => Err(E::JournalCorrupt),
        }
    }
}
