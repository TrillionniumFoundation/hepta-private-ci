//! Same constant-drive experiment for both versions. The isolated runner invokes this
//! exact key twice, first with a fresh directory, then with the writer gone.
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
    use crate::relaxation;
    use crate::temporal_trace_anchored::AnchoredTraceConfig;
    use crate::temporal_trace_precise::PreciseTraceConfig;

    // rate, unsigned drive, absolute split and end, scaled middle and one-span end, Q24 end.
    const CASES: [(u128, i64, u64, u64, i128, i128, i64); 2] = [
        (1757336878966648154435781817106, 1, 2, 3, 82442111944226, 140737488355328, 0),
        (220152716199, 16777216, 17, 177781701445854, 3281, 36451009484029951, 129),
    ];

    fn tick(sequence: u64, time: u64, drive: i64) -> CellKernelTickV1 {
        let input = format!("span/{sequence}/{time}/{drive}");
        CellKernelTickV1 {
            scope_digest: d("span"),
            objective_digest: d("one-span"),
            body_digest: d("readout"),
            ndu_digest: d("input"),
            input_digest: Digest32::of_bytes(input.as_bytes()),
            sequence,
            monotonic_micros: time,
            prediction_q24: vec![0],
            drive_q24: vec![drive],
        }
    }

    fn persist(dir: &Path, name: &str, wire: &[u8], digest: Digest32) {
        checked(fs::write(dir.join(name), wire));
        checked(fs::write(dir.join(format!("{name}.pin")), digest.as_array()));
    }

    fn load(dir: &Path, name: &str) -> (Vec<u8>, Digest32) {
        let raw = checked(fs::read(dir.join(name)));
        let pin = checked(fs::read(dir.join(format!("{name}.pin"))));
        let bytes: [u8; 32] = checked(pin.try_into());
        (raw, Digest32::from_array(bytes))
    }

    #[test]
    fn q102_single_span_and_split_reopen() {
        let root = std::env::temp_dir().join("span386");
        let cold = root.is_dir();
        if !cold {
            checked(fs::create_dir(&root));
        }
        for (id, (rate, unsigned, split, end, midway, total, output)) in CASES.into_iter().enumerate() {
            for sign in [-1_i64, 1] {
                let dir = root.join(format!("{id}_{sign}"));
                let drive = sign * unsigned;
                let m = i128::from(sign) * midway;
                let y = i128::from(sign) * total;
                let z = y + i128::from(sign);
                let q = sign * output;
                let p = q + sign;
                let cfg4 = checked(PreciseTraceConfig::new(
                    d("model"), d("normalization"), d("weights"), checked(Generation::new(1)), vec![rate],
                ));
                let cfg5 = checked(AnchoredTraceConfig::new(
                    d("model"), d("normalization"), d("weights"), checked(Generation::new(1)), vec![rate],
                ));
                assert_ne!(checked(cfg4.digest()), checked(cfg5.digest()));
                assert_eq!(relaxation::next(0, drive, rate, checked((end - 1).try_into())), Some(y));
                assert_eq!(relaxation::next(0, drive, rate, checked((split - 1).try_into())), Some(m));
                assert_eq!(relaxation::next(m, drive, rate, checked((end - split).try_into())), Some(z));

                let a = tick(1, 1, 0);
                let b = tick(2, split, drive);
                let c = tick(3, end, drive);
                let direct = tick(2, end, drive);
                let (a4, _) = checked(cfg4.step(&a, None));
                let (a5, _) = checked(cfg5.step(&a, None));
                let (one4, sig4) = checked(cfg4.step(&direct, Some(&a4)));
                let (one5, sig5) = checked(cfg5.step(&direct, Some(&a5)));
                assert_eq!(one4.scaled(), vec![y]);
                assert_eq!(checked(cfg5.scaled(&one5)), vec![y]);
                assert_eq!(sig4.activation_q24, vec![q]);
                assert_eq!(sig5.activation_q24, vec![q]);

                let (middle4, middle5) = if cold {
                    let (w4, i4) = load(&dir, "middle4");
                    let (w5, i5) = load(&dir, "middle5");
                    let v4 = checked(cfg4.restore(&w4, i4));
                    let v5 = checked(cfg5.restore(&w5, i5));
                    assert_eq!(v4, checked(cfg4.step(&b, Some(&a4))).0);
                    assert_eq!(v5, checked(cfg5.step(&b, Some(&a5))).0);
                    (v4, v5)
                } else {
                    checked(fs::create_dir(&dir));
                    let v4 = checked(cfg4.step(&b, Some(&a4))).0;
                    let v5 = checked(cfg5.step(&b, Some(&a5))).0;
                    persist(&dir, "middle4", v4.encoded(), v4.digest());
                    persist(&dir, "middle5", v5.encoded(), v5.digest());
                    (v4, v5)
                };
                assert_eq!(middle4.scaled(), vec![m]);
                assert_eq!(checked(cfg5.scaled(&middle5)), vec![m]);
                assert_eq!(middle4.trace_q24(), vec![0]);
                assert_eq!(checked(cfg5.trace_q24(&middle5)), vec![0]);

                let (last4, small4) = checked(cfg4.step(&c, Some(&middle4)));
                let (last5, small5) = checked(cfg5.step(&c, Some(&middle5)));
                assert_eq!(last4.scaled(), vec![z]);
                assert_eq!(checked(cfg5.scaled(&last5)), vec![y]);
                assert_eq!(small4.activation_q24, vec![p]);
                assert_eq!(small5.activation_q24, vec![q]);
                assert_ne!(last4.digest(), one4.digest());
                assert_ne!(last5.digest(), one5.digest());
                if cold {
                    let (w4, i4) = load(&dir, "last4");
                    let (w5, i5) = load(&dir, "last5");
                    assert_eq!(last4.encoded(), w4.as_slice());
                    assert_eq!(last5.encoded(), w5.as_slice());
                    assert_eq!(last4, checked(cfg4.restore(&w4, i4)));
                    assert_eq!(last5, checked(cfg5.restore(&w5, i5)));
                } else {
                    persist(&dir, "last4", last4.encoded(), last4.digest());
                    persist(&dir, "last5", last5.encoded(), last5.digest());
                }
            }
        }
    }
}
