//! Experimental standard CG and diagonal PCG, independently for each RHS.
//! No native Cholesky solve, reference candidate, residual replacement or restart.

use super::fixture::Result;

#[derive(Clone, Copy, Debug)]
pub(crate) enum Preconditioner {
    Identity,
    Diagonal,
}

pub(crate) struct KrylovState<'a> {
    matrix: &'a [f64],
    width: usize,
    diagonal: Vec<f64>,
    theta: Vec<f64>,
    residual: Vec<f64>,
    direction: Vec<f64>,
    rho: Vec<f64>,
    product: Vec<f64>,
    preconditioned: Vec<f64>,
    rhs_steps: Vec<usize>,
    rounds: usize,
}

impl<'a> KrylovState<'a> {
    pub(crate) fn new(
        matrix: &'a [f64],
        rhs: &[f64],
        theta: Vec<f64>,
        width: usize,
        preconditioner: Preconditioner,
    ) -> Result<Self> {
        if !(1..=65).contains(&width)
            || matrix.len() != width * width
            || rhs.is_empty()
            || !rhs.len().is_multiple_of(width)
            || rhs.len() / width > 11
            || theta.len() != rhs.len()
            || matrix
                .iter()
                .chain(rhs)
                .chain(&theta)
                .any(|value| !value.is_finite())
        {
            return Err("invalid bounded Krylov system".into());
        }
        for i in 0..width {
            if matrix[i * width + i] <= 0.0
                || (0..width).any(|j| matrix[i * width + j] != matrix[j * width + i])
            {
                return Err("Krylov requires a symmetric matrix with positive diagonal".into());
            }
        }
        // The experiment constructs H = Z^T Z + I. These inexpensive checks
        // do not purport to certify positive definiteness for arbitrary inputs.
        let diagonal = (0..width)
            .map(|i| match preconditioner {
                Preconditioner::Identity => 1.0,
                Preconditioner::Diagonal => matrix[i * width + i],
            })
            .collect::<Vec<_>>();
        let rows = rhs.len() / width;
        let mut residual = vec![0.0; rhs.len()];
        let mut direction = vec![0.0; rhs.len()];
        let mut rho = vec![0.0; rows];
        let mut product = vec![0.0; width];
        for (row, row_rho) in rho.iter_mut().enumerate() {
            let offset = row * width;
            multiply_into(matrix, &theta[offset..offset + width], &mut product);
            for i in 0..width {
                residual[offset + i] = rhs[offset + i] - product[i];
                direction[offset + i] = residual[offset + i] / diagonal[i];
            }
            *row_rho = dot(
                &residual[offset..offset + width],
                &direction[offset..offset + width],
            );
            require_rho(*row_rho, &residual[offset..offset + width])?;
        }
        Ok(Self {
            matrix,
            width,
            diagonal,
            theta,
            residual,
            direction,
            rho,
            product,
            preconditioned: vec![0.0; width],
            rhs_steps: vec![0; rows],
            rounds: 0,
        })
    }

    pub(crate) fn advance_to(&mut self, target: usize) -> Result<()> {
        if target < self.rounds || target > 130 {
            return Err("Krylov checkpoint outside frozen cumulative budget".into());
        }
        while self.rounds < target {
            for row in 0..self.rho.len() {
                // Exactly solved rows, including the zero value RHS, never 0/0.
                // True recomputed residuals still decide checkpoint eligibility.
                if self.rho[row] == 0.0 {
                    continue;
                }
                let offset = row * self.width;
                let range = offset..offset + self.width;
                multiply_into(
                    self.matrix,
                    &self.direction[range.clone()],
                    &mut self.product,
                );
                let curvature = dot(&self.direction[range.clone()], &self.product);
                if !curvature.is_finite() || curvature <= 0.0 {
                    return Err("Krylov nonpositive or nonfinite curvature".into());
                }
                let alpha = self.rho[row] / curvature;
                if !alpha.is_finite() || alpha <= 0.0 {
                    return Err("Krylov invalid step".into());
                }
                for i in 0..self.width {
                    self.theta[offset + i] += alpha * self.direction[offset + i];
                    self.residual[offset + i] -= alpha * self.product[i];
                    self.preconditioned[i] = self.residual[offset + i] / self.diagonal[i];
                }
                let next_rho = dot(&self.residual[range.clone()], &self.preconditioned);
                require_rho(next_rho, &self.residual[range.clone()])?;
                let beta = next_rho / self.rho[row];
                if !beta.is_finite() || beta < 0.0 {
                    return Err("Krylov invalid recurrence coefficient".into());
                }
                for i in 0..self.width {
                    self.direction[offset + i] =
                        self.preconditioned[i] + beta * self.direction[offset + i];
                }
                if self.theta[range.clone()]
                    .iter()
                    .chain(&self.direction[range])
                    .any(|value| !value.is_finite())
                {
                    return Err("Krylov nonfinite parameters or direction".into());
                }
                self.rho[row] = next_rho;
                self.rhs_steps[row] += 1;
            }
            self.rounds += 1;
        }
        Ok(())
    }

    pub(crate) fn theta(&self) -> &[f64] {
        &self.theta
    }
    pub(crate) fn recursive_residual(&self) -> &[f64] {
        &self.residual
    }
    pub(crate) fn rhs_steps(&self) -> &[usize] {
        &self.rhs_steps
    }
}

fn require_rho(rho: f64, residual: &[f64]) -> Result<()> {
    if !rho.is_finite()
        || rho < 0.0
        || residual.iter().any(|value| !value.is_finite())
        || (rho == 0.0 && residual.iter().any(|value| *value != 0.0))
    {
        return Err("Krylov nonpositive/nonfinite rho or nonzero residual underflow".into());
    }
    Ok(())
}

fn multiply_into(matrix: &[f64], vector: &[f64], result: &mut [f64]) {
    let width = vector.len();
    for i in 0..width {
        result[i] = (0..width).map(|j| matrix[i * width + j] * vector[j]).sum();
    }
}

fn dot(left: &[f64], right: &[f64]) -> f64 {
    left.iter().zip(right).map(|(a, b)| a * b).sum()
}

#[cfg(test)]
#[path = "solver_tests.rs"]
mod tests;
