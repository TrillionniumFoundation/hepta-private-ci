#![forbid(unsafe_code)]
mod local_attempt;
mod local_attempt_codec;

use local_attempt::*;
use local_attempt_codec::{decode, encode};

fn fixture(phase: u8) -> LocalAttemptIntentV1 {
    let subject = match phase {
        0 => Subject::Decision { operation: [4; 32], snapshot: [5; 32] },
        1 => Subject::CommitValidation { proposed_record: [4; 32], snapshot: [5; 32] },
        2 => Subject::ColdRecovery { episode: [4; 32], source_record: [5; 32] },
        3 => Subject::Candidate { original_action: [4; 32], complete_prefix: [5; 32], candidate: [6; 32] },
        _ => panic!("invalid fixture phase"),
    };
    LocalAttemptIntentV1 { scope: [1; 32], owner_epoch: [2; 32], intent_id: [3; 32], subject,
        request: [7; 32], artifact: [8; 32], numeric_profile: [9; 32],
        accounting_manifest: [10; 32], reservation: [11; 32], clock_domain: [12; 32] }
}

fn main() {
    let arguments: Vec<_> = std::env::args_os().collect();
    assert_eq!(arguments.len(), 2, "supply the pinned WIRE_VECTORS.tsv path");
    let text = std::fs::read_to_string(&arguments[1]).expect("read original wire vectors");
    let mut valid = 0;
    let mut invalid = 0;
    for line in text.lines() {
        let columns: Vec<_> = line.split('\t').collect();
        assert_eq!(columns.len(), 5);
        assert_eq!(columns[4].len() % 2, 0);
        let raw: Vec<u8> = columns[4].as_bytes().chunks_exact(2).map(|pair| {
            let a = (pair[0] as char).to_digit(16).expect("hex high digit");
            let b = (pair[1] as char).to_digit(16).expect("hex low digit");
            ((a << 4) | b) as u8
        }).collect();
        if columns[0] == "E" {
            let expected = match columns[2] {
                "InvalidRecord" => Error::InvalidRecord,
                "MissingIdentity" => Error::MissingIdentity,
                _ => panic!("unsupported fixture error"),
            };
            assert_eq!(decode(&raw), Err(expected));
            invalid += 1;
            continue;
        }
        let intent = fixture(columns[1].parse().expect("phase"));
        let expected = match columns[0] {
            "I" => Record::Intent(intent),
            "O" => {
                let outcome = match columns[2] {
                    "0" => Outcome::Returned,
                    "1" => Outcome::Rejected,
                    "2" => Outcome::Unresolved,
                    _ => panic!("unsupported fixture outcome"),
                };
                let values: Vec<_> = columns[3].split(',').map(|text| {
                    if text == "?" { Measurement::Unknown }
                    else { Measurement::Measured(text.parse::<u128>().expect("full-width measurement")) }
                }).collect();
                let usage: [Measurement; 6] = values.try_into().expect("six measurements");
                Record::Observation(LocalAttemptObservationV1 { intent, outcome, evidence: [13; 32], usage })
            }
            _ => panic!("unsupported fixture record"),
        };
        assert_eq!(decode(&raw), Ok(expected.clone()));
        assert_eq!(encode(&expected).unwrap(), raw);
        valid += 1;
    }
    let records = valid + invalid;
    println!("{{\"status\":\"passed\",\"records\":{records},\"valid\":{valid},\"invalid\":{invalid}}}");
}
