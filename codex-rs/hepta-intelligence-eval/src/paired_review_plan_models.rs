//! Original unsealed-plan enum encodings shared by the paired source codec.
use crate::EvaluationClaimScopeV1;
use crate::EvaluationDirectionV1;
use crate::MetricRoleV2;
use crate::qualification_archive_codec::*;
use codex_hepta_types::FixedQ32;

impl Wire for EvaluationClaimScopeV1 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        match self {
            Self::Qualification => 0_u8.write(output),
            Self::SystemLongitudinal => 1_u8.write(output),
        }
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        match u8::read(input)? {
            0 => Ok(Self::Qualification),
            1 => Ok(Self::SystemLongitudinal),
            _ => Err(invalid()),
        }
    }
}

impl Wire for EvaluationDirectionV1 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        match self {
            Self::Maximize => 0_u8.write(output),
            Self::Minimize => 1_u8.write(output),
        }
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        match u8::read(input)? {
            0 => Ok(Self::Maximize),
            1 => Ok(Self::Minimize),
            _ => Err(invalid()),
        }
    }
}

impl Wire for MetricRoleV2 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        match self {
            Self::PrimarySuperiority {
                minimum_improvement,
            } => {
                0_u8.write(output)?;
                minimum_improvement.write(output)
            }
            Self::NonInferiority { maximum_regression } => {
                1_u8.write(output)?;
                maximum_regression.write(output)
            }
            Self::AbsoluteConstraint => 2_u8.write(output),
        }
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        match u8::read(input)? {
            0 => Ok(Self::PrimarySuperiority {
                minimum_improvement: FixedQ32::read(input)?,
            }),
            1 => Ok(Self::NonInferiority {
                maximum_regression: FixedQ32::read(input)?,
            }),
            2 => Ok(Self::AbsoluteConstraint),
            _ => Err(invalid()),
        }
    }
}
