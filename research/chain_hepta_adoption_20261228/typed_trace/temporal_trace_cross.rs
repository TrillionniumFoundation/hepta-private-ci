//! Development-only cross-reader regression. Both kernels start from their own input prefix.
#[cfg(test)]
mod tests {
    use std::fs;
    use std::path::Path;

    use codex_hepta_types::Digest32;
    use codex_hepta_types::Generation;

    use crate::CellCheckpointV1;
    use crate::CellKernelTickV1;
    use crate::CellKernelV1;
    use crate::cell_test_support::checked;
    use crate::cell_test_support::d;
    use crate::temporal_trace_exponential::ExponentialTraceConfig;
    use crate::temporal_trace_precise::PreciseTraceConfig;

    const BASE: u128 = (1 << 74) + (1 << 45);
    const UPPER: u128 = BASE + (1 << 27);
    const RATES: [u128; 8] = [UPPER, UPPER, BASE, BASE, 0, 1 << 47, 1 << 102, u128::MAX];
    const H: i64 = 1 << 27;
    const ZERO: [i128; 8] = [0, 0, 0, 0, 0, 0, 0, 0];
    const OLD_SECOND: [i128; 8] = [
        140737488125952, -140737488125952, 140737488125952, -140737488125952,
        0, 0, 23880839521158484615168, -37778931862957161709568,
    ];
    const NEW_SECOND: [i128; 8] = [
        140737488355329, -140737488355329, 140737488355328, -140737488355328,
        0, -1048576, 23880839521158484666921, -37778931862957161709568,
    ];
    const OLD_THIRD: [i128; 8] = [
        140737487601664, -140737487601664, 140737487601664, -140737487601664,
        0, 0, 8785269897748677594507, 0,
    ];
    const NEW_THIRD: [i128; 8] = [
        140737487831041, -140737487831041, 140737487831040, -140737487831040,
        0, -1048576, 8785269897748677580832, 0,
    ];
    const ZERO_OUT: [i64; 8] = [0, 0, 0, 0, 0, 0, 0, 0];
    const OLD_OUT: [i64; 8] = [0, 0, 0, 0, 0, 0, 84841785, -134217728];
    const NEW_OUT: [i64; 8] = [1, -1, 0, 0, 0, 0, 84841785, -134217728];
    const THIRD_OUT: [i64; 8] = [0, 0, 0, 0, 0, 0, 31211549, 0];

    fn repeat<T: Copy>(row: &[T; 8], width: usize) -> Vec<T> {
        row.iter().copied().cycle().take(width).collect()
    }

    fn frame(width: usize, sequence: u64) -> CellKernelTickV1 {
        let drive = if sequence == 2 {
            [H, -H, H, -H, H, -H, H, -H]
        } else {
            ZERO_OUT
        };
        CellKernelTickV1 {
            scope_digest: d("history"),
            objective_digest: d("readback"),
            body_digest: d("cross-view"),
            ndu_digest: d("control"),
            input_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
            sequence,
            monotonic_micros: sequence,
            prediction_q24: vec![0; width],
            drive_q24: repeat(&drive, width),
        }
    }

    fn round_trip_width(directory: &Path, width: usize) {
        let rates = repeat(&RATES, width);
        let old = checked(ExponentialTraceConfig::new(
            d("model"), d("scale"), d("weights"), checked(Generation::new(1)), rates.clone(),
        ));
        let new = checked(PreciseTraceConfig::new(
            d("model"), d("scale"), d("weights"), checked(Generation::new(1)), rates,
        ));
        assert_ne!(checked(old.digest()), checked(new.digest()));
        let bytes = 317 + 40 * width;
        let mut legacy = None;
        let mut current = None;
        let mut records = Vec::new();
        for (seq, a, b, y, z) in [
            (1, ZERO, ZERO, ZERO_OUT, ZERO_OUT),
            (2, OLD_SECOND, NEW_SECOND, OLD_OUT, NEW_OUT),
            (3, OLD_THIRD, NEW_THIRD, THIRD_OUT, THIRD_OUT),
        ] {
            let tick = frame(width, seq);
            let (before, s3) = checked(old.step(&tick, legacy.as_ref()));
            let (after, s4) = checked(new.step(&tick, current.as_ref()));
            assert_eq!(before.scaled(), repeat(&a, width));
            assert_eq!(after.scaled(), repeat(&b, width));
            assert_eq!(s3.activation_q24, repeat(&y, width));
            assert_eq!(s4.activation_q24, repeat(&z, width));
            assert_eq!(before.trace_q24(), s3.activation_q24);
            assert_eq!(after.trace_q24(), s4.activation_q24);
            assert_eq!(before.encoded().len(), bytes);
            assert_eq!(after.encoded().len(), bytes);
            assert_ne!(before.digest(), after.digest());
            let path3 = directory.join(format!("{width}-{seq}.hte3"));
            let path4 = directory.join(format!("{width}-{seq}.hte4"));
            checked(fs::write(&path3, before.encoded()));
            checked(fs::write(&path4, after.encoded()));
            records.push((path3, path4, before.digest(), after.digest(), tick));
            legacy = Some(before);
            current = Some(after);
        }
        drop(legacy);
        drop(current);

        let mut replay3 = None;
        let mut replay4 = None;
        for (path3, path4, id3, id4, tick) in records {
            let wire3 = checked(fs::read(&path3));
            let wire4 = checked(fs::read(&path4));
            let older = checked(old.restore(&wire3, id3));
            let newer = checked(new.restore(&wire4, id4));
            let observed = checked(new.view_hte3(&wire3, id3));
            assert_eq!(observed.sequence, older.sequence());
            assert_eq!(observed.time, older.monotonic_micros());
            assert_eq!(observed.scaled, older.scaled());
            assert_eq!(observed.trace_q24, older.trace_q24());
            let (again3, _) = checked(old.step(&tick, replay3.as_ref()));
            let (again4, _) = checked(new.step(&tick, replay4.as_ref()));
            assert_eq!(again3, older);
            assert_eq!(again4, newer);
            assert_eq!(again3.encoded(), wire3.as_slice());
            assert_eq!(again4.encoded(), wire4.as_slice());
            assert_eq!(checked(fs::read(&path3)), wire3);
            assert_eq!(checked(fs::read(&path4)), wire4);
            replay3 = Some(older);
            replay4 = Some(newer);
            checked(fs::remove_file(path3));
            checked(fs::remove_file(path4));
        }
    }

    #[test]
    fn persisted_hte3_view_and_separate_hte4_replay() {
        let directory = std::env::temp_dir().join(format!("hte-view-{}", std::process::id()));
        checked(fs::create_dir(&directory));
        for width in [8, 151, 196] {
            round_trip_width(&directory, width);
        }
        checked(fs::remove_dir(directory));
    }
}
