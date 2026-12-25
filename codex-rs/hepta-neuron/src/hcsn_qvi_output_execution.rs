//! Shared actual carry for static exits and the independent visible controller.
use super::*;

#[derive(Clone, Debug)]
pub(crate) struct OutputCursor<'model> {
    owner: &'model HcsnQviOutputModelV1,
    source_digest: Digest32,
    input_digest: Digest32,
    observed_pixels: [f64; 64],
    initial_identity: HcsnQviInitialIdentityV1,
    encoded: [f64; 5],
    state: qvi::State,
    readout_sum: [f64; 4],
    event_count: [f64; 8],
    maximum_mass_error: f64,
    depth: usize,
}

impl HcsnQviOutputModelV1 {
    pub(crate) fn start_cursor(
        &self,
        input: &HcsnQviObservedImageV1,
    ) -> Result<OutputCursor<'_>, HcsnQviOutputErrorV1> {
        if input.source_digest.is_zero()
            || input.pixels.iter().enumerate().any(|(i, v)| {
                !v.is_finite() || !(0.0..=1.0).contains(v) || (!visible(i) && *v != 0.0)
            })
        {
            return Err(HcsnQviOutputErrorV1::Input);
        }
        let mut input_bytes = b"hepta.hcsn.qvi.observed-checkerboard.v1".to_vec();
        for value in input.pixels {
            input_bytes.extend_from_slice(&value.to_le_bytes());
        }
        let encoded = std::array::from_fn(|j| {
            let sum = input
                .pixels
                .iter()
                .enumerate()
                .map(|(i, value)| {
                    (value - self.parameters.observed_fit_mean[i])
                        * self.parameters.encoder_weights[i][j]
                })
                .sum::<f64>();
            (sum + self.parameters.encoder_bias[j]).tanh()
        });
        let initial = self.initial.encode(
            &self.model,
            &HcsnQviInitialInputV1 {
                source_digest: input.source_digest,
                features: encoded,
            },
        )?;
        let state = initial.state().clone();
        let maximum_mass_error = (0..8)
            .map(|i| (state.mass(i) - 1.0).abs())
            .fold(/*init*/ 0.0_f64, f64::max);
        Ok(OutputCursor {
            owner: self,
            source_digest: input.source_digest,
            input_digest: Digest32::of_bytes(&input_bytes),
            observed_pixels: input.pixels,
            initial_identity: initial.identity().clone(),
            encoded,
            state,
            readout_sum: [0.0; 4],
            event_count: [0.0; 8],
            maximum_mass_error,
            depth: 0,
        })
    }
}

