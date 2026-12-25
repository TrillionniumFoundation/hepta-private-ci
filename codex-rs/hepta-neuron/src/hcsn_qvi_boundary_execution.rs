//! Actual QVI carry with explicit drivers and one terminal all-boundary head.
use super::*;
use crate::HcsnQviTree400CallLedgerV1;

/// Crate-private execution state; the public HCSNO002 exit contract is unchanged.
#[derive(Clone, Debug)]
pub(crate) struct BoundaryCursor<'model> {
    owner: &'model HcsnQviBoundaryOutputModelV2,
    source_digest: Digest32,
    input_digest: Digest32,
    observed: [f64; 64],
    initial_identity: HcsnQviInitialIdentityV1,
    encoded: [f64; 5],
    state: qvi::State,
    event_count: [f64; 8],
    maximum_mass_error: f64,
    executed_ticks: usize,
}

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
        let mut cursor = self.start_cursor(input)?;
        cursor.advance_to(depth, cursor.encoded())?;
        cursor.finish()
    }

    pub(crate) fn start_cursor(
        &self,
        input: &HcsnQviObservedImageV1,
    ) -> Result<BoundaryCursor<'_>, HcsnQviBoundaryOutputErrorV2> {
        self.start_cursor_inner(input, None)
    }

    pub(crate) fn start_cursor_accounted(
        &self,
        input: &HcsnQviObservedImageV1,
        ledger: &mut HcsnQviTree400CallLedgerV1,
    ) -> Result<BoundaryCursor<'_>, HcsnQviBoundaryOutputErrorV2> {
        self.start_cursor_inner(input, Some(ledger))
    }

    fn start_cursor_inner(
        &self,
        input: &HcsnQviObservedImageV1,
        mut ledger: Option<&mut HcsnQviTree400CallLedgerV1>,
    ) -> Result<BoundaryCursor<'_>, HcsnQviBoundaryOutputErrorV2> {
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
        if let Some(ledger) = ledger.as_deref_mut() {
            ledger.initialization.attempted += 1;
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
        #[cfg(test)]
        crate::hcsn_qvi_execution_spy::record(/*index*/ 0);
        let initial = self.initial.encode(
            &self.model,
            &HcsnQviInitialInputV1 {
                source_digest: input.source_digest,
                features: encoded,
            },
        )?;
        let state = initial.state().clone();
        let maximum_mass_error = (0..8)
            .map(|cell| (state.mass(cell) - 1.0).abs())
            .fold(/*init*/ 0.0_f64, f64::max);
        if let Some(ledger) = ledger {
            ledger.initialization.completed += 1;
        }
        Ok(BoundaryCursor {
            owner: self,
            source_digest: input.source_digest,
            input_digest: Digest32::of_bytes(&input_bytes),
            observed: input.pixels,
            initial_identity: initial.identity().clone(),
            encoded,
            state,
            event_count: [0.0; 8],
            maximum_mass_error,
            executed_ticks: 0,
        })
    }
}

