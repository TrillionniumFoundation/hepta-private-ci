use super::*;
use crate::TemporalTraceConfigV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn config() -> TemporalTraceConfigV2 {
    TemporalTraceConfigV2 {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 1,
        time_constant_micros: MAX_TAU_MICROS,
    }
}

fn tick() -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        body_digest: d("body"),
        input_digest: d("input"),
        sequence: 1,
        monotonic_micros: 1,
        drive_q24: vec![0],
        prediction_q24: vec![0],
    }
}

#[test]
fn v1_stays_zero_while_v2_accumulates_and_projects_positive_after_8192_steps() {
    let v2 = config();
    let v1 = TemporalTraceConfigV1 {
        model_digest: v2.model_digest,
        normalization_digest: v2.normalization_digest,
        generation: v2.generation,
        width: v2.width,
        time_constant_micros: v2.time_constant_micros,
    };
    let mut input = tick();
    let mut old = checked(v1.step(&input, /*previous*/ None)).0;
    let mut precise = checked(v2.step(&input, /*previous*/ None)).0;
    input.drive_q24[0] = Q;
    for elapsed in 1..=8192_u64 {
        input.sequence = elapsed + 1;
        input.monotonic_micros = elapsed + 1;
        old = checked(v1.step(&input, Some(&old))).0;
        precise = checked(v2.step(&input, Some(&precise))).0;
        assert_eq!(old.trace_q24(), &[0]);
        if elapsed == 1 {
            assert_eq!(precise.trace_q61(), &[26_687_997]);
            assert_eq!(precise.trace_q24().collect::<Vec<_>>(), vec![0]);
        }
    }
    // Independent Python direct-numerator recursion; never project between steps.
    assert_eq!(precise.trace_q61(), &[218628063403]);
    assert_eq!(precise.trace_q24().collect::<Vec<_>>(), vec![1]);
}

#[test]
fn versioned_full_i128_checkpoint_matches_independent_canonical_bytes() {
    // Python hashlib over the stated BE schema, including 16-byte signed states.
    let config = config();
    assert_eq!(
        checked(config.digest()).to_string(),
        "009938c4b4347722e5ea5a331613ec777bd890a3d4caf8fa60f6533a8d107a4c"
    );
    let mut input = tick();
    let initial = checked(config.step(&input, /*previous*/ None)).0;
    assert_eq!(
        initial.digest().to_string(),
        "e95e52bc7491fb97cbc6b4a455c9e642c65d1af9062e3f7eb94df5ae7ea5a164"
    );
    input.sequence = 2;
    input.monotonic_micros = 2;
    input.drive_q24[0] = Q;
    let next = checked(config.step(&input, Some(&initial))).0;
    assert_eq!(
        next.digest().to_string(),
        "6992058a4bd27fafc2aade21c8b64ac8afde9af0179ca5965a6bcd3c534031c6"
    );
    assert_eq!(next.bounded_encoded_bytes(), 264);
    input.drive_q24[0] = -Q;
    let negative = checked(config.step(&input, Some(&initial))).0;
    assert_eq!(negative.trace_q61(), &[-26_687_997]);
    assert_eq!(
        negative.digest().to_string(),
        "b58b0e64fae13d0675110d82d9f749ef24abb5508dc4f3f09e97b20bfd295513"
    );
    let legacy = TemporalTraceConfigV1 {
        model_digest: config.model_digest,
        normalization_digest: config.normalization_digest,
        generation: config.generation,
        width: config.width,
        time_constant_micros: config.time_constant_micros,
    };
    assert_ne!(checked(config.digest()), checked(legacy.digest()));
}
