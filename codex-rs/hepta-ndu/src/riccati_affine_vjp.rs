//! Bounded pullbacks of TWO existing affine blocks, under an explicit extension.
//! Q24 truncation, input RNE, Encoder execution, reset, and decision flags are
//! NOT differentiated. Caller-supplied row cotangents are conditional claims;
//! the graph/account binding does not establish their model-chain provenance.

use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::ModalityProjectorV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::EpisodeRiccatiGraphV1;
use super::credit::RiccatiCotangentQ32V1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;

#[path = "riccati_affine_vjp_kernel.rs"]
mod kernel;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ContinuousAffineBackendV1 {
    PresentModalityProjector,
    CellHeadRows,
}

/// All coordinates refer to normalized real W/Q24, b/Q24, and x/Q24.
/// This binds an explicit claim, not an authority or proof of global credit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContinuousAffineSeedV1 {
    pub parameter_digest: Digest32,
    pub input_feature_digest: Digest32,
    pub cotangents: Vec<RiccatiCotangentQ32V1>,
}

/// Divide either signed numerator by 2^56. No float or extra rounding is used.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ContinuousAffineDyadicQ56V1 {
    pub lower_numerator: i128,
    pub upper_numerator: i128,
}

impl ContinuousAffineDyadicQ56V1 {
    /// Optional outward conversion for a subsequent Q32-seeded affine block.
    /// Negative values use floor/ceil, never the native forward's truncation.
    pub fn outward_q32(self) -> Result<RiccatiCotangentQ32V1, ContinuousAffineVjpErrorV1> {
        let scale = 1_i128 << 24;
        if self.lower_numerator > self.upper_numerator {
            return Err(ContinuousAffineVjpErrorV1::CotangentRange);
        }
        let lower = self.lower_numerator.div_euclid(scale);
        let upper = self.upper_numerator.div_euclid(scale)
            + i128::from(self.upper_numerator.rem_euclid(scale) != 0);
        if lower < -(1_i128 << 48) || upper > (1_i128 << 48) {
            return Err(ContinuousAffineVjpErrorV1::CotangentRange);
        }
        Ok(RiccatiCotangentQ32V1 {
            lower_raw: i64::try_from(lower).map_err(|_| ContinuousAffineVjpErrorV1::Arithmetic)?,
            upper_raw: i64::try_from(upper).map_err(|_| ContinuousAffineVjpErrorV1::Arithmetic)?,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContinuousAffineBindingV1 {
    pub graph_digest: Digest32,
    pub backend: ContinuousAffineBackendV1,
    pub source_id: StableId,
    pub generation: Generation,
    pub parameter_digest: Digest32,
    pub input_feature_digest: Digest32,
    pub batch_request_id: Option<StableId>,
    pub batch_input_digest: Option<Digest32>,
    pub encoder_digest: Option<Digest32>,
    pub seed_digest: Digest32,
    pub input_width: usize,
    pub row_count: usize,
}

/// frozen_residual/Q24^2 = native_value - unrounded_affine_value at the base.
/// Freeze it in the declared extension; differentiating it would cancel the VJP.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ContinuousAffineRowV1 {
    pub native_q24: i64,
    pub affine_numerator_q48: i128,
    pub frozen_residual_numerator_q48: i128,
    pub cotangent: RiccatiCotangentQ32V1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ContinuousAffineVjpErrorV1 {
    ReusedAttempt,
    Unwound,
    IncompleteGraph,
    Binding,
    Shape,
    CotangentRange,
    NativeInputRange,
    NativeOutputRange,
    Boundary,
    Arithmetic,
    Work(EpisodeWorkFailureV1),
}
impl fmt::Display for ContinuousAffineVjpErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for ContinuousAffineVjpErrorV1 {}

/// A private, non-Clone attempt; Err retains every completed numeric prefix.
/// Only completed() permits using the arrays as a complete pullback. In
/// particular, zero entries in a failed partial input sum are not derivatives.
#[derive(Debug, Default)]
pub struct ContinuousAffineVjpProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    binding: Option<ContinuousAffineBindingV1>,
    rows: Vec<ContinuousAffineRowV1>,
    weights: Vec<ContinuousAffineDyadicQ56V1>,
    biases: Vec<ContinuousAffineDyadicQ56V1>,
    inputs: Vec<ContinuousAffineDyadicQ56V1>,
    native_abstain: Option<bool>,
    first_error: Option<ContinuousAffineVjpErrorV1>,
    charged_work_units: u64,
}
impl ContinuousAffineVjpProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn binding(&self) -> Option<&ContinuousAffineBindingV1> {
        self.binding.as_ref()
    }
    pub fn rows(&self) -> &[ContinuousAffineRowV1] {
        &self.rows
    }
    pub fn weight_cotangents(&self) -> &[ContinuousAffineDyadicQ56V1] {
        &self.weights
    }
    pub fn bias_cotangents(&self) -> &[ContinuousAffineDyadicQ56V1] {
        &self.biases
    }
    pub fn input_cotangents(&self) -> &[ContinuousAffineDyadicQ56V1] {
        &self.inputs
    }
    pub fn native_abstain(&self) -> Option<bool> {
        self.native_abstain
    }
    /// A caught unwind retains work and partial arrays; a recorded Err wins.
    /// This exclusive attempt is not externally observable while running.
    pub fn first_error(&self) -> Option<&ContinuousAffineVjpErrorV1> {
        self.first_error.as_ref().or(self
            .in_flight
            .then_some(&ContinuousAffineVjpErrorV1::Unwound))
    }
    pub fn charged_work_units(&self) -> u64 {
        self.charged_work_units
    }
}

enum Source<'a> {
    Projector(&'a ModalityProjectorV1, &'a [i64]),
    Head(&'a CellHeadV1, &'a SharedFeatureBatchV1),
}
struct View<'a> {
    backend: ContinuousAffineBackendV1,
    source_id: &'a StableId,
    generation: Generation,
    parameter_digest: Digest32,
    input: &'a [i64],
    weights: &'a [i64],
    biases: &'a [i64],
    width: usize,
    rows: usize,
    head_uncertainty: Option<(usize, i64)>,
    batch: Option<&'a SharedFeatureBatchV1>,
}

