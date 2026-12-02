//! Two proposed public controls, authored only. No private input or execution.
//! Expected numbers are closed-form integers from PUBLIC_CONTROL_PLAN.DRAFT.json.

use crate::exact_maps::Error as MapError;
use crate::exact_maps::Prefix;
use crate::exact_maps::{self as maps};
use crate::law_adapter::decode_capsule;
use crate::law_adapter::Chart33;
use crate::law_adapter::HomogeneousMap;
use crate::law_adapter::Outcome;
use crate::law_adapter::SourcePins;
use crate::wide_dyadic::Dyadic;
use crate::wide_dyadic::Limits;
use crate::wide_dyadic::Refusal;
use crate::wide_dyadic::Work;
use core::cmp::Ordering;

fn limits() -> Limits {
    Limits {
        magnitude_bits: 65_536,
        absolute_exponent: 65_536,
        operation_attempts: 500_000,
        limb_iterations: 5_000_000,
    }
}
fn require(value: bool, label: &'static str) -> Result<(), String> {
    if value {
        Ok(())
    } else {
        Err(label.to_owned())
    }
}
fn small(value: &Dyadic, negative: bool, exponent: i32, odd: u64) -> bool {
    let (actual_sign, actual_exponent, actual_limbs) = value.components();
    let expected = if odd == 0 {
        Vec::new()
    } else if odd >> 32 == 0 {
        vec![odd as u32]
    } else {
        vec![odd as u32, (odd >> 32) as u32]
    };
    actual_sign == negative && actual_exponent == exponent && actual_limbs == expected.as_slice()
}
fn arithmetic<T>(x: Result<T, Refusal>) -> Result<T, String> {
    x.map_err(|e| format!("{e:?}"))
}
fn retained<T, F>(
    name: &str,
    records: &mut Vec<(String, Prefix)>,
    work: &mut Work,
    operation: F,
) -> Result<T, String>
where
    F: FnOnce(&mut Prefix, &mut Work) -> Result<T, MapError>,
{
    records.push((name.to_owned(), Prefix::default()));
    let index = records.len() - 1;
    operation(&mut records[index].1, work).map_err(|e| format!("{name}: {e:?}"))
}

