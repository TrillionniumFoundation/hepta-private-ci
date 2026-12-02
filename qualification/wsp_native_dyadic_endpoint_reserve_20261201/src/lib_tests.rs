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
//! Two fixed public checks for exact sign, strict ties and scope separation.
use super::*;
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Limits;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;
use core::cmp::Ordering;

fn work() -> Work {
    Work::new(Limits {
        magnitude_bits: 8192,
        absolute_exponent: 8192,
        operation_attempts: 50_000,
        limb_iterations: 1_000_000,
    })
    .unwrap()
}
fn integer(value: i64, work: &mut Work) -> Dyadic {
    Dyadic::from_scaled_i64(value, 0, work).unwrap()
}
fn emit_return<T: core::fmt::Debug, E: core::fmt::Debug>(
    name: &str,
    returned: &Result<T, E>,
    work: &Work,
) {
    println!("RESERVE_RAW_RETURN {} {:?}", name, returned);
    println!("RESERVE_RAW_WORK {} {:?}", name, work);
    use std::io::Write;
    std::io::stdout().flush().unwrap();
}

fn emit_dyadic(name: &str, value: &Dyadic) {
    let (negative, exponent, limbs) = value.components();
    println!(
        "RESERVE_SCALAR {{\"name\":\"{}\",\"negative\":{},\"exponent\":{},\"limbs_le\":{:?}}}",
        name, negative, exponent, limbs
    );
}
fn emit_certificate(name: &str, value: &ArithmeticCertificate) {
    println!(
		"RESERVE_DECISION {{\"name\":\"{}\",\"status\":\"{:?}\",\"input_scope\":\"{:?}\",\"external_premises_authenticated\":{},\"original_acceptance_modified\":{}}}",
		name,
		value.status(),
		value.scope(),
		value.external_premises_authenticated(),
		value.original_acceptance_modified()
	);
    if let Some(n) = value.cleared_reserve() {
        emit_dyadic(&format!("{name}.cleared_reserve"), n);
    }
    if let Some(f) = value.cleared_finite_margin() {
        emit_dyadic(&format!("{name}.cleared_finite_margin"), f);
    }
}
fn emit_work(name: &str, work: &Work) {
    println!(
		"RESERVE_WORK {{\"name\":\"{}\",\"operations_attempted\":{},\"operations_returned\":{},\"limb_iterations_attempted\":{},\"limb_iterations_admitted\":{}}}",
		name,
		work.operations_attempted,
		work.operations_returned,
		work.limb_iterations_attempted,
		work.limb_iterations_admitted
	);
}

/// A saved dyadic has a power-of-two denominator. Parsing is only a test fixture
/// constructor; the library itself exposes no unauthenticated file loader.
fn saved_pair(numerator: &str, denominator: &str, work: &mut Work) -> Dyadic {
    let first = denominator.as_bytes()[0];
    let lead = match first {
        b'1' => 0,
        b'2' => 1,
        b'4' => 2,
        b'8' => 3,
        _ => panic!("power of two denominator"),
    };
    assert!(denominator.as_bytes()[1..].iter().all(|x| *x == b'0'));
    let denominator_power = 4 * (denominator.len() as i32 - 1) + lead;
    let negative = numerator.starts_with('-');
    let digits = numerator.strip_prefix('-').unwrap_or(numerator);
    assert!(!digits.is_empty() && digits.len() <= 128);
    let zero = integer(0, work);
    let mut result = zero.clone();
    for (index, chunk) in digits.as_bytes().rchunks(8).enumerate() {
        let text = core::str::from_utf8(chunk).unwrap();
        let value = u32::from_str_radix(text, 16).unwrap();
        let term =
            Dyadic::from_scaled_i64(value as i64, 32 * index as i32 - denominator_power, work)
                .unwrap();
        result = result.add(&term, work).unwrap();
    }
    if negative {
        zero.subtract(&result, work).unwrap()
    } else {
        result
    }
}

