//! Actual original QVI steps with an explicit all-boundary terminal readout.
use super::*;

impl HcsnQviBoundaryOutputModelV2 {
    /// Run exactly the requested prefix and then one fused paired projection.
    /// The abstract charge is encoder1 + depth ticks + two decoder outputs.
    pub fn infer_at_exit(
        &self,
        input: &HcsnQviObservedImageV1,
        depth: usize,
    ) -> Result<HcsnQviBoundaryPairedOutputV2, HcsnQviBoundaryOutputErrorV2> {
        if !HCSN_QVI_BOUNDARY_OUTPUT_EXITS_V2.contains(&depth) {
            return Err(HcsnQviBoundaryOutputErrorV2::Exit);
        }
        if input.source_digest.is_zero()
            || input.pixels.iter().enumerate().any(|(i, value)| {
                !value.is_finite() || !(0.0..=1.0).contains(value) || (!visible(i) && *value != 0.0)
            })
        {
            return Err(HcsnQviBoundaryOutputErrorV2::Input);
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
        let mut state = initial.state().clone();
        let mut event_count = [0.0; 8];
        let mut executed_ticks = 0;
        let mut maximum_mass_error = (0..8)
            .map(|cell| (state.mass(cell) - 1.0).abs())
            .fold(/*init*/ 0.0_f64, f64::max);
        for _ in 0..depth {
            let tick = self.model.step(&state, encoded)?;
            state = tick.state;
            for (cell, total) in event_count.iter_mut().enumerate() {
                *total += tick.events[cell];
                maximum_mass_error = maximum_mass_error.max((state.mass(cell) - 1.0).abs());
            }
            executed_ticks += 1;
        }
        let boundary_features = state
            .boundary
            .map(|b| 2.0 * (b - qvi::LOW) / qvi::SPAN - 1.0);
        let logits: [f64; 42] = std::array::from_fn(|j| {
            boundary_features
                .iter()
                .enumerate()
                .map(|(i, value)| value * self.parameters.head_weights[i][j])
                .sum::<f64>()
                + self.parameters.head_bias[j]
        });
        if logits.iter().any(|v| !v.is_finite()) {
            return Err(HcsnQviBoundaryOutputErrorV2::NumericalFailure);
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
        let mut image = input.pixels;
        let mut missing = 0;
        for (index, value) in image.iter_mut().enumerate() {
            if !visible(index) {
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
        let image_u8 = image.map(|value| (255.0 * value).round_ties_even() as u8);
        Ok(HcsnQviBoundaryPairedOutputV2 {
            model_digest: self.digest,
            checkpoint_digest: self.parameters.checkpoint_digest,
            source_checkpoint_digest: self.parameters.source_checkpoint_digest,
            source_digest: input.source_digest,
            input_digest: Digest32::of_bytes(&input_bytes),
            initial_identity: initial.identity().clone(),
            encoded,
            state,
            boundary_features,
            logits,
            token_probabilities,
            image,
            image_u8,
            exit_depth: depth,
            executed_ticks,
            charged_units: 3 + executed_ticks,
            event_count,
            maximum_mass_error,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
