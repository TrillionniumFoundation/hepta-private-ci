use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use crate::ResearchHistoryCalibrationV1;
use crate::ResearchMomentTaskV1;
use super::Budget;
use super::E;
use super::ResearchTerminalKernelCompatibilityV1;
use super::ResearchTerminalKernelModelV1;

pub(super) fn validate(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    second: &ResearchTerminalKernelModelV1,
    scopes: [Digest32; 4],
    budget: &mut Budget<'_>,
) -> Result<ResearchTerminalKernelCompatibilityV1, E> {
    let n = usize::from(calibration.latent_states);
    let m = usize::from(second.next_latent_states);
    let q2 = 1_u64 << second.probability_bits;
    let q1_squared = 1_u64 << (2 * calibration.probability_bits);
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.terminal-kernel.d2.raw-second.v1\0");
    hash.update(&[calibration.latent_states, second.next_latent_states, second.probability_bits]);
    // Complete validation precedes every weighted contraction, including M=0 rows.
    for a in 0..4 {
        for y in 0..4 {
            for b in 0..4 {
                budget.step()?;
                let actual = task.actions.get(a).and_then(|first| first.observations.get(y))
                    .and_then(|history| history.actions.get(b));
                let row = &second.rows[a][y][b];
                let width = actual.map_or(0, |action| action.outcomes.len());
                for z in 0..4 {
                    budget.step()?;
                    let expected = actual.and_then(|action| action.outcomes.get(z));
                    if row.labels[z].as_ref() != expected {
                        return Err(E::LabelMismatch([a as u8, y as u8, b as u8, z as u8]));
                    }
                    match &row.labels[z] {
                        None => hash.update(&[0]),
                        Some(label) => {
                            // Already equal to a fully validated task label, so length <=64.
                            let id = label.observation_id.as_str().as_bytes();
                            hash.update(&[1, id.len() as u8]);
                            hash.update(id);
                            hash.update(&label.count.to_be_bytes());
                            hash.update(&label.terminal_loss_ticks.to_be_bytes());
                            hash.update(label.output_contract_digest.as_array());
                        }
                    }
                }
                for j in 0..4 {
                    let mut remaining = if actual.is_some() && j < n { q2 } else { 0 };
                    for k in 0..4 {
                        for z in 0..4 {
                            budget.step()?;
                            let mass = row.joint[j][k][z];
                            if actual.is_none() || j >= n || k >= m || z >= width {
                                if mass != 0 { return Err(E::InvalidInput("second-kernel padding")); }
                            } else {
                                remaining = remaining.checked_sub(mass)
                                    .ok_or(E::InvalidInput("second-kernel normalization"))?;
                            }
                            hash.update(&mass.to_be_bytes());
                        }
                    }
                    if remaining != 0 { return Err(E::InvalidInput("second-kernel normalization")); }
                }
            }
        }
    }
    let mut history_masses = [[0_u64; 4]; 4];
    let mut terminal_joint_masses = [[[[0_u64; 4]; 4]; 4]; 4];
    let mut checked_rows = [0_u16; 3];
    let mut largest_cross_product = 0_u128;
    for (a, first) in task.actions.iter().enumerate() {
        let mut weights = [[0_u64; 4]; 4];
        for (y, history) in first.observations.iter().enumerate() {
            for (j, by_history) in weights.iter_mut().enumerate().take(n) {
                for i in 0..n {
                    budget.step()?;
                    let mass = calibration.initial[i].checked_mul(calibration.actions[a].joint[i][j][y])
                        .ok_or(E::Arithmetic)?;
                    by_history[y] = by_history[y].checked_add(mass).ok_or(E::Arithmetic)?;
                }
                budget.step()?;
                history_masses[a][y] = history_masses[a][y]
                    .checked_add(by_history[y]).ok_or(E::Arithmetic)?;
            }
            let history_mass = history_masses[a][y];
            let denominator = history_mass.checked_mul(q2).ok_or(E::Arithmetic)?;
            for (b, action) in history.actions.iter().enumerate() {
                budget.step()?;
                let row = &second.rows[a][y][b];
                let total = action.outcomes.iter().map(|terminal| u64::from(terminal.count)).sum::<u64>();
                for (z, terminal) in action.outcomes.iter().enumerate() {
                    let mut numerator = 0_u64;
                    for (j, by_history) in weights.iter().enumerate().take(n) {
                        for k in 0..m {
                            budget.step()?;
                            let mass = by_history[y].checked_mul(row.joint[j][k][z])
                                .ok_or(E::Arithmetic)?;
                            numerator = numerator.checked_add(mass).ok_or(E::Arithmetic)?;
                        }
                    }
                    terminal_joint_masses[a][y][b][z] = numerator;
                    if history_mass != 0 {
                        budget.step()?;
                        let left = u128::from(numerator).checked_mul(u128::from(total))
                            .ok_or(E::Arithmetic)?;
                        let right = u128::from(terminal.count).checked_mul(u128::from(denominator))
                            .ok_or(E::Arithmetic)?;
                        largest_cross_product = largest_cross_product.max(left).max(right);
                        if left != right {
                            return Err(E::TerminalLawMismatch([a as u8, y as u8, b as u8, z as u8]));
                        }
                        checked_rows[2] += 1;
                    }
                }
                checked_rows[usize::from(history_mass == 0)] += 1;
            }
        }
    }
    budget.step()?;
    Ok(ResearchTerminalKernelCompatibilityV1 {
        task_identity: Digest32::ZERO, calibration_input_identity: Digest32::ZERO,
        raw_second_kernel_identity: hash.finish(), input_identity: Digest32::ZERO,
        first_scopes: scopes, history_masses, terminal_joint_masses,
        units: [q1_squared, q2], checked_rows, largest_cross_product,
    })
}
