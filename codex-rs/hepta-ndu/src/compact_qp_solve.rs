use std::cmp::Ordering;
use std::mem::size_of;

use super::arithmetic::Engine;
use super::validate::Problem;
use super::*;

impl Engine<'_> {
    fn independent(
        &mut self,
        p: &Problem,
        rows: &[usize],
        matrix: &mut [[Rat; 4]; 4],
    ) -> QpResult<bool> {
        self.structure(rows.len() * p.n * size_of::<Rat>() + 1)?;
        self.attempt.progress.metrics.rank_requests += 1;
        for (r, &index) in rows.iter().enumerate() {
            matrix[r][..p.n].copy_from_slice(&p.normals[index][..p.n]);
        }
        let mut rank = 0;
        for column in 0..p.n {
            self.structure(1)?;
            let mut pivot = None;
            for (row, values) in matrix.iter().enumerate().take(rows.len()).skip(rank) {
                if self.compare(values[column], Rat::ZERO)? != Ordering::Equal {
                    pivot = Some(row);
                    break;
                }
            }
            let Some(pivot) = pivot else { continue };
            if pivot != rank {
                self.structure(2 * size_of::<[Rat; 4]>())?;
                matrix.swap(rank, pivot);
            }
            let divisor = matrix[rank][column];
            for c in column..p.n {
                matrix[rank][c] = self.div(matrix[rank][c], divisor)?;
            }
            for row in rank + 1..rows.len() {
                let factor = matrix[row][column];
                for c in column..p.n {
                    self.structure(1)?;
                    let term = self.mul(factor, matrix[rank][c])?;
                    matrix[row][c] = self.sub(matrix[row][c], term)?;
                }
            }
            rank += 1;
            if rank == rows.len() {
                break;
            }
        }
        Ok(rank == rows.len())
    }

    fn kkt(
        &mut self,
        p: &Problem,
        rows: &[usize],
        matrix: &mut [[Rat; 9]; 8],
    ) -> QpResult<Option<([Rat; 4], [Rat; 7])>> {
        let dimension = p.n + rows.len();
        self.structure(dimension * (dimension + 1) * size_of::<Rat>() + 1)?;
        self.attempt.progress.metrics.kkt_requests += 1;
        for (i, values) in matrix.iter_mut().enumerate().take(dimension) {
            for (j, value) in values.iter_mut().enumerate().take(dimension) {
                *value = match (i < p.n, j < p.n) {
                    (true, true) => p.curvature[i][j],
                    (true, false) => p.normals[rows[j - p.n]][i],
                    (false, true) => p.normals[rows[i - p.n]][j],
                    (false, false) => Rat::ZERO,
                };
            }
            values[dimension] = if i < p.n {
                p.linear[i]
            } else {
                p.bounds[rows[i - p.n]]
            };
        }
        for column in 0..dimension {
            self.structure(1)?;
            let mut pivot = None;
            for (row, values) in matrix.iter().enumerate().take(dimension).skip(column) {
                if self.compare(values[column], Rat::ZERO)? != Ordering::Equal {
                    pivot = Some(row);
                    break;
                }
            }
            let Some(pivot) = pivot else {
                self.attempt.progress.metrics.singular_returns += 1;
                return Ok(None);
            };
            if pivot != column {
                self.structure(2 * size_of::<[Rat; 9]>())?;
                matrix.swap(column, pivot);
            }
            let divisor = matrix[column][column];
            for c in column..=dimension {
                matrix[column][c] = self.div(matrix[column][c], divisor)?;
            }
            for row in 0..dimension {
                if row == column {
                    continue;
                }
                let factor = matrix[row][column];
                for c in column..=dimension {
                    self.structure(1)?;
                    let term = self.mul(factor, matrix[column][c])?;
                    matrix[row][c] = self.sub(matrix[row][c], term)?;
                }
            }
        }
        self.structure(size_of::<[Rat; 4]>() + size_of::<[Rat; 7]>())?;
        let mut point = [Rat::ZERO; 4];
        let mut multipliers = [Rat::ZERO; 7];
        for i in 0..p.n {
            point[i] = matrix[i][dimension];
        }
        for (j, &row) in rows.iter().enumerate() {
            multipliers[row] = matrix[p.n + j][dimension];
        }
        self.attempt.progress.metrics.unique_returns += 1;
        Ok(Some((point, multipliers)))
    }

    fn check_kkt(
        &mut self,
        p: &Problem,
        rows: &[usize],
        point: &[Rat; 4],
        multipliers: &[Rat; 7],
    ) -> QpResult<CompactQpSubsetDispositionV1> {
        if !self.feasible(p, point)? {
            return Ok(CompactQpSubsetDispositionV1::InfeasiblePoint);
        }
        for &multiplier in &multipliers[..p.m] {
            if self.compare(multiplier, Rat::ZERO)? == Ordering::Less {
                return Ok(CompactQpSubsetDispositionV1::NegativeMultiplier);
            }
        }
        for &row in rows {
            let lhs = self.dot(&p.normals[row][..p.n], &point[..p.n])?;
            if self.compare(lhs, p.bounds[row])? != Ordering::Equal {
                return Err(CompactQpErrorV1::InternalInvariant);
            }
        }
        for i in 0..p.n {
            let mut lhs = self.dot(&p.curvature[i][..p.n], &point[..p.n])?;
            for (row, &multiplier) in multipliers.iter().enumerate().take(p.m) {
                self.structure(1)?;
                let term = self.mul(p.normals[row][i], multiplier)?;
                lhs = self.add(lhs, term)?;
            }
            if self.compare(lhs, p.linear[i])? != Ordering::Equal {
                return Err(CompactQpErrorV1::InternalInvariant);
            }
        }
        Ok(CompactQpSubsetDispositionV1::Accepted)
    }

    fn retain(&mut self, record: CompactQpSubsetRecordV1) -> QpResult<()> {
        if self.attempt.progress.record_count >= COMPACT_QP_MAX_SUBSETS_V1 {
            return Err(CompactQpErrorV1::InternalInvariant);
        }
        self.structure(size_of::<CompactQpSubsetRecordV1>())?;
        let progress = &mut self.attempt.progress;
        progress.records[progress.record_count] = Some(record);
        progress.record_count += 1;
        Ok(())
    }

    fn subset(
        &mut self,
        p: &Problem,
        rows: &[usize],
        rank_matrix: &mut [[Rat; 4]; 4],
        kkt_matrix: &mut [[Rat; 9]; 8],
    ) -> QpResult<()> {
        self.structure(1)?;
        let mut mask = 0_u8;
        for &row in rows {
            mask |= 1_u8 << row;
        }
        let progress = &mut self.attempt.progress;
        if progress.metrics.subset_requests >= COMPACT_QP_MAX_SUBSETS_V1 as u16 {
            return Err(CompactQpErrorV1::InternalInvariant);
        }
        progress.metrics.subset_requests += 1;
        progress.current_subset = Some(mask);
        progress.stage = CompactQpStageV1::Rank;
        let mut record = CompactQpSubsetRecordV1 {
            mask,
            dimension: (p.n + rows.len()) as u8,
            disposition: CompactQpSubsetDispositionV1::DependentNormals,
            point: None,
            multipliers: None,
            value: None,
        };
        if !self.independent(p, rows, rank_matrix)? {
            return self.retain(record);
        }
        self.attempt.progress.stage = CompactQpStageV1::Kkt;
        let Some((point, multipliers)) = self.kkt(p, rows, kkt_matrix)? else {
            record.disposition = CompactQpSubsetDispositionV1::SingularKkt;
            return self.retain(record);
        };
        self.attempt.progress.stage = CompactQpStageV1::Candidate;
        record.point = Some(point);
        record.multipliers = Some(multipliers);
        record.disposition = self.check_kkt(p, rows, &point, &multipliers)?;
        if record.disposition != CompactQpSubsetDispositionV1::Accepted {
            return self.retain(record);
        }
        self.attempt.progress.stage = CompactQpStageV1::Objective;
        let value = self.objective(p, &point)?;
        record.value = Some(value);
        self.retain(record)?;
        let best = self
            .attempt
            .progress
            .incumbent
            .as_ref()
            .ok_or(CompactQpErrorV1::InternalInvariant)?
            .value;
        if self.compare(value, best)? == Ordering::Greater {
            self.structure(size_of::<CompactQpIncumbentV1>())?;
            self.attempt.progress.incumbent = Some(CompactQpIncumbentV1 {
                point,
                value,
                subset_mask: Some(mask),
            });
        }
        Ok(())
    }

    pub(super) fn solve_input(&mut self, input: &CompactQpInputV1) -> QpResult<()> {
        self.attempt
            .counter
            .checkpoint()
            .map_err(CompactQpErrorV1::Work)?;
        let p = self.validate_input(input)?;
        self.attempt.progress.stage = CompactQpStageV1::Objective;
        let initial_value = self.objective(&p, &p.initial)?;
        self.structure(size_of::<CompactQpIncumbentV1>())?;
        self.attempt.progress.incumbent = Some(CompactQpIncumbentV1 {
            point: p.initial,
            value: initial_value,
            subset_mask: None,
        });
        let upper = self.coarse_bound(&p)?;
        self.structure(size_of::<Rat>())?;
        self.attempt.progress.coarse_upper = Some(upper);

        // Increasing cardinality, then lexicographic indices. All zero-multiplier
        // extensions are included; there is no positive-coordinate support cutoff.
        self.structure(size_of::<[[Rat; 4]; 4]>() + size_of::<[[Rat; 9]; 8]>())?;
        let mut rank_matrix = [[Rat::ZERO; 4]; 4];
        let mut kkt_matrix = [[Rat::ZERO; 9]; 8];
        self.subset(&p, &[], &mut rank_matrix, &mut kkt_matrix)?;
        for count in 1..=p.n.min(p.m) {
            self.structure(size_of::<[usize; 4]>())?;
            let mut rows = [0, 1, 2, 3];
            loop {
                self.subset(&p, &rows[..count], &mut rank_matrix, &mut kkt_matrix)?;
                self.structure(count + 1)?;
                let mut position = count;
                while position > 0 && rows[position - 1] == p.m - count + position - 1 {
                    position -= 1;
                }
                if position == 0 {
                    break;
                }
                rows[position - 1] += 1;
                for i in position..count {
                    rows[i] = rows[i - 1] + 1;
                }
            }
        }
        let mut expected = 0_usize;
        for mask in 0_u16..(1_u16 << p.m) {
            self.structure(1)?;
            if mask.count_ones() as usize <= p.n {
                expected += 1;
            }
        }
        if self.attempt.progress.record_count != expected
            || usize::from(self.attempt.progress.metrics.subset_requests) != expected
        {
            return Err(CompactQpErrorV1::InternalInvariant);
        }
        let best = self
            .attempt
            .progress
            .incumbent
            .as_ref()
            .ok_or(CompactQpErrorV1::InternalInvariant)?
            .value;
        if self.compare(best, upper)? == Ordering::Greater {
            return Err(CompactQpErrorV1::InternalInvariant);
        }
        self.attempt.progress.stage = CompactQpStageV1::FinalCheckpoint;
        self.attempt
            .counter
            .checkpoint()
            .map_err(CompactQpErrorV1::Work)?;
        self.attempt.progress.complete = true;
        self.attempt.progress.current_subset = None;
        self.attempt.progress.stage = CompactQpStageV1::Complete;
        Ok(())
    }
}
