use anyhow::Context;
use anyhow::Result;
use anyhow::anyhow;
use chrono::DateTime;
use chrono::Utc;
use std::io::Write;
use std::time::Duration;

#[cfg(feature = "hia-native")]
#[path = "../external_clock.rs"]
mod hia_external_clock;

// The controller extracts both actual calculation fragments and the complete
// original one-field response type. No clock or asynchronous behavior is mocked.
// The surrounding unchanged async methods are covered by the original owners.
include!(env!("CODEX_EXTERNAL_CLOCK_METHODS"));

fn append_text(output: &mut Vec<u8>, value: &str) {
    output.extend_from_slice(&u32::try_from(value.len()).unwrap().to_le_bytes());
    output.extend_from_slice(value.as_bytes());
}

fn observe(value: &Result<DateTime<Utc>>) -> Vec<u8> {
    let mut output = Vec::new();
    match value {
        Ok(value) => {
            output.push(1);
            output.extend_from_slice(&value.timestamp().to_le_bytes());
            output.extend_from_slice(&value.timestamp_subsec_nanos().to_le_bytes());
        }
        Err(error) => {
            output.push(0);
            output.push(u8::from(
                error.downcast_ref::<chrono::OutOfRangeError>().is_some(),
            ));
            output.push(u8::from(error.root_cause().is::<chrono::OutOfRangeError>()));
            append_text(&mut output, &error.to_string());
            append_text(&mut output, &format!("{error:#}"));
            append_text(&mut output, &format!("{error:?}"));
            output.extend_from_slice(&u32::try_from(error.chain().count()).unwrap().to_le_bytes());
            for cause in error.chain() {
                append_text(&mut output, &cause.to_string());
            }
        }
    }
    output
}

fn pair(trace: &mut impl Write, original: &Result<DateTime<Utc>>, current: &Result<DateTime<Utc>>) {
    let left = observe(original);
    let right = observe(current);
    assert_eq!(right, left, "complete value/error observations differ");
    for value in [&left, &right] {
        trace
            .write_all(&u32::try_from(value.len()).unwrap().to_le_bytes())
            .unwrap();
        trace.write_all(value).unwrap();
    }
}

fn main() {
    let input = std::fs::read(std::env::args_os().nth(1).unwrap()).unwrap();
    assert_eq!(input.len() % 40, 0);
    let mut trace = std::io::BufWriter::new(std::io::stdout().lock());
    trace
        .write_all(b"CODEX_EXTERNAL_CLOCK_OBSERVATIONS_V1\0")
        .unwrap();
    let mut deadlines = 0_u64;
    let mut duration_errors = 0_u64;
    let mut date_errors = 0_u64;
    let mut responses = 0_u64;
    let mut response_errors = 0_u64;
    let mut outside_typed_domain = 0_u64;
    for (index, frame) in input.chunks_exact(40).enumerate() {
        let [kind, seconds, nanos, duration_seconds, duration_nanos]: [u64; 5] =
            std::array::from_fn(|word| {
                u64::from_le_bytes(frame[word * 8..(word + 1) * 8].try_into().unwrap())
            });
        assert!(kind <= 3);
        trace.write_all(frame).unwrap();
        let original = original::response(CurrentTimeReadResponse {
            current_time_at: seconds as i64,
        });
        let current = current::response(CurrentTimeReadResponse {
            current_time_at: seconds as i64,
        });
        pair(&mut trace, &original, &current);
        responses += 1;
        response_errors += u64::from(original.is_err());
        let started_at = u32::try_from(nanos)
            .ok()
            .and_then(|fraction| DateTime::<Utc>::from_timestamp(seconds as i64, fraction));
        if let Some(started_at) = started_at
            && duration_nanos < 1_000_000_000
        {
            trace.write_all(&[1]).unwrap();
            let duration = Duration::new(duration_seconds, u32::try_from(duration_nanos).unwrap());
            let original = original::deadline(started_at, duration);
            let current = current::deadline(started_at, duration);
            pair(&mut trace, &original, &current);
            deadlines += 1;
            if let Err(error) = original {
                match error.to_string().as_str() {
                    "external sleep duration is outside the supported range" => {
                        assert!(error.downcast_ref::<chrono::OutOfRangeError>().is_some());
                        assert!(error.root_cause().is::<chrono::OutOfRangeError>());
                        assert_eq!(error.chain().count(), 2);
                        duration_errors += 1;
                    }
                    "external sleep deadline is outside the supported range" => {
                        assert!(error.downcast_ref::<chrono::OutOfRangeError>().is_none());
                        assert_eq!(error.chain().count(), 1);
                        date_errors += 1;
                    }
                    other => panic!("unexpected actual deadline error at input {index}: {other}"),
                }
            }
        } else {
            trace.write_all(&[0]).unwrap();
            outside_typed_domain += 1;
        }
    }
    trace.flush().unwrap();
    assert_eq!(deadlines + outside_typed_domain, responses);
    assert!(duration_errors > 0 && date_errors > 0 && response_errors > 0);
    eprintln!(
        "EXTERNAL_CLOCK_REPORT={{\"input_cases\":{},\"deadlines\":{deadlines},\"duration_errors\":{duration_errors},\"date_errors\":{date_errors},\"responses\":{responses},\"response_errors\":{response_errors},\"outside_typed_domain\":{outside_typed_domain},\"native_enabled\":{}}}",
        input.len() / 40,
        cfg!(feature = "hia-native")
    );
}
