use super::*;
use crate::CellCheckpointV1;
use crate::CellKernelV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("temporal native fixture failed: {error:?}"),
    }
}

fn config(width: usize, tau: u64) -> TemporalTraceConfigV1 {
    TemporalTraceConfigV1 {
        model_digest: Digest32::of_bytes(b"temporal-head"),
        normalization_digest: Digest32::of_bytes(b"temporal-normalization"),
        generation: checked(Generation::new(/*value*/ 1)),
        width,
        time_constant_micros: tau,
    }
}

fn tick(width: usize, sequence: u64, time: u64) -> CellKernelTickV1 {
    let values = [-H, -H + 1, -17, -1, 0, 1, 17, H - 1, H];
    CellKernelTickV1 {
        scope_digest: Digest32::of_bytes(b"temporal-scope"),
        objective_digest: Digest32::of_bytes(b"temporal-objective"),
        ndu_digest: Digest32::of_bytes(b"temporal-ndu"),
        body_digest: Digest32::of_bytes(b"temporal-body"),
        input_digest: Digest32::of_bytes(b"temporal-input"),
        sequence,
        monotonic_micros: time,
        drive_q24: (0..width).map(|i| values[i % values.len()]).collect(),
        prediction_q24: (0..width).map(|i| -values[i % values.len()]).collect(),
    }
}

fn prior(
    config: &TemporalTraceConfigV1,
    input: &CellKernelTickV1,
    time: u64,
) -> TemporalTraceCheckpointV1 {
    let mut value = TemporalTraceCheckpointV1 {
        config: checked(config.digest()),
        scope: input.scope_digest,
        objective: input.objective_digest,
        body: input.body_digest,
        predecessor: Digest32::of_bytes(b"temporal-predecessor"),
        input: Digest32::of_bytes(b"temporal-prior-input"),
        sequence: input.sequence - 1,
        monotonic_micros: time,
        trace_q24: input.drive_q24.iter().rev().copied().collect(),
        digest: Digest32::ZERO,
    };
    value.digest = value.calculate_digest();
    value
}

