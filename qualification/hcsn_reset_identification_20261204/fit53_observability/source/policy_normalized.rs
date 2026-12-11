// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Exactly row-normalized law bands derived from the admitted native model and State.
//!
//! Policy features, selected actions, charge words and positive support are unchanged.
//! No serialized certificate, graph, likelihood or observation-count summary is accepted.

use super::policy_interval::Band;
use super::*;
use serde_json::{json, Value};

const ROW_DEVIATION: f64 = 9.313_225_746_154_785e-10; // 2^-30.
pub(super) const BRANCH_ERROR: f64 = 1.818_989_403_545_856_5e-12; // 2^-39.

#[derive(Clone, Copy)]
pub(super) struct NormalizedLaw {
    a: f64,
    b: f64,
    cmin: f64,
    cmax: f64,
}

fn positive_ratio(numerator: Band, denominator: Band) -> Result<Band> {
    ensure!(
        numerator.lo >= 0. && denominator.lo > 0.,
        "normalized-law ratio requires positive denominator"
    );
    Band::checked(
        if numerator.lo == 0. {
            0.
        } else {
            (numerator.lo / denominator.hi).next_down()
        },
        if numerator.hi == 0. {
            0.
        } else {
            (numerator.hi / denominator.lo).next_up()
        },
    )
}

fn power(value: f64, exponent: usize) -> Result<Band> {
    let mut result = Band::point(1.);
    for _ in 0..exponent {
        result = result.multiply(Band::point(value))?;
    }
    Ok(result)
}

fn history(public: &Public, state: &State) -> Result<(usize, usize)> {
    ensure!(
        state.tick <= 6 && state.history.len() <= 3,
        "normalized-law history budget"
    );
    let mut previous = 0;
    for observation in &state.history {
        ensure!(
            observation.observation_tick > previous
                && observation.observation_tick <= state.tick
                && observation.source_tick < observation.observation_tick
                && observation.observation <= 1
                && observation.reliability.to_bits()
                    == public.reliability[observation.observation_tick - 1].to_bits(),
            "normalized-law history is not the native current-at-due sequence"
        );
        previous = observation.observation_tick;
    }
    Ok((previous, state.history.len()))
}

impl NormalizedLaw {
    /// Called after Engine::new and the existing posterior numerical admission.
    pub(super) fn new(model: &Checkpoint) -> Result<Self> {
        let normal = std::hint::black_box(f64::MIN_POSITIVE);
        let half = std::hint::black_box(0.5_f64);
        ensure!(
            (normal * half).to_bits() == 1_u64 << 51,
            "normalized-law arithmetic requires gradual underflow"
        );
        ensure!(
            (1..=24).contains(&model.core.tables.len()),
            "normalized-law transition table count"
        );
        let mut a = f64::INFINITY;
        let mut b = f64::NEG_INFINITY;
        for table in &model.core.tables {
            ensure!(table.matrix.len() == 33, "normalized-law matrix rows");
            for row in &table.matrix {
                ensure!(row.len() == 33, "normalized-law matrix columns");
                let mut sum = Band::point(0.);
                for value in row {
                    ensure!(
                        value.is_finite() && *value >= 0.,
                        "normalized-law matrix entry"
                    );
                    sum = sum.add(Band::point(*value))?;
                }
                ensure!(
                    sum.lo >= 1. - ROW_DEVIATION && sum.hi <= 1. + ROW_DEVIATION,
                    "transition row lies outside the normalized-law theorem"
                );
                a = a.min(sum.lo);
                b = b.max(sum.hi);
            }
        }
        ensure!(model.confusion.len() == 2, "normalized-law decoder rows");
        let mut cmin = f64::INFINITY;
        let mut cmax = f64::NEG_INFINITY;
        for row in &model.confusion {
            ensure!(row.len() == 2, "normalized-law decoder columns");
            let mut sum = Band::point(0.);
            for value in row {
                ensure!(
                    value.is_finite() && (1. / 128. ..=1.).contains(value),
                    "decoder entry lies outside the normalized-law theorem"
                );
                sum = sum.add(Band::point(*value))?;
            }
            ensure!(
                sum.lo >= 1. - ROW_DEVIATION && sum.hi <= 1. + ROW_DEVIATION,
                "decoder row lies outside the normalized-law theorem"
            );
            cmin = cmin.min(sum.lo);
            cmax = cmax.max(sum.hi);
        }
        Ok(Self { a, b, cmin, cmax })
    }