#[test]
fn exact_boundary_domain_and_failure_prefixes() {
    let mut w = work();
    let zero = integer(0, &mut w);
    let one = integer(1, &mut w);
    let k = integer((1_i64 << 53) - 98, &mut w);
    let minus98 = integer(-98, &mut w);
    let eta = Dyadic::from_scaled_i64(1, -1074, &mut w).unwrap();
    let above = minus98.add(&eta, &mut w).unwrap();
    let below = minus98.subtract(&eta, &mut w).unwrap();
    let expected_positive = k.multiply(&eta, &mut w).unwrap();
    let expected_negative = zero.subtract(&expected_positive, &mut w).unwrap();

    // B0=k,D=0,s=-98 yields N=0 exactly. A single minimum-subnormal
    // change in s must survive cancellation at roughly 10^18 magnitude.
    for (name, slack, status, expected_n) in [
        (
            "exact_zero",
            &minus98,
            BoundStatus::NonPositiveReserve,
            &zero,
        ),
        (
            "one_subnormal_above",
            &above,
            BoundStatus::ConditionalPositiveSupport,
            &expected_positive,
        ),
        (
            "one_subnormal_below",
            &below,
            BoundStatus::NonPositiveReserve,
            &expected_negative,
        ),
    ] {
        let returned = inspect_saved_scalars(&k, &zero, slack, &mut w);
        emit_return(name, &returned, &w);
        let certificate = returned.unwrap();
        assert_eq!(certificate.status(), status);
        assert_eq!(certificate.cleared_reserve(), Some(expected_n));
        let order = certificate
            .cleared_finite_margin()
            .unwrap()
            .compare(&zero, &mut w);
        emit_return(&format!("{name}.finite_margin_order"), &order, &w);
        assert_eq!(order.unwrap(), Ordering::Greater);
        assert!(!certificate.external_premises_authenticated());
        assert!(!certificate.original_acceptance_modified());
        emit_certificate(name, &certificate);
    }

    let outside = k.add(&one, &mut w).unwrap();
    let returned = inspect_saved_scalars(&k, &outside, &zero, &mut w);
    emit_return("outside_budget", &returned, &w);
    let rejected = returned.unwrap();
    assert_eq!(rejected.status(), BoundStatus::OutsideCoordinateBudget);
    assert!(rejected.cleared_reserve().is_none());
    emit_certificate("outside_budget", &rejected);

    let negative = integer(-1, &mut w);
    let returned = inspect_saved_scalars(&negative, &zero, &zero, &mut w);
    emit_return("negative_B0", &returned, &w);
    assert_eq!(returned.unwrap_err(), InputRefusal::NegativeB0);
    let returned = inspect_saved_scalars(&one, &negative, &zero, &mut w);
    emit_return("negative_D", &returned, &w);
    assert_eq!(returned.unwrap_err(), InputRefusal::NegativeD);
    let maximum = Dyadic::from_f64_word(0x7fef_ffff_ffff_ffff, &mut w).unwrap();
    let returned = inspect_saved_scalars(&maximum, &zero, &zero, &mut w);
    emit_return("positive_gap_but_finite_guard_failed", &returned, &w);
    let overflow = returned.unwrap();
    assert_eq!(overflow.status(), BoundStatus::FiniteRangeNotEstablished);
    let order = overflow.cleared_reserve().unwrap().compare(&zero, &mut w);
    emit_return(
        "positive_gap_but_finite_guard_failed.reserve_order",
        &order,
        &w,
    );
    assert_eq!(order.unwrap(), Ordering::Greater);
    emit_certificate("positive_gap_but_finite_guard_failed", &overflow);

    let mut parent = [0_u64; Q_WORDS];
    parent[0] = 0x4000_0000_0000_0000; // exact 2
    parent[1] = 0x8000_0000_0000_0000; // retain signed-zero input distinction
    let mut endpoint = parent;
    endpoint[1] = 0;
    let returned = derive_endpoint_bounds(&parent, &endpoint, &mut w);
    emit_return("manufactured_bounds", &returned, &w);
    let bounds = returned.unwrap();
    assert_eq!(bounds.b0(), &one);
    assert_eq!(bounds.maximum_coordinate_difference(), &zero);
    let returned = bounds.inspect_saved_minimum(&zero, &mut w);
    emit_return("manufactured_294_words", &returned, &w);
    let decoded = returned.unwrap();
    assert_eq!(decoded.status(), BoundStatus::ConditionalPositiveSupport);
    assert_eq!(decoded.scope(), InputScope::EndpointWordsChecked);
    assert!(!decoded.external_premises_authenticated());
    emit_certificate("manufactured_294_words", &decoded);
    emit_work("complete_manufactured_cases", &w);

    let mut invalid = parent;
    invalid[Q_WORDS - 1] = 0x7ff8_0000_0000_0000;
    let mut failed = work();
    let returned = derive_endpoint_bounds(&invalid, &endpoint, &mut failed);
    emit_return("nonfinite_last_parent_word", &returned, &failed);
    assert_eq!(returned.unwrap_err(), Refusal::NonFinite);
    assert!(failed.operations_attempted > failed.operations_returned);
    emit_work("nonfinite_last_parent_word_prefix", &failed);

    let mut zero_budget = Work::new(Limits {
        magnitude_bits: 8192,
        absolute_exponent: 8192,
        operation_attempts: 0,
        limb_iterations: 1_000_000,
    })
    .unwrap();
    let returned = inspect_saved_scalars(&one, &zero, &zero, &mut zero_budget);
    emit_return("zero_operation_budget", &returned, &zero_budget);
    assert_eq!(
        returned.unwrap_err(),
        InputRefusal::Arithmetic(Refusal::OperationBudget)
    );
    assert_eq!(zero_budget.operations_attempted, 1);
    assert_eq!(zero_budget.operations_returned, 0);
    emit_work("zero_operation_budget_prefix", &zero_budget);
}