#[test]
fn wide_exact_extremes_and_refusal_prefix() {
    let mut work = Work::new(limits()).expect("fixed public limits");
    let mut values: Vec<(&str, Dyadic)> = Vec::new();
    let mut refusals = Vec::new();
    let attempt = (|| -> Result<(), String> {
        let zero = arithmetic(Dyadic::from_f64_word(0, &mut work))?;
        let minus_zero = arithmetic(Dyadic::from_f64_word(1u64 << 63, &mut work))?;
        values.push(("plus_zero", zero.clone()));
        values.push(("minus_zero_as_exact_real", minus_zero.clone()));
        require(
            zero == minus_zero && small(&zero, false, 0, 0),
            "signed_zero_exact_real",
        )?;
        let one = arithmetic(Dyadic::from_f64_word(0x3ff0_0000_0000_0000, &mut work))?;
        let tiny = arithmetic(Dyadic::from_f64_word(1, &mut work))?;
        values.push(("least_subnormal", tiny.clone()));
        require(small(&tiny, false, -1074, 1), "least_subnormal_decode")?;
        let smaller = arithmetic(tiny.multiply(&tiny, &mut work))?;
        values.push(("exact_square_below_F64", smaller.clone()));
        require(small(&smaller, false, -2148, 1), "subnormal_exact_square")?;
        let sum = arithmetic(one.add(&tiny, &mut work))?;
        values.push(("one_plus_least_subnormal", sum.clone()));
        let mut expected = vec![0u32; 34];
        expected[0] = 1;
        expected[33] = 1 << 18;
        require(
            sum.components() == (false, -1074, expected.as_slice()),
            "1075_bit_alignment",
        )?;
        let cancellation = arithmetic(sum.subtract(&one, &mut work))?;
        values.push(("cancellation", cancellation.clone()));
        require(cancellation == tiny, "cancellation_recovers_exact_small")?;
        let negative = arithmetic(one.subtract(&sum, &mut work))?;
        values.push(("negative_cancellation", negative.clone()));
        require(small(&negative, true, -1074, 1), "negative_exact_small")?;
        require(
            arithmetic(negative.compare(&zero, &mut work))? == Ordering::Less,
            "negative_order",
        )?;
        let largest = arithmetic(Dyadic::from_f64_word(0x7fef_ffff_ffff_ffff, &mut work))?;
        let square = arithmetic(largest.multiply(&largest, &mut work))?;
        values.push(("largest_finite_exact_square", square.clone()));
        let expected_square: [u32; 4] = [1, 0xffc0_0000, 0xffff_ffff, 0x3ff];
        require(
            square.components() == (false, 1942, expected_square.as_slice()),
            "106_bit_schoolbook_product",
        )?;
        // Bit refusal is independent of exponent magnitude; no truncation or float fallback.
        let mut short = Work::new(Limits {
            magnitude_bits: 32,
            ..limits()
        })
        .map_err(|e| format!("{e:?}"))?;
        let left = arithmetic(Dyadic::from_scaled_i64(1, 0, &mut short))?;
        let right = arithmetic(Dyadic::from_scaled_i64(1, -40, &mut short))?;
        let refused = left.add(&right, &mut short);
        refusals.push(("alignment_bit_cap", format!("{refused:?}"), short.clone()));
        require(
            matches!(refused, Err(Refusal::BitCap))
                && short.operations_attempted == 3
                && short.operations_returned == 2,
            "bit_cap_prefix",
        )?;
        let mut one_operation = Work::new(Limits {
            operation_attempts: 1,
            ..limits()
        })
        .map_err(|e| format!("{e:?}"))?;
        arithmetic(Dyadic::from_scaled_i64(1, 0, &mut one_operation))?;
        let refused = Dyadic::from_scaled_i64(0, 0, &mut one_operation);
        refusals.push((
            "operation_cap",
            format!("{refused:?}"),
            one_operation.clone(),
        ));
        require(
            matches!(refused, Err(Refusal::OperationBudget))
                && one_operation.operations_attempted == 2
                && one_operation.operations_returned == 1,
            "operation_cap_prefix",
        )?;
        let mut no_limb = Work::new(Limits {
            limb_iterations: 0,
            ..limits()
        })
        .map_err(|e| format!("{e:?}"))?;
        let refused = Dyadic::from_f64_word(1, &mut no_limb);
        refusals.push(("limb_cap", format!("{refused:?}"), no_limb.clone()));
        require(
            matches!(refused, Err(Refusal::LimbBudget))
                && no_limb.limb_iterations_attempted == 1
                && no_limb.limb_iterations_admitted == 0
                && no_limb.operations_returned == 0,
            "limb_cap_prefix",
        )?;
        let mut special = Work::new(limits()).map_err(|e| format!("{e:?}"))?;
        let refused = Dyadic::from_f64_word(0x7ff0_0000_0000_0000, &mut special);
        refusals.push(("nonfinite", format!("{refused:?}"), special.clone()));
        require(
            matches!(refused, Err(Refusal::NonFinite))
                && special.operations_attempted == 1
                && special.operations_returned == 0,
            "nonfinite_prefix",
        )?;
        Ok(())
    })();
    println!("WIDE_RETURNED_VALUES {values:?}");
    println!("WIDE_REFUSALS {refusals:?}");
    println!("WIDE_WORK {work:?}");
    println!("WIDE_RESULT {attempt:?}");
    assert!(attempt.is_ok());
}

const ONE: u64 = 0x3ff0_0000_0000_0000;
const HALF: u64 = 0x3fe0_0000_0000_0000;
fn append_word(out: &mut Vec<u8>, value: u64) {
    out.extend_from_slice(&value.to_le_bytes());
}
fn public_capsule(
    tick: u8,
    broken: bool,
    budget: u8,
    pending: Option<(u8, u8)>,
    delay4: u8,
) -> (Vec<u8>, SourcePins) {
    let sources = SourcePins {
        model: [0x11; 32],
        public: [0x22; 32],
        state: [0x33; 32],
    };
    let mut out = b"H33CAP1\n".to_vec();
    out.extend_from_slice(&sources.model);
    out.extend_from_slice(&sources.public);
    out.extend_from_slice(&sources.state);
    for coordinate in 0..33 {
        append_word(
            &mut out,
            if coordinate == 0 {
                ONE | 1u64 << 63
            } else {
                ONE
            },
        );
    }
    for value in [ONE, 0, 0, ONE] {
        append_word(&mut out, value);
    }
    for slot in 0..6 {
        append_word(&mut out, ONE);
        out.push(0);
        append_word(&mut out, ONE);
        append_word(&mut out, 0x3fb0_0000_0000_0000);
        out.push(if slot == 4 { delay4 } else { 1 });
        for row in 0..33 {
            for column in 0..33 {
                append_word(
                    &mut out,
                    if row != column {
                        0
                    } else if slot == 5 && row == 0 {
                        ONE - 8192
                    } else {
                        ONE
                    },
                );
            }
        }
    }
    for value in [
        0x3fc0_0000_0000_0000,
        0x3fa0_0000_0000_0000,
        0x3fc0_0000_0000_0000,
        0x3fd0_0000_0000_0000,
    ] {
        append_word(&mut out, value);
    }
    out.extend_from_slice(&[
        tick,
        budget,
        u8::from(broken),
        u8::from(pending.is_some()),
        pending.map_or(255, |x| x.0),
        pending.map_or(255, |x| x.1),
        0,
    ]);
    append_word(&mut out, HALF);
    append_word(
        &mut out,
        if tick == 4 {
            0x4010_0000_0000_0000
        } else {
            0x4014_0000_0000_0000
        },
    );
    append_word(&mut out, 0x3fc0_0000_0000_0000);
    out.extend_from_slice(&[0, 255, 0]);
    (out, sources)
}