impl Source<'_> {
    fn view(&self) -> Result<View<'_>, ContinuousAffineVjpErrorV1> {
        use ContinuousAffineVjpErrorV1 as Failure;
        Ok(match self {
            Self::Projector(projector, input) => View {
                backend: ContinuousAffineBackendV1::PresentModalityProjector,
                source_id: projector.modality_id(),
                generation: projector.generation(),
                parameter_digest: projector.projector_digest(),
                input,
                weights: projector.weights_q24(),
                biases: projector.bias_q24(),
                width: projector.input_width(),
                rows: projector.output_width(),
                head_uncertainty: None,
                batch: None,
            },
            Self::Head(head, batch) => {
                if head.encoder_digest() != batch.encoder_digest()
                    || head.generation() != batch.generation()
                {
                    return Err(Failure::Binding);
                }
                View {
                    backend: ContinuousAffineBackendV1::CellHeadRows,
                    source_id: head.cell_id(),
                    generation: head.generation(),
                    parameter_digest: head.head_digest(),
                    input: batch
                        .features_for_cell(head.cell_id())
                        .ok_or(Failure::Binding)?,
                    weights: head.weights_q24(),
                    biases: head.bias_q24(),
                    width: head.input_width(),
                    rows: head.action_width() + 2,
                    head_uncertainty: Some((head.action_width() + 1, head.abstain_threshold_q24())),
                    batch: Some(batch),
                }
            }
        })
    }
}

struct AttemptGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for AttemptGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound affine VJP"));
        }
    }
}

impl EpisodeRiccatiGraphV1 {
    /// Recompute this existing present-modality affine block from its immutable
    /// parameters. A missing-modality branch has a different (constant) map and
    /// must not be represented by calling this function with invented input.
    /// The row seed is supplied by the caller, not derived from the graph here.
    pub fn continuous_present_projector_pullback(
        &mut self,
        projector: &ModalityProjectorV1,
        input_q24: &[i64],
        seed: &ContinuousAffineSeedV1,
        output: &mut ContinuousAffineVjpProgressV1,
    ) -> Result<(), ContinuousAffineVjpErrorV1> {
        self.affine_pullback(Source::Projector(projector, input_q24), seed, output)
    }

    /// The batch is the existing private feature artifact for this actual head.
    /// Only its action/value/uncertainty affine ROWS are differentiated, never
    /// abstention, argmax, an environment law, or the driver's Encoder weights.
    pub fn continuous_cell_head_pullback(
        &mut self,
        head: &CellHeadV1,
        batch: &SharedFeatureBatchV1,
        seed: &ContinuousAffineSeedV1,
        output: &mut ContinuousAffineVjpProgressV1,
    ) -> Result<(), ContinuousAffineVjpErrorV1> {
        self.affine_pullback(Source::Head(head, batch), seed, output)
    }

