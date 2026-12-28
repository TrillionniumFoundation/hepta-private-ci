use super::*;

// Enumerate in lexicographic order of the reversed vector. Retain the
// first optimum, independently of the dynamic program and its backtrace.
fn oracle(scores: &[[i64; 16]; 3], budget: usize, required: u8) -> Result<Plan<i128, 3>, Error> {
    let mut optimum: Option<Plan<i128, 3>> = None;
    for i in 0_u16..4096 {
        let masks = [(i & 15) as u8, ((i >> 4) & 15) as u8, (i >> 8) as u8];
        if !masks.iter().all(|&m| m & required == required) {
            continue;
        }
        let tiles = masks
            .iter()
            .map(|&m| {
                [1, 64, 48, 192]
                    .iter()
                    .enumerate()
                    .filter_map(|(k, &c)| if m & (1 << k) != 0 { Some(c) } else { None })
                    .sum::<usize>()
            })
            .sum();
        if tiles > budget {
            continue;
        }
        let value = scores
            .iter()
            .zip(masks)
            .map(|(row, m)| i128::from(row[usize::from(m)]))
            .sum();
        if optimum.is_none_or(|p| value > p.value) {
            optimum = Some(Plan {
                masks,
                value,
                tiles,
            });
        }
    }
    optimum.ok_or(Error::Infeasible)
}

#[test]
fn enumeration_agrees_for_every_required_mask_and_multiple_budgets() {
    let mut seed = 7842_u64;
    let mut generate = || {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
        ((seed >> 36) % 11) as i64 - 5
    };
    for _ in 0..8 {
        let scores: [[i64; 16]; 3] = std::array::from_fn(|_| std::array::from_fn(|_| generate()));
        let floats = scores.map(|row| row.map(|n| n as f64));
        for required in 0..16 {
            let minimum = 3 * cost(required);
            for budget in [0, minimum.saturating_sub(1), minimum, 193 * 3, 305 * 3] {
                let expected = oracle(&scores, budget, required);
                assert_eq!(allocate_q24(&scores, budget, required), expected);
                assert_eq!(
                    allocate_f64(&floats, budget, required),
                    expected.map(|p| Plan {
                        value: p.value as f64,
                        masks: p.masks,
                        tiles: p.tiles,
                    })
                );
            }
        }
    }
}

#[test]
fn hard_reservations_do_not_depend_on_relative_scores() {
    let mut rows = [[i64::MAX; 16]; 16];
    for row in &mut rows {
        row[9] = i64::MIN;
    }
    assert_eq!(
        allocate_q24(&rows, 16 * 193, 9),
        Ok(Plan {
            masks: [9; 16],
            tiles: 16 * 193,
            value: 16 * i128::from(i64::MIN)
        })
    );
    assert_eq!(allocate_q24(&rows, 16 * 193 - 1, 9), Err(Error::Infeasible));
    assert_eq!(
        allocate_q24(&rows, 0, 0),
        Ok(Plan {
            masks: [0; 16],
            tiles: 0,
            value: 16 * i128::from(i64::MAX)
        })
    );
}

#[test]
fn tie_order_matches_last_row_first_and_is_not_minimum_spend() {
    let mut rows = [[-1_i64; 16]; 2];
    for r in &mut rows {
        r[0] = 0;
        r[2] = 5;
        r[4] = 5;
    }
    // Audio (2) costs more than image (4) but has the smaller mask.
    assert_eq!(
        allocate_q24(&rows, 64, 0),
        Ok(Plan {
            masks: [2, 0],
            value: 5,
            tiles: 64
        })
    );
}

#[test]
fn joint_gains_need_not_be_additive_or_independently_affordable() {
    let mut rows = [[0_i64; 16]; 2];
    rows[0][8] = 10;
    rows[0][1] = 1;
    rows[0][9] = 42;
    rows[1][8] = 15;
    assert_eq!(
        allocate_q24(&rows, 193, 0),
        Ok(Plan {
            masks: [9, 0],
            value: 42,
            tiles: 193
        })
    );
    assert_eq!(
        allocate_q24(&rows, 192, 0),
        Ok(Plan {
            masks: [0, 8],
            value: 15,
            tiles: 192
        })
    );
}

#[test]
fn q24_preserves_lsb_above_binary64_precision() {
    let mut rows = [[i64::MAX - 1; 16]; 16];
    rows[15][1] = i64::MAX;
    let mut masks = [0; 16];
    masks[15] = 1;
    assert_eq!(
        allocate_q24(&rows, 1, 0),
        Ok(Plan {
            masks,
            tiles: 1,
            value: 16 * i128::from(i64::MAX) - 15
        })
    );
}

#[test]
fn invalid_inputs_reject_without_a_partial_policy() {
    assert_eq!(allocate_q24(&[], 0, 0), Err(Error::BadShape));
    assert_eq!(allocate_q24(&[[0; 16]; 17], 0, 0), Err(Error::BadShape));
    assert_eq!(allocate_q24(&[[0; 16]; 16], 0, 16), Err(Error::InvalidMask));
    assert_eq!(
        allocate_q24(&[[0; 16]; 16], 4881, 0),
        Err(Error::InvalidBudget)
    );
    assert_eq!(
        allocate_f64(&[[f64::MAX; 16]; 2], 2, 1),
        Err(Error::NonFinite)
    );
    for bad in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut x = [[0.0; 16]; 16];
        x[15][0] = bad;
        assert_eq!(allocate_f64(&x, 16, 1), Err(Error::NonFinite));
    }
}

#[test]
fn wire_protocol_validates_shape_and_integer_scale() {
    let row = "1 ".repeat(256);
    assert_eq!(
        request(&format!("Q 16 1 {row}")),
        Ok(format!("Q 16 16 {}", "1 ".repeat(16).trim()))
    );
    assert_eq!(request(&format!("Q 15 1 {row}")), Err(Error::Infeasible));
    assert_eq!(request(&format!("Q 16 1 {row} 3")), Err(Error::BadShape));
    assert_eq!(
        request(&format!("Q 16 1 {}", "0.5 ".repeat(256))),
        Err(Error::BadShape)
    );
}

#[test]
fn quantization_can_change_a_near_tie_even_if_both_solvers_are_exact() {
    let scale = (1_u64 << 24) as f64;
    let mut row = [0.0_f64; 16];
    row[1] = 0.49 / scale;
    let quantized = row.map(|x| (x * scale).round_ties_even() as i64);
    assert_eq!(allocate_f64(&[row], 1, 0).map(|p| p.masks), Ok([1]));
    assert_eq!(allocate_q24(&[quantized], 1, 0).map(|p| p.masks), Ok([0]));
}
