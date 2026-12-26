use super::super::Reset;
use super::super::Slot;
use super::CAP;
use super::Calibration;
use super::Error;
use super::State;
use pretty_assertions::assert_eq;

// A separate table with C(s) = s and r(s) = 0.2 - 0.25*s + 0.03*s².
// This makes the reference risk and its resting value independent of the planner.
fn quadratic() -> Calibration {
    let mut values = vec![0.0; 4096 * 8];
    for (i, row) in values.chunks_exact_mut(8).enumerate() {
        let s = i as f64 / 256.0 - 8.05;
        row[0] = 1.0;
        row[4] = (0.2 - 0.25 * s + 0.03 * s * s) / 1.5;
        row[5] = (-0.25 + 0.06 * s) / 384.0;
        row[6] = 0.03 / (256.0 * 384.0);
    }
    Calibration { values }
}

#[test]
fn planned_path_agrees_with_full_clipped_rollout() -> Result<(), Error> {
    let table = quadratic();
    let mut saturated = [false; 2];
    for s in [-0.55, -0.035, 0.0, 0.244, 0.42] {
        for h in [0.197, 0.2, 0.241, 0.283] {
            let targets = table.plan(s, h)?;
            let x = targets[64];
            let mut z = State { s, h };
            for (tick, reference) in targets.into_iter().enumerate() {
                let requested = match tick {
                    0..65 => x,
                    65 => 0.4 * z.s,
                    _ => 0.0,
                };
                let u = table.prescribe(z.s, z.h, requested)?;
                let drive = if tick < 65 {
                    saturated[0] |= u < -CAP;
                    saturated[1] |= u > CAP;
                    u.clamp(-CAP, CAP)
                } else {
                    u
                };
                z = table.step(z, drive)?;
                assert!((z.s - reference).abs() < 1e-11, "tick {tick} from {s}, {h}");
            }
            assert!(z.s.abs() < 1e-11 && (z.h - 0.2).abs() < 1e-8);
        }
    }
    assert_eq!(saturated, [true, true]);
    Ok(())
}

#[test]
fn planned_reset_from_consecutive_fast_readings() -> Result<(), Error> {
    let table = quadratic();
    let mut slot = table.quiet()?;
    for drive in [-0.52, 0.0, -0.48, -0.5] {
        slot.replace_with(drive, Reset::Planned)?;
        let out = slot.erase(Reset::Planned)?;
        assert!(out.s.abs() < 1e-11 && (out.h - 0.2).abs() < 1e-8);
    }
    Ok(())
}

#[test]
fn unbracketed_plan_retains_the_slot() {
    let table = quadratic();
    // Too much slow pressure for any target in the planning interval.
    let state = State { s: 0.0, h: 0.43 };
    let mut slot = Slot {
        table: &table,
        state,
    };
    assert_eq!(
        slot.replace_with(/*drive*/ -0.5, Reset::Planned),
        Err(Error::State)
    );
    assert_eq!([slot.state.s, slot.state.h], [state.s, state.h]);
}
