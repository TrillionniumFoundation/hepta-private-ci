// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//! Cancel the positive gamma98 denominator before comparing a saved slack.
//!
//! All operations are bounded signed dyadics. The source never evaluates H,
//! scores, a graph, gradients, edits or general rational division.
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;
use core::cmp::Ordering;

pub const Q_WORDS: usize = 147;
pub const PROFILE: &str = "hepta.renewal.fixed-endpoint-tight-reserve49-rn98.v1";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum InputScope {
    /// B0 and D are arithmetic facts about all supplied 294 finite words.
    /// Their checkpoint identity and the saved slack are still unauthenticated.
    EndpointWordsChecked,
    /// The caller supplied B0, D and s; no word array or row audit was read.
    UnboundSavedScalars,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BoundStatus {
    ConditionalPositiveSupport,
    OutsideCoordinateBudget,
    NonPositiveReserve,
    FiniteRangeNotEstablished,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum InputRefusal {
    Arithmetic(Refusal),
    NegativeB0,
    NegativeD,
}
impl From<Refusal> for InputRefusal {
    fn from(value: Refusal) -> Self {
        Self::Arithmetic(value)
    }
}

/// Opaque bounds derived from the complete supplied arrays, not an identity seal.
#[derive(Clone, Debug)]
pub struct EndpointBounds {
    b0: Dyadic,
    d: Dyadic,
}
impl EndpointBounds {
    pub fn b0(&self) -> &Dyadic {
        &self.b0
    }
    pub fn maximum_coordinate_difference(&self) -> &Dyadic {
        &self.d
    }

    /// A previously authenticated all-row minimum must be bound by the owner.
    /// The opaque result itself grants neither model nor transaction authority.
    pub fn inspect_saved_minimum(
        &self,
        minimum_inner_slack: &Dyadic,
        work: &mut Work,
    ) -> Result<ArithmeticCertificate, InputRefusal> {
        inspect(
            &self.b0,
            &self.d,
            minimum_inner_slack,
            InputScope::EndpointWordsChecked,
            work,
        )
    }
}

/// No public constructor can set a successful status or a claimed margin.
#[derive(Clone, Debug)]
pub struct ArithmeticCertificate {
    scope: InputScope,
    status: BoundStatus,
    b0: Dyadic,
    d: Dyadic,
    minimum_inner_slack: Dyadic,
    positive_denominator: Dyadic,
    cleared_reserve: Option<Dyadic>,
    cleared_finite_margin: Option<Dyadic>,
}
impl ArithmeticCertificate {
    pub fn scope(&self) -> InputScope {
        self.scope
    }
    pub fn status(&self) -> BoundStatus {
        self.status
    }
    pub fn b0(&self) -> &Dyadic {
        &self.b0
    }
    pub fn maximum_coordinate_difference(&self) -> &Dyadic {
        &self.d
    }
    pub fn minimum_inner_slack(&self) -> &Dyadic {
        &self.minimum_inner_slack
    }
    pub fn positive_denominator(&self) -> &Dyadic {
        &self.positive_denominator
    }
    /// R has the same sign as this value; R=N/(2^53-98).
    pub fn cleared_reserve(&self) -> Option<&Dyadic> {
        self.cleared_reserve.as_ref()
    }
    /// Positive iff the conservative all-intermediate bound is below MAX_F64.
    pub fn cleared_finite_margin(&self) -> Option<&Dyadic> {
        self.cleared_finite_margin.as_ref()
    }
    /// Scalar arithmetic never authenticates external semantic premises.
    pub fn external_premises_authenticated(&self) -> bool {
        false
    }
    /// This new sufficient certificate cannot relabel an earlier inner check.
    pub fn original_acceptance_modified(&self) -> bool {
        false
    }
}

fn absolute(value: &Dyadic, zero: &Dyadic, work: &mut Work) -> Result<Dyadic, Refusal> {
    if value.components().0 {
        zero.subtract(value, work)
    } else {
        Ok(value.clone())
    }
}

/// Derive B0=||parent_Q147||1/2 and D=max|final_Q147-parent_Q147|.
///
/// Input slices have exactly147 words each. The caller owns Work on every error.
/// The words are decoded as exact finite binary64 values; no floating operation
/// or parameter application occurs. Checkpoint SHA/provenance is a separate gate.
pub fn derive_endpoint_bounds(
    parent: &[u64; Q_WORDS],
    endpoint: &[u64; Q_WORDS],
    work: &mut Work,
) -> Result<EndpointBounds, Refusal> {
    let zero = Dyadic::from_scaled_i64(0, 0, work)?;
    let half = Dyadic::from_scaled_i64(1, -1, work)?;
    let mut total_absolute_parent = zero.clone();
    let mut largest_difference = zero.clone();
    for index in 0..Q_WORDS {
        let old = Dyadic::from_f64_word(parent[index], work)?;
        let new = Dyadic::from_f64_word(endpoint[index], work)?;
        let difference = new.subtract(&old, work)?;
        let magnitude = absolute(&difference, &zero, work)?;
        if magnitude.compare(&largest_difference, work)? == Ordering::Greater {
            largest_difference = magnitude;
        }
        total_absolute_parent = total_absolute_parent.add(&absolute(&old, &zero, work)?, work)?;
    }
    let b0 = total_absolute_parent.multiply(&half, work)?;
    Ok(EndpointBounds {
        b0,
        d: largest_difference,
    })
}

/// Evaluate unbound saved scalar claims without reading any model or H.
///
/// A caller must not promote this result to an authenticated cell certificate
/// merely because it supplied hash strings or asserted a complete audit.
pub fn inspect_saved_scalars(
    b0: &Dyadic,
    d: &Dyadic,
    minimum_inner_slack: &Dyadic,
    work: &mut Work,
) -> Result<ArithmeticCertificate, InputRefusal> {
    inspect(
        b0,
        d,
        minimum_inner_slack,
        InputScope::UnboundSavedScalars,
        work,
    )
}

fn inspect(
    b0: &Dyadic,
    d: &Dyadic,
    s: &Dyadic,
    scope: InputScope,
    work: &mut Work,
) -> Result<ArithmeticCertificate, InputRefusal> {
    let zero = Dyadic::from_scaled_i64(0, 0, work)?;
    if b0.compare(&zero, work)? == Ordering::Less {
        return Err(InputRefusal::NegativeB0);
    }
    if d.compare(&zero, work)? == Ordering::Less {
        return Err(InputRefusal::NegativeD);
    }
    // Both constants are exact integers; no F64 construction or division.
    let denominator = Dyadic::from_scaled_i64((1_i64 << 53) - 98, 0, work)?;
    let mut certificate = ArithmeticCertificate {
        scope,
        status: BoundStatus::OutsideCoordinateBudget,
        b0: b0.clone(),
        d: d.clone(),
        minimum_inner_slack: s.clone(),
        positive_denominator: denominator.clone(),
        cleared_reserve: None,
        cleared_finite_margin: None,
    };
    if d.compare(b0, work)? == Ordering::Greater {
        return Ok(certificate);
    }
    let c98 = Dyadic::from_scaled_i64(98, 0, work)?;
    let c51 = Dyadic::from_scaled_i64(51, 0, work)?;
    let scale = Dyadic::from_scaled_i64(1, 53, work)?;
    let eta = Dyadic::from_scaled_i64(1, -1074, work)?;
    let max_finite = Dyadic::from_scaled_i64((1_i64 << 53) - 1, 971, work)?;
    let unused_coordinate_budget = b0.subtract(d, work)?;
    let signed_saved_slack = denominator.multiply(s, work)?;
    let recovered_error = c98.multiply(&unused_coordinate_budget, work)?;
    let n = signed_saved_slack.add(&recovered_error, work)?;
    let t = c51.multiply(b0, work)?;
    let underflow_numerator = c98.multiply(&eta, work)?;
    let intermediate_numerator = scale.multiply(&t.add(&underflow_numerator, work)?, work)?;
    let maximum_numerator = denominator.multiply(&max_finite, work)?;
    let finite_margin = maximum_numerator.subtract(&intermediate_numerator, work)?;
    let strictly_positive = n.compare(&zero, work)? == Ordering::Greater;
    let finite = finite_margin.compare(&zero, work)? == Ordering::Greater;
    certificate.status = if !finite {
        BoundStatus::FiniteRangeNotEstablished
    } else if !strictly_positive {
        BoundStatus::NonPositiveReserve
    } else {
        BoundStatus::ConditionalPositiveSupport
    };
    certificate.cleared_reserve = Some(n);
    certificate.cleared_finite_margin = Some(finite_margin);
    Ok(certificate)
}