    fn affine_pullback(
        &mut self,
        source: Source<'_>,
        seed: &ContinuousAffineSeedV1,
        output: &mut ContinuousAffineVjpProgressV1,
    ) -> Result<(), ContinuousAffineVjpErrorV1> {
        use ContinuousAffineVjpErrorV1 as Failure;
        if output.started {
            return Err(Failure::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let initial = self.counter.spent();
        let mut guard = AttemptGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = (|| {
            self.counter.charge(1).map_err(Failure::Work)?;
            output.charged_work_units = self.counter.spent() - initial;
            if !self.progress.completed || self.progress.first_error.is_some() {
                return Err(Failure::IncompleteGraph);
            }
            let graph = self.progress.graph_digest.ok_or(Failure::Binding)?;
            // Pay before even the bounded batch-id lookup or metadata copy.
            self.counter.charge(1024).map_err(Failure::Work)?;
            output.charged_work_units = self.counter.spent() - initial;
            let view = source.view()?;
            run(graph, &view, seed, &mut self.counter, initial, output)
        })();
        guard.returned = true;
        output.in_flight = false;
        output.charged_work_units = self.counter.spent() - initial;
        match &result {
            Ok(()) => output.completed = true,
            Err(error) => {
                output.first_error = Some(error.clone());
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("affine VJP"));
            }
        }
        result
    }
}

fn run(
    graph: Digest32,
    view: &View<'_>,
    seed: &ContinuousAffineSeedV1,
    counter: &mut EpisodeCounter,
    initial: u64,
    output: &mut ContinuousAffineVjpProgressV1,
) -> Result<(), ContinuousAffineVjpErrorV1> {
    use ContinuousAffineVjpErrorV1 as Failure;
    let count = view.width.checked_mul(view.rows).ok_or(Failure::Shape)?;
    if !(1..=4096).contains(&view.width)
        || !(1..=1024).contains(&view.rows)
        || count > 262_144
        || view.input.len() != view.width
        || view.weights.len() != count
        || view.biases.len() != view.rows
        || seed.cotangents.len() != view.rows
    {
        return Err(Failure::Shape);
    }
    // Prepay validation, hashes, native replay, allocations, and every VJP term.
    // Structural units are NOT CPU time, utility fees, or an Encoder admission.
    counter
        .charge(64 * (count + view.width + view.rows) as u64)
        .map_err(Failure::Work)?;
    output.charged_work_units = counter.spent() - initial;
    if seed.parameter_digest != view.parameter_digest
        || seed.input_feature_digest != canonical_shared_encoder_feature_digest_v1(view.input)
    {
        return Err(Failure::Binding);
    }
    for value in &seed.cotangents {
        if value.lower_raw > value.upper_raw
            || value.lower_raw < -(1_i64 << 48)
            || value.upper_raw > (1_i64 << 48)
        {
            return Err(Failure::CotangentRange);
        }
    }
    for value in view.input {
        if value.unsigned_abs() > kernel::NATIVE_LIMIT as u64 {
            return Err(Failure::NativeInputRange);
        }
        if value.unsigned_abs() == kernel::NATIVE_LIMIT as u64 {
            return Err(Failure::Boundary);
        }
    }
    let mut bytes = b"hepta.ndu.continuous-affine.seed.v1\0".to_vec();
    bytes.extend_from_slice(seed.parameter_digest.as_array());
    bytes.extend_from_slice(seed.input_feature_digest.as_array());
    for value in &seed.cotangents {
        bytes.extend_from_slice(&value.lower_raw.to_be_bytes());
        bytes.extend_from_slice(&value.upper_raw.to_be_bytes());
    }
    output.binding = Some(ContinuousAffineBindingV1 {
        graph_digest: graph,
        backend: view.backend,
        source_id: view.source_id.clone(),
        generation: view.generation,
        parameter_digest: view.parameter_digest,
        input_feature_digest: seed.input_feature_digest,
        batch_request_id: view.batch.map(|batch| batch.request_id().clone()),
        batch_input_digest: view.batch.map(SharedFeatureBatchV1::input_digest),
        encoder_digest: view.batch.map(SharedFeatureBatchV1::encoder_digest),
        seed_digest: Digest32::of_bytes(&bytes),
        input_width: view.width,
        row_count: view.rows,
    });
    output.rows.reserve(view.rows);
    output.weights.reserve(count);
    output.biases.reserve(view.rows);
    output.inputs = vec![ContinuousAffineDyadicQ56V1::default(); view.width];
    kernel::pullback(view, &seed.cotangents, counter, output)
}

#[cfg(test)]
#[path = "riccati_affine_vjp_unwind_tests.rs"]
mod unwind_tests;