impl BoundaryCursor<'_> {
    pub(crate) fn input_digest(&self) -> Digest32 {
        self.input_digest
    }

    pub(crate) fn encoded(&self) -> [f64; 5] {
        self.encoded
    }

    pub(crate) fn state(&self) -> &qvi::State {
        &self.state
    }

    pub(crate) fn depth(&self) -> usize {
        self.executed_ticks
    }

    pub(crate) fn readout(&self) -> [f64; 8] {
        self.state
            .boundary
            .map(|b| 2.0 * (b - qvi::LOW) / qvi::SPAN - 1.0)
    }

    /// Commit all actual ticks together, preserving the full 400-dimensional carry.
    pub(crate) fn advance_to(
        &mut self,
        depth: usize,
        driver: [f64; 5],
    ) -> Result<(), HcsnQviBoundaryOutputErrorV2> {
        self.advance_inner(depth, driver, None)
    }

    pub(crate) fn advance_accounted(
        &mut self,
        depth: usize,
        driver: [f64; 5],
        ledger: &mut HcsnQviTree400CallLedgerV1,
    ) -> Result<(), HcsnQviBoundaryOutputErrorV2> {
        self.advance_inner(depth, driver, Some(ledger))
    }

    fn advance_inner(
        &mut self,
        depth: usize,
        driver: [f64; 5],
        mut ledger: Option<&mut HcsnQviTree400CallLedgerV1>,
    ) -> Result<(), HcsnQviBoundaryOutputErrorV2> {
        if !HCSN_QVI_BOUNDARY_OUTPUT_EXITS_V2.contains(&depth) || depth < self.executed_ticks {
            return Err(HcsnQviBoundaryOutputErrorV2::Exit);
        }
        if driver.iter().any(|value| !value.is_finite()) {
            return Err(HcsnQviBoundaryOutputErrorV2::Input);
        }
        let mut next = self.clone();
        while next.executed_ticks < depth {
            if let Some(ledger) = ledger.as_deref_mut() {
                ledger.ticks.attempted += 1;
            }
            #[cfg(test)]
            crate::hcsn_qvi_execution_spy::record(/*index*/ 1);
            let tick = next.owner.model.step(&next.state, driver)?;
            if let Some(ledger) = ledger.as_deref_mut() {
                ledger.ticks.completed += 1;
                #[cfg(test)]
                if ledger.injected_error_after_ticks == Some(ledger.ticks.completed) {
                    return Err(HcsnQviBoundaryOutputErrorV2::NumericalFailure);
                }
            }
            next.state = tick.state;
            for (cell, total) in next.event_count.iter_mut().enumerate() {
                *total += tick.events[cell];
                next.maximum_mass_error = next
                    .maximum_mass_error
                    .max((next.state.mass(cell) - 1.0).abs());
            }
            next.executed_ticks += 1;
        }
        *self = next;
        Ok(())
    }

    /// Consume the carry and perform the paired head once; no future prefix is run.
    pub(crate) fn finish(
        self,
    ) -> Result<HcsnQviBoundaryPairedOutputV2, HcsnQviBoundaryOutputErrorV2> {
        self.finish_inner(None)
    }

    pub(crate) fn finish_accounted(
        self,
        ledger: &mut HcsnQviTree400CallLedgerV1,
    ) -> Result<HcsnQviBoundaryPairedOutputV2, HcsnQviBoundaryOutputErrorV2> {
        self.finish_inner(Some(ledger))
    }

    fn finish_inner(
        self,
        mut ledger: Option<&mut HcsnQviTree400CallLedgerV1>,
    ) -> Result<HcsnQviBoundaryPairedOutputV2, HcsnQviBoundaryOutputErrorV2> {
        let Self {
            owner,
            source_digest,
            input_digest,
            observed,
            initial_identity,
            encoded,
            state,
            event_count,
            maximum_mass_error,
            executed_ticks,
        } = self;
        let boundary_features = state
            .boundary
            .map(|b| 2.0 * (b - qvi::LOW) / qvi::SPAN - 1.0);
        if let Some(ledger) = ledger.as_deref_mut() {
            ledger.paired_head.attempted += 1;
        }
        #[cfg(test)]
        crate::hcsn_qvi_execution_spy::record(/*index*/ 2);
        let logits: [f64; 42] = std::array::from_fn(|j| {
            boundary_features
                .iter()
                .enumerate()
                .map(|(i, value)| value * owner.parameters.head_weights[i][j])
                .sum::<f64>()
                + owner.parameters.head_bias[j]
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
        let mut image = observed;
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
        if let Some(ledger) = ledger {
            ledger.paired_head.completed += 1;
        }
        Ok(HcsnQviBoundaryPairedOutputV2 {
            model_digest: owner.digest,
            checkpoint_digest: owner.parameters.checkpoint_digest,
            source_checkpoint_digest: owner.parameters.source_checkpoint_digest,
            source_digest,
            input_digest,
            initial_identity,
            encoded,
            state,
            boundary_features,
            logits,
            token_probabilities,
            image,
            image_u8,
            exit_depth: executed_ticks,
            executed_ticks,
            charged_units: 3 + executed_ticks,
            event_count,
            maximum_mass_error,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "hcsn_qvi_boundary_accounting_tests.rs"]
mod accounting_tests;
