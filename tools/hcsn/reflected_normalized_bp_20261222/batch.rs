//! Only the returned proposal gradient changes; the saved full VJP stays original.
use crate::coordinates::Effective;
use crate::coordinates::{self};
use crate::data::Result;
use crate::network::Network;
pub use crate::original_batch::effective_json;
pub use crate::original_batch::evaluate_samples;
pub use crate::original_batch::fit_panel;
pub use crate::original_batch::load_batch;
pub use crate::original_batch::Arm;
pub use crate::original_batch::Baseline;
pub use crate::original_batch::Sample;
pub use crate::original_batch::BATCH_SIZE;
pub use crate::original_batch::ROUNDS;
pub use crate::original_batch::STEP;
use crate::records::Ledger;
use crate::records::{self};
use std::path::Path;

pub fn unit_gradient(gradient: &Effective) -> Result<Effective> {
    if gradient.iter().flatten().any(|value| !value.is_finite()) {
        return Err("nonfinite effective gradient cannot be normalized".into());
    }
    let maximum = coordinates::infinity_norm(gradient);
    if maximum == 0.0 {
        return Ok(*gradient);
    }
    // Divide before multiplying by STEP in the inherited driver. This also
    // handles a nonzero subnormal maximum without an overflowing reciprocal.
    Ok(gradient.map(|row| row.map(|value| value / maximum)))
}

pub fn baseline(
    net: &Network,
    samples: &[Sample],
    arm: Arm,
    directory: &Path,
    ledger: &mut Ledger,
) -> Result<Baseline> {
    if arm != Arm::BpSearch
        || samples.len() != BATCH_SIZE
        || samples
            .iter()
            .any(|sample| sample.inputs.len() != 80 || sample.label >= 10)
    {
        return Err("normalized arm requires BP search and exactly32 sequences of80 steps".into());
    }
    let mut result = crate::original_batch::baseline(net, samples, arm, directory, ledger)?;
    let gradient = result
        .effective_gradient
        .ok_or("missing effective32 full-VJP gradient")?;
    let unit = unit_gradient(&gradient)?;
    records::save_json(
        &directory.join("NORMALIZATION.json"),
        &records::object(&[
            (
                "rule",
                records::quote("normalize original effective mean gradient before -0.01 scaling"),
            ),
            (
                "original_maxabs",
                records::number(coordinates::infinity_norm(&gradient)),
            ),
            ("original_effective_mean32", effective_json(&gradient)),
            ("unit_effective_mean32", effective_json(&unit)),
            (
                "zero_gradient",
                (coordinates::infinity_norm(&gradient) == 0.0).to_string(),
            ),
            ("full_vjp_parameters", "166".to_owned()),
            ("used_effective_coordinates", "32".to_owned()),
            ("frozen_raw_coordinates", "134".to_owned()),
        ]),
    )?;
    result.effective_gradient = Some(unit);
    Ok(result)
}