#[test]
fn actual_33_interface_independent_b_due_and_fee_scope() {
    let mut work = Work::new(limits()).expect("fixed public limits");
    let mut records = Vec::new();
    let mut values: Vec<(&str, Dyadic)> = Vec::new();
    let mut structural = Vec::new();
    let attempt = (|| -> Result<(), String> {
        let (bytes, pins) = public_capsule(5, false, 1, None, 1);
        require(bytes.len() == 52894, "fixed_capsule_size")?;
        let law = decode_capsule(&bytes, &pins).map_err(str::to_owned)?;
        require(
            !law.original_input_authentication_authority() && !law.quality_authority(),
            "no_source_or_quality_authority",
        )?;
        let mut mass = [0; 33];
        mass[0] = HALF;
        mass[1] = HALF;
        let chart = Chart33::from_words(mass, ONE).map_err(str::to_owned)?;
        let point = retained("root_chart", &mut records, &mut work, |p, w| {
            maps::decode_chart(&chart, p, w)
        })?;
        let mut read_value = arithmetic(Dyadic::from_scaled_i64(0, 0, &mut work))?;
        let q_numerator = (1u64 << 40) - 1;
        for (name, outcome, selected) in [
            ("failure", Outcome::Failure, 0),
            ("success0", Outcome::Success(0), 4),
            ("success1", Outcome::Success(1), 5),
        ] {
            let map = retained(name, &mut records, &mut work, |p, w| {
                maps::derive_map(&law, 2, outcome, p, w)
            })?;
            require(
                map.plan().next_tick == 6
                    && map.plan().completion_tick == Some(6)
                    && map.plan().completion_reliability_word == Some(ONE)
                    && map.plan().next_pending.is_none(),
                "current_at_due_source",
            )?;
            let after = retained(&format!("{name}_point"), &mut records, &mut work, |p, w| {
                maps::apply(&map, &point, p, w)
            })?;
            let x = after.coordinates();
            match outcome {
                Outcome::Failure => {
                    require(
                        small(&x[0], false, -43, q_numerator)
                            && small(&x[1], false, -3, 1)
                            && small(&x[33], false, -2, 1),
                        "independent_failure_b",
                    )?;
                    require(
                        map.plan().next_broken && map.plan().append_observation.is_none(),
                        "failure_sensor_only",
                    )?;
                }
                Outcome::Success(0) => {
                    require(
                        small(&x[0], false, -43, 3 * q_numerator)
                            && x[1].is_zero()
                            && small(&x[33], false, -43, 3 * q_numerator),
                        "success0_mass_and_b",
                    )?;
                }
                Outcome::Success(1) => {
                    require(
                        x[0].is_zero() && small(&x[1], false, -3, 3) && small(&x[33], false, -3, 3),
                        "success1_mass_and_b",
                    )?;
                }
                _ => return Err("unexpected_public_outcome".into()),
            }
            require(
                x[2..33].iter().all(Dyadic::is_zero),
                "unused_mass_coordinates_zero",
            )?;
            let fee = retained(&format!("{name}_fee"), &mut records, &mut work, |p, w| {
                maps::exact_fee(&map, p, w)
            })?;
            require(
                small(fee.edge_fee(), false, -5, 3) && !fee.source_f64_equivalence_certified(),
                "exact_fee_and_scope",
            )?;
            let alpha = retained(
                &format!("{name}_terminal"),
                &mut records,
                &mut work,
                |p, w| maps::terminal_after(&law, &map, selected, p, w),
            )?;
            let back = retained(
                &format!("{name}_pullback"),
                &mut records,
                &mut work,
                |p, w| maps::pullback(&map, &alpha, &fee, p, w),
            )?;
            let branch_value =
                retained(&format!("{name}_value"), &mut records, &mut work, |p, w| {
                    maps::evaluate(&back, &point, p, w)
                })?;
            values.push((name, branch_value.clone()));
            read_value = arithmetic(read_value.add(&branch_value, &mut work))?;
        }
        values.push(("READ", read_value.clone()));
        // Closed form: 21/32 - 87*2^-48. No reference map/matrix implementation.
        require(
            small(&read_value, false, -48, 21 * (1u64 << 43) - 87),
            "closed_form_read_value",
        )?;
        let wait_map = retained("wait", &mut records, &mut work, |p, w| {
            maps::derive_map(&law, 1, Outcome::NoDue, p, w)
        })?;
        let wait_after = retained("wait_point", &mut records, &mut work, |p, w| {
            maps::apply(&wait_map, &point, p, w)
        })?;
        require(
            small(&wait_after.coordinates()[0], false, -41, q_numerator)
                && small(&wait_after.coordinates()[1], false, -1, 1)
                && small(&wait_after.coordinates()[33], false, 0, 1),
            "nonunit_T_preserves_independent_b",
        )?;
        let wait_fee = retained("wait_fee", &mut records, &mut work, |p, w| {
            maps::exact_fee(&wait_map, p, w)
        })?;
        let stop = retained("wait_terminal", &mut records, &mut work, |p, w| {
            maps::terminal_after(&law, &wait_map, 0, p, w)
        })?;
        let wait_back = retained("wait_pullback", &mut records, &mut work, |p, w| {
            maps::pullback(&wait_map, &stop, &wait_fee, p, w)
        })?;
        let wait_value = retained("wait_value", &mut records, &mut work, |p, w| {
            maps::evaluate(&wait_back, &point, p, w)
        })?;
        values.push(("WAIT", wait_value.clone()));
        require(small(&wait_value, true, -5, 1), "closed_form_wait_value")?;
        for action in [0, 4, 5] {
            let alpha = retained(
                &format!("current_terminal_{action}"),
                &mut records,
                &mut work,
                |p, w| maps::terminal(&law, action, p, w),
            )?;
            let value = retained(
                &format!("current_value_{action}"),
                &mut records,
                &mut work,
                |p, w| maps::evaluate(&alpha, &point, p, w),
            )?;
            require(value.is_zero(), "three_current_terminal_values_zero")?;
        }
        let (pending_bytes, pending_pins) = public_capsule(4, false, 1, None, 2);
        let pending_law = decode_capsule(&pending_bytes, &pending_pins).map_err(str::to_owned)?;
        let plan = pending_law.continuation_plan(2).map_err(str::to_owned)?;
        require(
            plan.len() == 1
                && plan[0].next_pending == Some((4, 6))
                && plan[0].completion_tick.is_none()
                && plan[0].map == HomogeneousMap::AdvancePreserveB,
            "delayed_read_no_early_observation",
        )?;
        structural.push(("delayed_READ", plan));
        let (due_bytes, due_pins) = public_capsule(5, false, 0, Some((4, 6)), 2);
        let due_law = decode_capsule(&due_bytes, &due_pins).map_err(str::to_owned)?;
        let plan = due_law.continuation_plan(1).map_err(str::to_owned)?;
        require(
            plan.len() == 3
                && plan
                    .iter()
                    .all(|p| p.completion_tick == Some(6) && p.next_pending.is_none()),
            "delayed_WAIT_completes_at_due",
        )?;
        structural.push(("due_WAIT", plan));
        let (repair_bytes, repair_pins) = public_capsule(5, true, 0, None, 1);
        let repair_law = decode_capsule(&repair_bytes, &repair_pins).map_err(str::to_owned)?;
        let plan = repair_law.continuation_plan(3).map_err(str::to_owned)?;
        require(
            plan.len() == 1
                && !plan[0].next_broken
                && plan[0].map == HomogeneousMap::AdvancePreserveB
                && plan[0].append_observation.is_none(),
            "repair_only_sensor_no_mass_reset",
        )?;
        structural.push(("sensor_REPAIR", plan));
        Ok(())
    })();
    println!("BRIDGE_RETURNED_PREFIXES {records:?}");
    println!("BRIDGE_VALUES {values:?}");
    println!("BRIDGE_CONTROLLER_PLANS {structural:?}");
    println!("BRIDGE_WORK {work:?}");
    println!("BRIDGE_RESULT {attempt:?}");
    assert!(attempt.is_ok());
}
