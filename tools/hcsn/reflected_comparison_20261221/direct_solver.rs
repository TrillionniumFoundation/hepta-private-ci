//! Small SPD solves and positive-gain ridge regression; no neural derivatives.
use crate::coordinates::GAIN_MIN;

pub(super) type Vector = [f64; 8];
pub(super) type Matrix = [[f64; 8]; 8];
const KKT_RELATIVE_TOLERANCE: f64 = 1e-8;

pub(super) fn number(value: f64) -> String {
    if value.is_finite() {
        value.to_string()
    } else {
        "null".to_owned()
    }
}
pub(super) fn array(values: &[f64]) -> String {
    format!(
        "[{}]",
        values
            .iter()
            .map(|&x| number(x))
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub(super) fn matrix(values: &Matrix) -> String {
    format!(
        "[{}]",
        values
            .iter()
            .map(|x| array(x))
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub(super) fn quote(value: &str) -> String {
    format!(
        "\"{}\"",
        value
            .replace('\\', "\\\\")
            .replace('"', "\\\"")
            .replace('\n', "\\n")
            .replace('\r', "\\r")
            .replace('\t', "\\t")
    )
}

#[derive(Default)]
pub(super) struct SolveCounts {
    pub factorizations_attempted: usize,
    pub factorizations_completed: usize,
    pub right_hand_sides_attempted: usize,
    pub right_hand_sides_completed: usize,
}
impl SolveCounts {
    pub fn json(&self) -> String {
        format!(
            concat!(
                "{{\"factorizations_attempted\":{},\"factorizations_completed\":{},",
                "\"right_hand_sides_attempted\":{},\"right_hand_sides_completed\":{}}}"
            ),
            self.factorizations_attempted,
            self.factorizations_completed,
            self.right_hand_sides_attempted,
            self.right_hand_sides_completed
        )
    }
}

pub(super) struct Cholesky {
    lower: Matrix,
    dimension: usize,
    pub minimum_diagonal: f64,
}
impl Cholesky {
    pub fn factor(a: &Matrix, dimension: usize, counts: &mut SolveCounts) -> Result<Self, String> {
        counts.factorizations_attempted += 1;
        if dimension == 0 || dimension > 8 {
            return Err("invalid SPD-system dimension".to_owned());
        }
        let mut lower = [[0.0; 8]; 8];
        let mut minimum_diagonal = f64::INFINITY;
        for i in 0..dimension {
            for j in 0..=i {
                if !a[i][j].is_finite() || a[i][j] != a[j][i] {
                    return Err("nonfinite or asymmetric SPD system".to_owned());
                }
                let mut value = a[i][j];
                for k in 0..j {
                    value -= lower[i][k] * lower[j][k];
                }
                if i == j {
                    if !value.is_finite() || value <= 0.0 {
                        return Err("nonpositive Cholesky pivot".to_owned());
                    }
                    lower[i][j] = value.sqrt();
                    minimum_diagonal = minimum_diagonal.min(lower[i][j]);
                } else {
                    lower[i][j] = value / lower[j][j];
                    if !lower[i][j].is_finite() {
                        return Err("nonfinite Cholesky entry".to_owned());
                    }
                }
            }
        }
        counts.factorizations_completed += 1;
        Ok(Self {
            lower,
            dimension,
            minimum_diagonal,
        })
    }
    pub fn solve(&self, rhs: &Vector, counts: &mut SolveCounts) -> Result<Vector, String> {
        counts.right_hand_sides_attempted += 1;
        let mut result = [0.0; 8];
        for i in 0..self.dimension {
            let mut value = rhs[i];
            for j in 0..i {
                value -= self.lower[i][j] * result[j];
            }
            result[i] = value / self.lower[i][i];
        }
        for i in (0..self.dimension).rev() {
            let mut value = result[i];
            for j in i + 1..self.dimension {
                value -= self.lower[j][i] * result[j];
            }
            result[i] = value / self.lower[i][i];
        }
        if result.iter().any(|x| !x.is_finite()) {
            return Err("nonfinite SPD-system solution".to_owned());
        }
        counts.right_hand_sides_completed += 1;
        Ok(result)
    }
}

#[derive(Default)]
pub(super) struct Moments {
    pub gram: Matrix,
    pub rhs: Vector,
    pub square: f64,
    pub rows: usize,
}
impl Moments {
    pub fn add(&mut self, row: &Vector, target: f64) {
        self.rows += 1;
        self.square += target * target;
        for i in 0..8 {
            self.rhs[i] += row[i] * target;
            for j in 0..8 {
                self.gram[i][j] += row[i] * row[j];
            }
        }
    }
    pub fn json(&self) -> String {
        format!(
            "{{\"rows\":{},\"gram\":{},\"rhs\":{},\"y_square\":{}}}",
            self.rows,
            matrix(&self.gram),
            array(&self.rhs),
            number(self.square)
        )
    }
}

pub(super) struct Fit {
    pub coefficients: Option<Vector>,
    pub json: String,
}

pub(super) fn fit_cell(moments: &Moments, anchor: &Vector, counts: &mut SolveCounts) -> Fit {
    let fail = |reason: &str| Fit {
        coefficients: None,
        json: format!("{{\"success\":false,\"reason\":{}}}", quote(reason)),
    };
    if moments.rows == 0
        || !moments.square.is_finite()
        || anchor
            .iter()
            .chain(moments.rhs.iter())
            .any(|x| !x.is_finite())
        || moments.gram.iter().flatten().any(|x| !x.is_finite())
        || anchor[6] < GAIN_MIN
        || anchor[7] < GAIN_MIN
    {
        return fail("invalid moments or infeasible current anchor");
    }
    let mut scales = [1.0; 8];
    for j in 1..8 {
        if moments.gram[j][j] < 0.0 {
            return fail("negative squared-column moment");
        }
        scales[j] = (moments.gram[j][j] / moments.rows as f64).sqrt().max(1e-8);
    }
    let mut normalized = [[0.0; 8]; 8];
    let mut hessian = [[0.0; 8]; 8];
    let mut rhs = [0.0; 8];
    let mut target = [0.0; 8];
    let anchor_beta: Vector = std::array::from_fn(|j| scales[j] * anchor[j]);
    for i in 0..8 {
        rhs[i] = moments.rhs[i] / moments.rows as f64 / scales[i];
        target[i] = rhs[i] + anchor_beta[i];
        for j in 0..8 {
            normalized[i][j] = moments.gram[i][j] / moments.rows as f64 / (scales[i] * scales[j]);
            hessian[i][j] = normalized[i][j] + if i == j { 1.0 } else { 0.0 };
        }
    }
    let tolerance =
        KKT_RELATIVE_TOLERANCE * (1.0 + target.iter().fold(0.0_f64, |a, x| a.max(x.abs())));
    let mut best = None;
    let mut best_objective = f64::INFINITY;
    let mut best_mask = None;
    let mut records = Vec::new();
    for mask in 0..4 {
        let active = |j: usize| j >= 6 && mask & (1 << (j - 6)) != 0;
        let free: Vec<_> = (0..8).filter(|&j| !active(j)).collect();
        let mut beta = [0.0; 8];
        for j in 6..8 {
            if active(j) {
                beta[j] = scales[j] * GAIN_MIN;
            }
        }
        let mut reduced = [[0.0; 8]; 8];
        let mut reduced_rhs = [0.0; 8];
        for (i, &row) in free.iter().enumerate() {
            reduced_rhs[i] = target[row];
            for j in 6..8 {
                if active(j) {
                    reduced_rhs[i] -= hessian[row][j] * beta[j];
                }
            }
            for (j, &column) in free.iter().enumerate() {
                reduced[i][j] = hessian[row][column];
            }
        }
        let solved = Cholesky::factor(&reduced, free.len(), counts).and_then(|factor| {
            factor
                .solve(&reduced_rhs, counts)
                .map(|solution| (solution, factor.minimum_diagonal))
        });
        let (solution, minimum_diagonal) = match solved {
            Ok(value) => value,
            Err(reason) => {
                records.push(format!(
                    "{{\"active_gain_mask\":{mask},\"kkt_valid\":false,\"failure\":{}}}",
                    quote(&reason)
                ));
                continue;
            }
        };
        for (i, &j) in free.iter().enumerate() {
            beta[j] = solution[i];
        }
        let coefficients: Vector = std::array::from_fn(|j| {
            if active(j) {
                GAIN_MIN
            } else {
                beta[j] / scales[j]
            }
        });
        // Active equalities are prescribed; no unconstrained output is clipped.
        for j in 0..8 {
            beta[j] = scales[j] * coefficients[j];
        }
        let gradient: Vector = std::array::from_fn(|i| {
            (0..8).map(|j| hessian[i][j] * beta[j]).sum::<f64>() - target[i]
        });
        let free_residual = free.iter().fold(0.0_f64, |a, &j| a.max(gradient[j].abs()));
        let active_min = (6..8)
            .filter(|&j| active(j))
            .map(|j| gradient[j])
            .reduce(f64::min);
        let objective = (0..8)
            .map(|i| 0.5 * beta[i] * (gradient[i] + target[i]) - target[i] * beta[i])
            .sum::<f64>();
        let mse = (0..8)
            .map(|i| {
                beta[i] * ((0..8).map(|j| normalized[i][j] * beta[j]).sum::<f64>() - 2.0 * rhs[i])
            })
            .sum::<f64>()
            + moments.square / moments.rows as f64;
        let penalty = (0..8)
            .map(|j| (beta[j] - anchor_beta[j]).powi(2))
            .sum::<f64>();
        let primal = coefficients.iter().all(|x| x.is_finite())
            && coefficients[6] >= GAIN_MIN
            && coefficients[7] >= GAIN_MIN;
        let valid = primal
            && gradient.iter().all(|x| x.is_finite())
            && objective.is_finite()
            && mse.is_finite()
            && penalty.is_finite()
            && free_residual <= tolerance
            && active_min.is_none_or(|value| value >= -tolerance);
        records.push(format!(concat!("{{\"active_gain_mask\":{},\"primal_valid\":{},\"kkt_valid\":{},",
            "\"free_stationarity_max\":{},\"active_gradient_min\":{},\"kkt_tolerance\":{},",
            "\"minimum_cholesky_diagonal\":{},\"objective_without_constant\":{},",
            "\"mean_squared_drive_residual\":{},\"ridge_penalty\":{},\"effective_coefficients\":{}}}"),
            mask, primal, valid, number(free_residual), active_min.map(number).unwrap_or("null".to_owned()),
            number(tolerance), number(minimum_diagonal), number(objective), number(mse), number(penalty), array(&coefficients)));
        if valid && objective < best_objective {
            best = Some(coefficients);
            best_objective = objective;
            best_mask = Some(mask);
        }
    }
    Fit {
        coefficients: best,
        json: format!(
            concat!(
                "{{\"success\":{},\"rows\":{},\"lambda_drive\":1,",
                "\"gain_minimum\":{},\"column_scales\":{},\"current_anchor\":{},",
                "\"chosen_active_gain_mask\":{},\"active_set_candidates\":[{}]}}"
            ),
            best.is_some(),
            moments.rows,
            GAIN_MIN,
            array(&scales),
            array(anchor),
            best_mask
                .map(|x| x.to_string())
                .unwrap_or("null".to_owned()),
            records.join(",")
        ),
    }
}
