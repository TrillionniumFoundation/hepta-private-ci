//! Data-only original routing for cold readback. No decoder returns a preview,
//! source owner, update authority or live training permit.

use super::CellHeadSourceSetTrainingOwnerBindingV1;
use super::CellHeadSourceSetTrainingPreviewV1;
use super::E;
use super::codec;
use crate::CellUpdateRequestV1;
use crate::cell_head_update::request;

const DOMAIN: &str = "hepta.cell-head-training.strict-source-set.cold-route.v1";
const MAXIMUM_BYTES: usize = 4 * 1_048_576;

/// The host independently retains this original routing data before admitting
/// an attempt. Decoding it never authorizes a new fit or authenticates a source.
/// The original journal and independent witness still validate their history.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceSetTrainingColdRouteV1 {
    pub owners: CellHeadSourceSetTrainingOwnerBindingV1,
    pub request: CellUpdateRequestV1,
}

impl CellHeadSourceSetTrainingColdRouteV1 {
    pub fn from_preview(preview: &CellHeadSourceSetTrainingPreviewV1) -> Self {
        Self {
            owners: preview.owners().clone(),
            request: preview.inputs().request.clone(),
        }
    }

    pub fn to_bytes(&self) -> Result<Vec<u8>, E> {
        if self.owners.attempt_id != self.request.proposal_id {
            return Err(E::ContextMismatch);
        }
        // Reuse the exact existing canonical formats rather than maintaining
        // another interpretation of grants, scope, masks or update budgets.
        let owners =
            String::from_utf8(codec::owners_bytes(&self.owners)?).map_err(|_| E::InvalidInput)?;
        let request =
            String::from_utf8(request::encode(&self.request)?).map_err(|_| E::InvalidInput)?;
        super::encode(&(DOMAIN, owners, request), MAXIMUM_BYTES as u64)
    }

    pub fn from_bytes(bytes: &[u8]) -> Result<Self, E> {
        if bytes.len() > MAXIMUM_BYTES {
            return Err(E::CapacityExceeded);
        }
        let (domain, owners, request): (String, String, String) =
            serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
        if domain != DOMAIN {
            return Err(E::JournalCorrupt);
        }
        let value = Self {
            owners: codec::decode_owners(owners.as_bytes())?,
            request: request::decode(request.as_bytes())?,
        };
        if value.to_bytes()? != bytes {
            return Err(E::JournalCorrupt);
        }
        Ok(value)
    }
}