impl OutputCursor<'_> {
    pub(crate) fn depth(&self) -> usize {
        self.depth
    }

    /// Candidate carry is committed only after the entire requested prefix succeeds.
    pub(crate) fn advance_to(&mut self, depth: usize) -> Result<(), HcsnQviOutputErrorV1> {
        if !HCSN_QVI_OUTPUT_EXITS_V1.contains(&depth) || depth < self.depth {
            return Err(HcsnQviOutputErrorV1::Exit);
        }
        let mut next = self.clone();
        while next.depth < depth {
            let tick = next.owner.model.step(&next.state, next.encoded)?;
            next.state = tick.state;
            for (i, total) in next.readout_sum.iter_mut().enumerate() {
                *total += 2.0 * (next.state.boundary[4 + i] - qvi::LOW) / qvi::SPAN - 1.0;
            }
            for (i, total) in next.event_count.iter_mut().enumerate() {
                *total += tick.events[i];
                next.maximum_mass_error = next
                    .maximum_mass_error
                    .max((next.state.mass(i) - 1.0).abs());
            }
            next.depth += 1;
        }
        *self = next;
        Ok(())
    }

    fn readout(&self) -> [f64; 8] {
        std::array::from_fn(|i| {
            if i < 4 && self.depth > 0 {
                self.readout_sum[i] / self.depth as f64
            } else {
                2.0 * (self.state.boundary[4 + i % 4] - qvi::LOW) / qvi::SPAN - 1.0
            }
        })
    }

    /// Whitelisted current law/readout/input and pre-decision resource state.
    pub(crate) fn visible_features(
        &self,
        remaining_budget: usize,
    ) -> Result<[f64; 415], HcsnQviOutputErrorV1> {
        if remaining_budget > 71 {
            return Err(HcsnQviOutputErrorV1::Input);
        }
        let mut output = [0.0; 415];
        output[..8].copy_from_slice(
            &self
                .state
                .boundary
                .map(|b| 2.0 * (b - qvi::LOW) / qvi::SPAN - 1.0),
        );
        for (cell, row) in self.state.active.iter().enumerate() {
            output[8 + cell * qvi::ACTIVE..8 + (cell + 1) * qvi::ACTIVE].copy_from_slice(row);
        }
        for (cell, row) in self.state.age.iter().enumerate() {
            output[328 + cell * qvi::AGE..328 + (cell + 1) * qvi::AGE].copy_from_slice(row);
        }
        output[392..400].copy_from_slice(&self.state.escape);
        output[400..408].copy_from_slice(&self.readout());
        output[408..413].copy_from_slice(&self.encoded);
        output[413] = self.depth as f64 / 64.0;
        output[414] = remaining_budget as f64 / 71.0;
        Ok(output)
    }

    /// Consumes the cursor; the paired head projection can execute only here.
    pub(crate) fn finish(
        self,
        controller_calls: usize,
    ) -> Result<HcsnQviPairedOutputV1, HcsnQviOutputErrorV1> {
        let stage = HCSN_QVI_OUTPUT_EXITS_V1
            .iter()
            .position(|depth| *depth == self.depth)
            .ok_or(HcsnQviOutputErrorV1::Exit)?;
        if controller_calls != 0 && controller_calls != stage + 1 {
            return Err(HcsnQviOutputErrorV1::Exit);
        }
        let features = self.readout();
        let logits: [f64; 42] = std::array::from_fn(|j| {
            features
                .iter()
                .enumerate()
                .map(|(i, f)| f * self.owner.parameters.head_weights[i][j])
                .sum::<f64>()
                + self.owner.parameters.head_bias[j]
        });
        if logits.iter().any(|v| !v.is_finite()) {
            return Err(HcsnQviOutputErrorV1::NumericalFailure);
        }
        let maximum = logits[..10]
            .iter()
            .copied()
            .fold(f64::NEG_INFINITY, f64::max);
        let mut token_probabilities: [f64; 10] =
            std::array::from_fn(|i| (logits[i] - maximum).exp());
        let total = token_probabilities.iter().sum::<f64>();
        for probability in &mut token_probabilities {
            *probability /= total;
        }
        let mut image = self.observed_pixels;
        let mut missing = 0;
        for (i, value) in image.iter_mut().enumerate() {
            if !visible(i) {
                let logit = logits[10 + missing];
                let e = (-logit.abs()).exp();
                *value = if logit >= 0.0 {
                    1.0 / (1.0 + e)
                } else {
                    e / (1.0 + e)
                };
                missing += 1;
            }
        }
        let image_u8 = image.map(|v| (v * 255.0).round_ties_even() as u8);
        Ok(HcsnQviPairedOutputV1 {
            model_digest: self.owner.digest,
            checkpoint_digest: self.owner.parameters.checkpoint_digest,
            source_digest: self.source_digest,
            input_digest: self.input_digest,
            initial_identity: self.initial_identity,
            encoded: self.encoded,
            state: self.state,
            readout_sum: self.readout_sum,
            features,
            logits,
            token_probabilities,
            image,
            image_u8,
            exit_depth: self.depth,
            executed_ticks: self.depth,
            charged_units: 3 + self.depth + controller_calls,
            event_count: self.event_count,
            maximum_mass_error: self.maximum_mass_error,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
