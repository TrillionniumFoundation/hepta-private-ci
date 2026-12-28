use std::cmp::Ordering;
use std::mem::size_of;

use super::arithmetic::Engine;
use super::*;

pub(super) struct Problem {
    pub(super) n: usize,
    pub(super) m: usize,
    pub(super) linear: [Rat; 4],
    pub(super) curvature: [[Rat; 4]; 4],
    pub(super) normals: [[Rat; 4]; 7],
    pub(super) bounds: [Rat; 7],
    pub(super) initial: [Rat; 4],
    pub(super) lower: [Rat; 4],
    pub(super) upper: [Rat; 4],
}

impl Engine<'_> {
    fn slot(&mut self, raw: CompactQpFractionInputV1, active: bool) -> QpResult<Rat> {
        self.structure(1)?;
        if active {
            self.read(raw)
        } else if raw == CompactQpFractionInputV1::ZERO {
            Ok(Rat::ZERO)
        } else {
            Err(CompactQpErrorV1::InvalidPadding)
        }
    }

    pub(super) fn validate_input(&mut self, input: &CompactQpInputV1) -> QpResult<Problem> {
        self.structure(size_of::<CompactQpInputV1>())?;
        self.attempt.progress.input = Some(*input);
        self.attempt.progress.stage = CompactQpStageV1::Input;
        self.structure(2)?;
        let (n, m) = (usize::from(input.variables), usize::from(input.constraints));
        if !(1..=4).contains(&n) || m > 7 {
            return Err(CompactQpErrorV1::InvalidShape);
        }
        let evidence = input
            .box_evidence
            .as_ref()
            .ok_or(CompactQpErrorV1::MissingBoxEvidence)?;
        self.structure(size_of::<Problem>() + size_of::<[[Rat; 7]; 8]>())?;
        let mut problem = Problem {
            n,
            m,
            linear: [Rat::ZERO; 4],
            curvature: [[Rat::ZERO; 4]; 4],
            normals: [[Rat::ZERO; 4]; 7],
            bounds: [Rat::ZERO; 7],
            initial: [Rat::ZERO; 4],
            lower: [Rat::ZERO; 4],
            upper: [Rat::ZERO; 4],
        };
        let mut alpha = [[Rat::ZERO; 7]; 4];
        let mut beta = [[Rat::ZERO; 7]; 4];
        for i in 0..4 {
            problem.linear[i] = self.slot(input.linear[i], i < n)?;
            problem.initial[i] = self.slot(input.feasible[i], i < n)?;
            problem.lower[i] = self.slot(evidence.lower[i], i < n)?;
            problem.upper[i] = self.slot(evidence.upper[i], i < n)?;
            for j in 0..4 {
                problem.curvature[i][j] = self.slot(input.curvature[i][j], i < n && j < n)?;
            }
            for j in 0..7 {
                alpha[i][j] = self.slot(evidence.upper_combinations[i][j], i < n && j < m)?;
                beta[i][j] = self.slot(evidence.lower_combinations[i][j], i < n && j < m)?;
            }
        }
        for j in 0..7 {
            problem.bounds[j] = self.slot(input.bounds[j], j < m)?;
            for i in 0..4 {
                problem.normals[j][i] = self.slot(input.normals[j][i], j < m && i < n)?;
            }
        }
        self.attempt.progress.stage = CompactQpStageV1::Domain;
        for i in 0..n {
            for j in 0..n {
                if self.compare(problem.curvature[i][j], problem.curvature[j][i])?
                    != Ordering::Equal
                {
                    return Err(CompactQpErrorV1::NonsymmetricCurvature);
                }
            }
        }
        if !self.feasible(&problem, &problem.initial)? {
            return Err(CompactQpErrorV1::InvalidFeasiblePoint);
        }
        for i in 0..n {
            if self.compare(problem.lower[i], problem.upper[i])? == Ordering::Greater {
                return Err(CompactQpErrorV1::InvalidBoxEvidence);
            }
            for j in 0..m {
                if self.compare(alpha[i][j], Rat::ZERO)? == Ordering::Less
                    || self.compare(beta[i][j], Rat::ZERO)? == Ordering::Less
                {
                    return Err(CompactQpErrorV1::InvalidBoxEvidence);
                }
            }
            for coordinate in 0..n {
                let (mut up, mut down) = (Rat::ZERO, Rat::ZERO);
                for j in 0..m {
                    self.structure(1)?;
                    let a = self.mul(alpha[i][j], problem.normals[j][coordinate])?;
                    let b = self.mul(beta[i][j], problem.normals[j][coordinate])?;
                    up = self.add(up, a)?;
                    down = self.add(down, b)?;
                }
                let target = if i == coordinate { Rat::ONE } else { Rat::ZERO };
                let negative = self.sub(Rat::ZERO, target)?;
                if self.compare(up, target)? != Ordering::Equal
                    || self.compare(down, negative)? != Ordering::Equal
                {
                    return Err(CompactQpErrorV1::InvalidBoxEvidence);
                }
            }
            let up = self.dot(&alpha[i][..m], &problem.bounds[..m])?;
            let down = self.dot(&beta[i][..m], &problem.bounds[..m])?;
            let negative_lower = self.sub(Rat::ZERO, problem.lower[i])?;
            if self.compare(up, problem.upper[i])? == Ordering::Greater
                || self.compare(down, negative_lower)? == Ordering::Greater
            {
                return Err(CompactQpErrorV1::InvalidBoxEvidence);
            }
        }
        self.attempt.progress.compact_domain_verified = true;
        Ok(problem)
    }

    pub(super) fn feasible(&mut self, p: &Problem, point: &[Rat; 4]) -> QpResult<bool> {
        for j in 0..p.m {
            self.structure(1)?;
            let lhs = self.dot(&p.normals[j][..p.n], &point[..p.n])?;
            if self.compare(lhs, p.bounds[j])? == Ordering::Greater {
                return Ok(false);
            }
        }
        Ok(true)
    }

    pub(super) fn objective(&mut self, p: &Problem, point: &[Rat; 4]) -> QpResult<Rat> {
        let linear = self.dot(&p.linear[..p.n], &point[..p.n])?;
        let mut quadratic = Rat::ZERO;
        for i in 0..p.n {
            self.structure(1)?;
            let row = self.dot(&p.curvature[i][..p.n], &point[..p.n])?;
            let term = self.mul(point[i], row)?;
            quadratic = self.add(quadratic, term)?;
        }
        let half_quadratic = self.mul(Rat::HALF, quadratic)?;
        self.sub(linear, half_quadratic)
    }

    pub(super) fn coarse_bound(&mut self, p: &Problem) -> QpResult<Rat> {
        self.structure(size_of::<[Rat; 4]>())?;
        let mut magnitudes = [Rat::ZERO; 4];
        let mut upper = Rat::ZERO;
        for (i, magnitude) in magnitudes.iter_mut().enumerate().take(p.n) {
            let lo = self.abs(p.lower[i])?;
            let hi = self.abs(p.upper[i])?;
            *magnitude = if self.compare(lo, hi)? == Ordering::Greater {
                lo
            } else {
                hi
            };
            let coefficient = self.abs(p.linear[i])?;
            let term = self.mul(coefficient, *magnitude)?;
            upper = self.add(upper, term)?;
        }
        for i in 0..p.n {
            for j in 0..p.n {
                self.structure(1)?;
                let coefficient = self.abs(p.curvature[i][j])?;
                let product = self.mul(magnitudes[i], magnitudes[j])?;
                let term = self.mul(coefficient, product)?;
                let half = self.mul(Rat::HALF, term)?;
                upper = self.add(upper, half)?;
            }
        }
        Ok(upper)
    }
}
