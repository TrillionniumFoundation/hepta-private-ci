//! Reverse the declared stored operation graph without recomputing f32 forward.
//! Product and dot residuals are fixed; an observed zero abs anchor is a branch
//! boundary even when the two stored operands differ (including FTZ behavior).

use super::super::valid_native_word;
use super::Error;
use super::Interval;
use super::TaskFeatureLayoutAbsBranchV1 as Branch;
use super::TaskFeatureLayoutAnchorV1 as Anchor;
use super::TaskFeatureLayoutPullbackProgressV1 as Progress;
use super::check;

fn point(value: f32) -> Result<Interval, Error> {
    Interval::point(f64::from(value))
}

fn abs_branch(text: f32, image: f32, actual: f32, seed: Interval) -> Result<Branch, Error> {
    // fabs produces a nonnegative word, including positive zero.
    if actual.is_sign_negative() {
        return Err(Error::ReplayMismatch);
    }
    if actual == 0.0 {
        if seed.lower != 0.0 || seed.upper != 0.0 {
            return Err(Error::UnresolvedBranch);
        }
        return Ok(Branch::ZeroInactive);
    }
    // A nonzero correctly rounded IEEE subtraction preserves the real sign.
    // A source that does not establish this operation profile is not admitted
    // by the custody contract merely because these numeric checks pass.
    if text > image {
        Ok(Branch::Positive)
    } else if text < image {
        Ok(Branch::Negative)
    } else {
        Err(Error::ReplayMismatch)
    }
}

pub(super) fn run(
    output: &mut Progress,
    checkpoint: &mut dyn FnMut() -> bool,
) -> Result<(), Error> {
    for (index, (word, seed)) in output
        .input_words
        .iter()
        .zip(&output.input_cotangents)
        .enumerate()
    {
        if index % 32 == 0 {
            check(checkpoint)?;
        }
        valid_native_word(*word)?;
        Interval::checked(seed.lower, seed.upper)?;
    }
    output
        .anchors
        .try_reserve_exact(/*additional*/ 512)
        .map_err(|_| Error::Capacity)?;
    output
        .text
        .try_reserve_exact(/*additional*/ 512)
        .map_err(|_| Error::Capacity)?;
    output
        .image
        .try_reserve_exact(/*additional*/ 512)
        .map_err(|_| Error::Capacity)?;
    output.dot_anchor = Some(output.input_words[2048]);

    // Column order is fixed. This interval sum encloses the exact real sum of
    // retained product nodes; it does not assert a native parallel reduction tree.
    let mut real_product_sum = Interval::zero();
    for column in 0..512 {
        check(checkpoint)?;
        let text = output.input_words[column];
        let image = output.input_words[512 + column];
        let product = output.input_words[1024 + column];
        let absolute_difference = output.input_words[1536 + column];
        let branch = abs_branch(
            text,
            image,
            absolute_difference,
            output.input_cotangents[1536 + column],
        )?;
        let signed_anchor = match branch {
            Branch::Positive => absolute_difference,
            Branch::Negative => -absolute_difference,
            Branch::ZeroInactive => 0.0,
        };
        output.anchors.push(Anchor {
            column: u16::try_from(column).map_err(|_| Error::Shape)?,
            text,
            image,
            product,
            absolute_difference,
            branch,
            product_residual: point(product)?.sub(point(text)?.mul(point(image)?)?)?,
            signed_difference_residual: point(signed_anchor)?
                .sub(point(text)?.sub(point(image)?)?)?,
        });
        real_product_sum = real_product_sum.add(point(product)?)?;
    }
    output.dot_residual = Some(point(output.input_words[2048])?.sub(real_product_sum)?);

    // Reverse order: dot into product seed; then product into both operands;
    // add the direct concat seed, then the signed abs contribution. No midpoint.
    for column in 0..512 {
        check(checkpoint)?;
        let anchor = &output.anchors[column];
        let product_seed =
            output.input_cotangents[1024 + column].add(output.input_cotangents[2048])?;
        let absolute_seed = output.input_cotangents[1536 + column];
        let signed_absolute_seed = match anchor.branch {
            Branch::Positive => absolute_seed,
            Branch::Negative => absolute_seed.neg(),
            Branch::ZeroInactive => Interval::zero(),
        };
        let text = output.input_cotangents[column]
            .add(product_seed.mul(point(anchor.image)?)?)?
            .add(signed_absolute_seed)?;
        let image = output.input_cotangents[512 + column]
            .add(product_seed.mul(point(anchor.text)?)?)?
            .sub(signed_absolute_seed)?;
        // Commit a complete coordinate pair only; earlier pairs remain on Err.
        output.text.push(text);
        output.image.push(image);
    }
    check(checkpoint)
}
