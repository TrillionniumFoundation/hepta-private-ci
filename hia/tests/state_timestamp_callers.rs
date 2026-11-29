use chrono::DateTime;
use chrono::Utc;
use std::fs::File;
use std::io::BufReader;
use std::io::BufWriter;
use std::io::Read;
use std::io::Write;

#[cfg(feature = "hia-native")]
#[path = "../datetime_timestamp.rs"]
mod hia_datetime_timestamp;

include!(env!("CODEX_STATE_TIMESTAMP_METHODS"));

fn observe(value: anyhow::Result<DateTime<Utc>>) -> Vec<u8> {
    let mut output = Vec::new();
    match value {
        Ok(value) => {
            output.push(1);
            output.extend_from_slice(&value.timestamp().to_le_bytes());
            output.extend_from_slice(&value.timestamp_subsec_nanos().to_le_bytes());
            output.extend_from_slice(&value.timestamp_millis().to_le_bytes());
        }
        Err(error) => {
            output.push(0);
            output.extend_from_slice(error.to_string().as_bytes());
        }
    }
    output
}

fn pair(output: &mut impl Write, original: &[u8], current: &[u8]) {
    assert_eq!(original, current, "actual state timestamp caller differs");
    for value in [original, current] {
        output
            .write_all(&u32::try_from(value.len()).unwrap().to_le_bytes())
            .unwrap();
        output.write_all(value).unwrap();
    }
}

fn main() {
    let path = std::env::args_os()
        .nth(1)
        .expect("complete input corpus path");
    assert!(std::env::args_os().nth(2).is_none(), "unexpected argument");
    let file = File::open(path).unwrap();
    let bytes = file.metadata().unwrap().len();
    assert_eq!(bytes % 24, 0, "truncated input frame");
    let cases = bytes / 24;
    let mut input = BufReader::new(file);
    let mut output = BufWriter::new(std::io::stdout().lock());
    output
        .write_all(b"codex.hia.state-timestamp-callers.v1\0")
        .unwrap();
    let mut typed_valid = 0_u64;
    let mut outside_typed_domain = 0_u64;
    let mut seconds_valid = 0_u64;
    let mut milliseconds_valid = 0_u64;
    for _ in 0..cases {
        let mut frame = [0_u8; 24];
        input.read_exact(&mut frame).unwrap();
        let words: [u64; 3] = std::array::from_fn(|index| {
            let mut bytes = [0_u8; 8];
            bytes.copy_from_slice(&frame[index * 8..(index + 1) * 8]);
            u64::from_le_bytes(bytes)
        });
        assert!(words[0] <= 4, "input operation differs");
        let argument = words[1] as i64;
        output.write_all(&frame).unwrap();

        let before = observe(original::epoch_seconds_to_datetime(argument));
        let after = observe(current::epoch_seconds_to_datetime(argument));
        seconds_valid += u64::from(before[0] == 1);
        pair(&mut output, &before, &after);
        let before = observe(original::epoch_millis_to_datetime(argument));
        let after = observe(current::epoch_millis_to_datetime(argument));
        milliseconds_valid += u64::from(before[0] == 1);
        pair(&mut output, &before, &after);

        let date = if words[0] == 0 {
            u32::try_from(words[2])
                .ok()
                .and_then(|nanos| DateTime::<Utc>::from_timestamp(argument, nanos))
        } else {
            None
        };
        match date {
            Some(date) => {
                typed_valid += 1;
                let before = original::datetime_to_epoch_millis(date).to_le_bytes();
                let after = current::datetime_to_epoch_millis(date).to_le_bytes();
                output.write_all(&[1]).unwrap();
                pair(&mut output, &before, &after);
            }
            None => {
                outside_typed_domain += 1;
                output.write_all(&[0]).unwrap();
            }
        }
    }
    assert_eq!(input.read(&mut [0_u8; 1]).unwrap(), 0);
    output.flush().unwrap();
    eprintln!(
        "STATE_TIMESTAMP_REPORT={{\"input_cases\":{cases},\"typed_valid\":{typed_valid},\"outside_typed_domain\":{outside_typed_domain},\"seconds_valid\":{seconds_valid},\"milliseconds_valid\":{milliseconds_valid},\"native_enabled\":{}}}",
        cfg!(feature = "hia-native")
    );
}