#[test]
fn original_public_aggregate_conditional_crosscheck() {
    let mut w = work();
    // Exact scalar words from the previously published COMPLETE Python result:
    // 5300 bytes / 42ad7eff104a4733bdc7d51da79b5f47b68bea22b1069a7856771c0d4ca888d4.
    // This check does not read any original private Q/H/matrix/graph.
    let b0 = saved_pair("340f146e5e6b5beb", "800000000000000", &mut w);
    let d = saved_pair("611b3384fa2b1", "20000000000000", &mut w);
    let s = saved_pair(
        "-76a82eb5775660b513",
        "200000000000000000000000000000",
        &mut w,
    );
    let zero = integer(0, &mut w);
    let order = s.compare(&zero, &mut w);
    emit_return("original_public_slack_order", &order, &w);
    assert_eq!(order.unwrap(), Ordering::Less);
    let returned = inspect_saved_scalars(&b0, &d, &s, &mut w);
    emit_return("original_public_B0_D_s_only", &returned, &w);
    let certificate = returned.unwrap();
    assert_eq!(
        certificate.status(),
        BoundStatus::ConditionalPositiveSupport
    );
    assert_eq!(certificate.scope(), InputScope::UnboundSavedScalars);
    let order = certificate
        .cleared_reserve()
        .unwrap()
        .compare(&zero, &mut w);
    emit_return("original_public_reserve_order", &order, &w);
    assert_eq!(order.unwrap(), Ordering::Greater);
    let order = certificate
        .cleared_finite_margin()
        .unwrap()
        .compare(&zero, &mut w);
    emit_return("original_public_finite_margin_order", &order, &w);
    assert_eq!(order.unwrap(), Ordering::Greater);
    assert!(!certificate.external_premises_authenticated());
    assert!(!certificate.original_acceptance_modified());
    emit_certificate("original_public_B0_D_s_only", &certificate);
    emit_work("original_public_aggregate_crosscheck", &w);
}