fn actual_reply(
    config: &TemporalTraceConfigV1,
    input: &CellKernelTickV1,
    previous: Option<&TemporalTraceCheckpointV1>,
) -> Vec<u8> {
    let mut source = Vec::new();
    for value in [
        1,
        u64::from(previous.is_some()),
        config.width as u64,
        config.time_constant_micros,
        checked(interval(config, input, previous)),
        0,
        0,
        0,
    ] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for i in 0..config.width {
        source.extend_from_slice(&previous.map_or(0, |p| p.trace_q24[i]).to_le_bytes());
    }
    for value in input.drive_q24.iter().chain(&input.prediction_q24) {
        source.extend_from_slice(&value.to_le_bytes());
    }
    let before = source.clone();
    let mut reply = vec![0xa5; HEADER_BYTES + 32 * config.width];
    let written = checked(codex_utils_hia_native::neuron_temporal_trace(
        &source,
        &mut reply,
        &mut [],
    ));
    assert_eq!(written as usize, reply.len());
    assert_eq!(source, before);
    checked(admit_reply(config, input, previous, &reply, written));
    reply
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn full_clock_domain_and_first_transition_match_original_i128_arithmetic() {
    for width in [1, 9, 256] {
        let config = config(width, /*tau*/ 86_400_000_000);
        let input = tick(width, /*sequence*/ 1, /*time*/ u64::MAX);
        let (checkpoint, signal) = checked(config.step(&input, None));
        assert_eq!(checkpoint.trace_q24(), input.drive_q24);
        assert_eq!(signal.activation_q24, input.drive_q24);
        assert_eq!(signal.projection_count, 0);
        assert_eq!(checkpoint.digest(), checkpoint.calculate_digest());
        actual_reply(&config, &input, None);
    }
    for tau in [1, 2, 65_537, 86_400_000_000] {
        let config = config(/*width*/ 9, tau);
        for dt in [1, 2, u64::MAX - tau - 1, u64::MAX - tau, u64::MAX] {
            let input = tick(config.width, /*sequence*/ 2, dt);
            let previous = prior(&config, &input, /*time*/ 0);
            let before = previous.clone();
            let (checkpoint, signal) = checked(config.step(&input, Some(&previous)));
            let expected: Vec<i64> = previous
                .trace_q24
                .iter()
                .zip(&input.drive_q24)
                .map(|(&old, &drive)| {
                    ((i128::from(tau) * i128::from(old) + i128::from(dt) * i128::from(drive))
                        / (i128::from(tau) + i128::from(dt))) as i64
                })
                .collect();
            let error = expected
                .iter()
                .zip(&input.prediction_q24)
                .map(|(&trace, &prediction)| (trace - prediction).abs())
                .sum::<i64>()
                / config.width as i64;
            let active = (expected.iter().filter(|&&value| value > 0).count() * 1_000_000
                / config.width) as u32;
            assert_eq!(checkpoint.trace_q24(), expected);
            assert_eq!(signal.activation_q24, expected);
            assert_eq!(signal.prediction_error_q24, error);
            assert_eq!(signal.active_fraction_ppm, active);
            assert_eq!(signal.projection_count, 0);
            assert_eq!(checkpoint.predecessor, previous.digest());
            assert_eq!(checkpoint.digest(), checkpoint.calculate_digest());
            assert_eq!(previous, before);
        }
    }
}

#[test]
fn reply_echo_reserved_fields_extent_and_written_length_are_strict() {
    let config = config(/*width*/ 3, /*tau*/ 65_537);
    let input = tick(config.width, /*sequence*/ 2, /*time*/ 9);
    let previous = prior(&config, &input, /*time*/ 3);
    let original = actual_reply(&config, &input, Some(&previous));
    for index in 0..original.len() / 8 {
        let mut changed = original.clone();
        let value = checked(word(&changed, index)) ^ 1;
        put(&mut changed, index, value);
        assert!(matches!(
            admit_reply(
                &config,
                &input,
                Some(&previous),
                &changed,
                changed.len() as u32
            ),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
    for length in [0, 7, 63, original.len() - 1] {
        assert!(matches!(
            admit_reply(
                &config,
                &input,
                Some(&previous),
                &original[..length],
                length as u32,
            ),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
    let mut longer = original.clone();
    longer.push(0);
    assert!(matches!(
        admit_reply(
            &config,
            &input,
            Some(&previous),
            &longer,
            longer.len() as u32
        ),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    for written in [
        0,
        original.len() as u32 - 1,
        original.len() as u32 + 1,
        u32::MAX,
    ] {
        assert!(matches!(
            admit_reply(&config, &input, Some(&previous), &original, written),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
}

#[test]
fn coordinated_trace_and_summary_changes_cannot_replace_the_hia_result() {
    let config = config(/*width*/ 3, /*tau*/ 11);
    for has_previous in [false, true] {
        let input = tick(
            config.width,
            if has_previous { 2 } else { 1 },
            /*time*/ 9,
        );
        let prior_value = prior(&config, &input, /*time*/ 3);
        let previous = has_previous.then_some(&prior_value);
        let mut reply = actual_reply(&config, &input, previous);
        let at = HEADER_WORDS + 3 * config.width;
        let changed = checked(word(&reply, at)) ^ 1;
        put(&mut reply, at, changed);
        let values: Vec<i64> = (0..config.width)
            .map(|i| checked(word(&reply, at + i)) as i64)
            .collect();
        let error = values
            .iter()
            .zip(&input.prediction_q24)
            .map(|(&trace, &prediction)| (trace - prediction).unsigned_abs())
            .sum::<u64>()
            / config.width as u64;
        let active = values.iter().filter(|&&value| value > 0).count() as u64 * 1_000_000
            / config.width as u64;
        put(&mut reply, /*index*/ 5, active);
        put(&mut reply, /*index*/ 6, error);
        assert!(matches!(
            admit_reply(&config, &input, previous, &reply, reply.len() as u32),
            Err(CellExecutionError::StateTransitionRejected)
        ));
    }
}
