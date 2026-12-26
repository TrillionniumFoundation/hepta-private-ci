//! Original complete strict input validation before descriptive Replay projection.
use super::super::CellHeadTrainingErrorV1 as E;
use super::types::CellHeadDualTrainingInputsV1;
use super::types::CellHeadDualTrainingOwnerBindingV1;
use super::types::CellHeadDualTrainingPreviewV1;
use super::types::CellHeadDualTrainingUseV1;
use crate::CellHeadDualSourceRowsViewV1;
use crate::cell_head_dual_update::material;

fn view(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    inputs: &CellHeadDualTrainingInputsV1,
) -> Result<CellHeadDualSourceRowsViewV1, E> {
    let facts = super::material::validate_inputs(owners, inputs)?;
    let material: material::Material =
        serde_json::from_slice(&inputs.material_observations).map_err(|_| E::JournalCorrupt)?;
    CellHeadDualSourceRowsViewV1::from_material(&material, facts.scope.digest())
}
impl CellHeadDualTrainingUseV1<'_> {
    pub(crate) fn validated_source_rows(&self) -> Result<CellHeadDualSourceRowsViewV1, E> {
        view(self.owners, self.inputs)
    }
}
impl CellHeadDualTrainingPreviewV1 {
    pub(crate) fn validated_source_rows(&self) -> Result<CellHeadDualSourceRowsViewV1, E> {
        view(&self.owners, &self.inputs)
    }
}