    fn factors(&self, ell: usize, m: usize, k: usize, extra: usize) -> Result<Band> {
        ensure!(
            ell <= k && k <= 6 && m <= 3 && extra <= 1,
            "normalized-law path exponent budget"
        );
        let low = positive_ratio(
            power(self.a, ell)?.multiply(power(self.cmin, m)?)?,
            power(self.b, k)?.multiply(power(self.cmax, m + extra)?)?,
        )?;
        let high = positive_ratio(
            power(self.b, ell)?.multiply(power(self.cmax, m)?)?,
            power(self.a, k)?.multiply(power(self.cmin, m + extra)?)?,
        )?;
        Band::checked(low.lo, high.hi)
    }

    fn enclose(
        &self,
        raw: f64,
        error: f64,
        history: (usize, usize),
        k: usize,
        extra: usize,
        cap: Band,
    ) -> Result<Band> {
        ensure!(
            raw.is_finite() && raw >= 0.,
            "nonfinite or negative raw probability"
        );
        let raw_band = Band::checked((raw - error).next_down().max(0.), (raw + error).next_up())?;
        // Only nonnegativity is imposed before the multiplicative change of law.
        // A raw-table mass may exceed one; the upper simplex cap belongs here.
        raw_band
            .multiply(self.factors(history.0, history.1, k, extra)?)?
            .intersect(Band::checked(0., cap.hi.min(1.))?)
    }

    pub(super) fn endpoint(&self, public: &Public, state: &State, raw: f64) -> Result<Band> {
        self.enclose(
            raw,
            b49::POSTERIOR_ERROR,
            history(public, state)?,
            6,
            0,
            Band::point(1.),
        )
    }

    pub(super) fn branches(
        &self,
        public: &Public,
        state: &State,
        action: usize,
        outcomes: &[(f64, Option<Completion>)],
    ) -> Result<Vec<Band>> {
        let summary = history(public, state)?;
        let Some(tick) = due_request(public, state, action)? else {
            ensure!(
                outcomes.len() == 1 && outcomes[0].0 == 1. && outcomes[0].1.is_none(),
                "normalized deterministic row differs from the native event"
            );
            return Ok(vec![Band::point(1.)]);
        };
        ensure!(
            tick == state.tick + 1 && outcomes.len() == 3,
            "native due branch layout"
        );
        let failure = public.failure_probability;
        let total = Band::point(1.).sub(Band::point(failure))?;
        let mut bands = Vec::with_capacity(3);
        for (index, (mass, completion)) in outcomes.iter().enumerate() {
            let completion = completion
                .as_ref()
                .context("native due completion absent")?;
            ensure!(
                completion.observation_tick == tick
                    && completion.failure == (index == 0)
                    && completion.observation
                        == if index == 0 {
                            None
                        } else {
                            Some((index - 1) as u8)
                        },
                "normalized branch role differs from the internally generated completion"
            );
            if index == 0 {
                ensure!(
                    mass.to_bits() == failure.to_bits(),
                    "native failure weight differs"
                );
                bands.push(Band::point(failure));
            } else if failure == 1. {
                ensure!(*mass == 0., "impossible native successful branch");
                bands.push(Band::point(0.));
            } else {
                // With admitted C_min and row mass, both exact and computed
                // successful branches are positive normal values for every f<1.
                ensure!(*mass > 0., "normalized-law positive support was lost");
                bands.push(self.enclose(*mass, BRANCH_ERROR, summary, tick, 1, total)?);
            }
        }
        if failure < 1. {
            bands[1] = bands[1].intersect(total.sub(bands[2])?)?;
            bands[2] = bands[2].intersect(total.sub(bands[1])?)?;
        }
        Ok(bands)
    }

    pub(super) fn report(self) -> Value {
        json!({
            "law": "exact row-normalized stored T and C; exact complements of reliability and failure",
            "T_min_lower": self.a, "T_max_upper": self.b,
            "C_min_lower": self.cmin, "C_max_upper": self.cmax,
            "posterior_absolute_error_bound": b49::POSTERIOR_ERROR,
            "branch_absolute_error_bound": BRANCH_ERROR,
            "history_source": "ordered successful observations in internally generated full State",
            "probability_source": "Engine endpoint bank and native completion weights",
            "policy_features": "unchanged native raw-table encoder; actual candidate and baseline forward",
            "zero_support_extended": false,
            "market_law_authenticated": false,
            "epistemic_uncertainty_claimed": false
        })
    }
}

#[cfg(test)]
#[path = "policy_normalized_tests.rs"]
mod tests;
