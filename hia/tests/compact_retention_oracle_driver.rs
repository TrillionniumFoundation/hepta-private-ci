use std::collections::BTreeSet;
use std::io::Read;
use std::io::Write;
use std::io::{self};

struct Record {
    record_id: usize,
}
struct Input {
    record: Record,
    encoded_bytes: u64,
    token_count: u64,
}
struct Policy {
    maximum_retained_records: u32,
    maximum_retained_bytes: u64,
    maximum_retained_tokens: u64,
}
#[derive(Debug)]
enum QualifiedCompactionError {
    Arithmetic,
    ProtectedReferencesExceedCapacity,
}

// ORIGINAL_CHECKED_ADD

fn original(
    live_heads: Vec<Input>,
    policy: &Policy,
    protected: &BTreeSet<usize>,
) -> Result<(Vec<Input>, Vec<Input>, u64, u64, u64, u64), QualifiedCompactionError> {
    Ok(// ORIGINAL_LOOP_EXPRESSION
    )
}

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(bytes[index * 8..index * 8 + 8].try_into().unwrap())
}

fn main() {
    assert_eq!(usize::BITS, 64);
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut offset = 0;
    while offset < input.len() {
        let length = usize::try_from(word(&input[offset..], 0)).unwrap();
        offset += 8;
        let frame = &input[offset..offset + length];
        offset += length;
        let count = usize::try_from(word(frame, 1)).unwrap();
        assert_eq!(frame.len(), 64 + count * 32);
        assert_eq!(word(frame, 0), 1);
        assert!(count <= 65_536);
        assert!((5..8).all(|index| word(frame, index) == 0));
        let policy = Policy {
            maximum_retained_records: word(frame, 2).try_into().unwrap(),
            maximum_retained_bytes: word(frame, 3),
            maximum_retained_tokens: word(frame, 4),
        };
        let mut protected = BTreeSet::new();
        let rows = frame[64..]
            .chunks_exact(32)
            .enumerate()
            .map(|(index, row)| {
                assert!(word(row, 2) <= 1);
                assert_eq!(word(row, 3), 0);
                if word(row, 2) == 1 {
                    protected.insert(index);
                }
                Input {
                    record: Record { record_id: index },
                    encoded_bytes: word(row, 0),
                    token_count: word(row, 1),
                }
            })
            .collect();
        let mut header = [1, 0, count as u64, 0, 0, 0, 0, 0];
        let mut dispositions = vec![0_u64; count];
        match original(rows, &policy, &protected) {
            Ok((retained, _omitted, bytes, tokens, source_bytes, source_tokens)) => {
                header[3..].copy_from_slice(&[
                    retained.len() as u64,
                    bytes,
                    tokens,
                    source_bytes,
                    source_tokens,
                ]);
                for row in retained {
                    dispositions[row.record.record_id] = 1;
                }
            }
            Err(QualifiedCompactionError::Arithmetic) => header[1] = 1,
            Err(QualifiedCompactionError::ProtectedReferencesExceedCapacity) => header[1] = 2,
        }
        output
            .write_all(&(128_u64 + 8 * count as u64).to_le_bytes())
            .unwrap();
        for value in header {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
        output.write_all(&frame[..64]).unwrap();
        for value in dispositions {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    assert_eq!(offset, input.len());
}
