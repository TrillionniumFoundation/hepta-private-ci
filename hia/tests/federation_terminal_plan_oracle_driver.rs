use std::io::Read;
use std::io::Write;
use std::io::{self};

// ORIGINAL_ENUM_DECLARATIONS

struct Query {
    generation_vector_digest: [u8; 32],
    maximum_results: u32,
    deadline_unix_ms: u64,
}
struct Lease {
    expires_unix_ms: u64,
}
struct Response {
    generation_vector_digest: [u8; 32],
    items: Vec<u64>,
    completeness: FederatedCompletenessV2,
    expires_unix_ms: u64,
}
struct Observation {
    state: FederationAuthorityStateV2,
    authority_expires_unix_ms: u64,
}

fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index * 8..(index + 1) * 8].try_into().unwrap())
}

fn original(raw: &[u8]) -> Vec<u8> {
    assert_eq!(raw.len(), 144);
    let query = Query {
        generation_vector_digest: raw[80..112].try_into().unwrap(),
        maximum_results: u32::try_from(word(raw, 2)).unwrap(),
        deadline_unix_ms: word(raw, 5),
    };
    let lease = Lease {
        expires_unix_ms: word(raw, 6),
    };
    let response = Response {
        generation_vector_digest: raw[112..144].try_into().unwrap(),
        items: (0..word(raw, 3)).collect(),
        completeness: match word(raw, 4) {
            0 => FederatedCompletenessV2::Complete,
            1 => FederatedCompletenessV2::Partial,
            2 => FederatedCompletenessV2::Empty,
            _ => panic!("oracle only accepts already admitted observations"),
        },
        expires_unix_ms: word(raw, 7),
    };
    let authority_observation = Observation {
        state: match word(raw, 1) {
            0 => FederationAuthorityStateV2::Current,
            1 => FederationAuthorityStateV2::Revoked,
            2 => FederationAuthorityStateV2::StaleGeneration,
            _ => panic!("invalid authority enum"),
        },
        authority_expires_unix_ms: word(raw, 8),
    };
    let (items, truncated_items, completeness, validity, expires_unix_ms) =
        original_terminal_expression!();
    let mut output = Vec::with_capacity(208);
    for value in [
        1,
        u64::try_from(items.len()).unwrap(),
        u64::try_from(truncated_items).unwrap(),
        u64::from(completeness_code(completeness)),
        u64::from(validity_code(validity)),
        expires_unix_ms,
        0,
        0,
    ] {
        output.extend_from_slice(&value.to_le_bytes());
    }
    output.extend_from_slice(raw);
    assert_eq!(output.len(), 208);
    output
}

fn main() {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 144, 0);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for raw in input.chunks_exact(144) {
        out.write_all(&original(raw)).unwrap();
    }
    out.flush().unwrap();
}
