//! Independent endpoint optimization. Compare every state, including exact ties.
use codex_hepta_neuron::{
    HcsnPenPortfolioActionV1 as Action, HcsnPenPortfolioDpV1 as Plan,
    HcsnPenPortfolioTableV1 as Table,
};

fn endpoint(t: &Table, start: [u8; 2], mask: u8) -> (i128, u8) {
    let factor = 1_i128 << t.total_points;
    let pending = i128::from(2 - mask.count_ones());
    let mut best = (i128::MIN, 255);
    for i in start[0]..=t.max_points {
        if (mask & 1 != 0) && i != start[0] {
            continue;
        }
        for j in start[1]..=t.max_points {
            if i + j > t.total_points || ((mask & 2 != 0) && j != start[1]) {
                continue;
            }
            let steps = i + j - start[0] - start[1];
            let discount = 1_i128 << (steps * t.refine_discount_shift);
            let refine_units = if t.refine_discount_shift == 0 {
                i128::from(steps) * factor
            } else {
                2 * (factor - factor / discount)
            };
            let last = i128::from(t.terminal_units[i as usize][j as usize])
                - pending * i128::from(t.emit_fee_units);
            let value = last * (factor / discount) - i128::from(t.refine_fee_units) * refine_units;
            let code = if i != start[0] {
                0
            } else if j != start[1] {
                1
            } else if mask & 1 == 0 {
                2
            } else if mask & 2 == 0 {
                3
            } else {
                4
            };
            if value > best.0 || (value == best.0 && code < best.1) {
                best = (value, code);
            }
        }
    }
    best
}

#[test]
fn every_budget_and_every_state() {
    let mut profiles = 0;
    let mut states = 0;
    for cap in 0..=8 {
        for budget in 0..=2 * cap {
            for shift in 0..=1 {
                for case in 0..6 {
                    let (refine, emit) =
                        [(0, 0), (1, 0), (0, 1), (2, 7), (1 << 30, 1 << 30), (7, 3)][case];
                    let terminal = std::array::from_fn(|i| {
                        std::array::from_fn(|j| {
                            let (x, y) = (i as i64, j as i64);
                            match case {
                                0 => 0,
                                1 => x + y,
                                2 => -99,
                                3 => 31 * x * y - 95 * (x - y).abs(),
                                4 => {
                                    if (i + j) % 2 == 0 {
                                        1 << 30
                                    } else {
                                        -(1 << 30)
                                    }
                                }
                                _ => (73 * x + 311 * y + 37 * x * y + 5 * x * x + y * y) % 137 - 68,
                            }
                        })
                    });
                    let t = Table {
                        max_points: cap,
                        total_points: budget,
                        refine_discount_shift: shift,
                        refine_fee_units: refine,
                        emit_fee_units: emit,
                        terminal_units: terminal,
                    };
                    let plan = Plan::solve(t.clone()).unwrap();
                    profiles += 1;
                    for a in 0..=cap {
                        for b in 0..=cap {
                            if a + b > budget {
                                continue;
                            }
                            for mask in 0..4 {
                                let row = plan.row([a, b], mask).unwrap();
                                let code = match row.action {
                                    Some(Action::Refine(i)) => i,
                                    Some(Action::Emit(i)) => 2 + i,
                                    None => 4,
                                };
                                assert_eq!(row.denominator, 64_i128 << budget);
                                assert_eq!((row.numerator, code), endpoint(&t, [a, b], mask));
                                states += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!((profiles, states), (972, 97200));
}
