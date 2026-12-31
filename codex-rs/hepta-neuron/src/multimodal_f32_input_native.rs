use super::ModalityF32InputV1;
use super::MultimodalF32Error;
use crate::F32Q24InputError;

const HEADER_BYTES: usize = 40;
const Q24_LIMIT: i64 = 8 << 24;

pub(super) fn convert(input: &ModalityF32InputV1<'_>) -> Result<Vec<i64>, MultimodalF32Error> {
    let count = input.values_f32le.len() / 4;
    let mut source = Vec::with_capacity(16 + input.values_f32le.len());
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(count as u64).to_le_bytes());
    source.extend_from_slice(input.values_f32le);
    let mut output = vec![0xA5; HEADER_BYTES + count * 8];
    let written = codex_utils_hia_native::neuron_f32le_q24(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("native F32LE/Q24 conversion failed: {error:?}"))
        as usize;
    assert_eq!(read_word(&output, /*at*/ 0), 1, "native F32LE/Q24 schema");
    assert_eq!(
        read_word(&output, /*at*/ 8),
        count as u64,
        "native F32LE/Q24 count"
    );
    let status = read_word(&output, /*at*/ 16);
    let coordinate_word = read_word(&output, /*at*/ 24);
    let bits_word = read_word(&output, /*at*/ 32);
    match status {
        0 => {
            assert_eq!(written, output.len(), "native F32LE/Q24 success extent");
            assert_eq!(coordinate_word, 0, "native F32LE/Q24 success coordinate");
            assert_eq!(bits_word, 0, "native F32LE/Q24 success bits");
            Ok(output[HEADER_BYTES..]
                .chunks_exact(8)
                .map(|chunk| {
                    let value = i64::from_le_bytes([
                        chunk[0], chunk[1], chunk[2], chunk[3], chunk[4], chunk[5], chunk[6],
                        chunk[7],
                    ]);
                    assert!(
                        (-Q24_LIMIT..=Q24_LIMIT).contains(&value),
                        "native F32LE/Q24 value extent"
                    );
                    value
                })
                .collect())
        }
        1 | 2 => {
            assert_eq!(written, HEADER_BYTES, "native F32LE/Q24 error extent");
            assert!(
                output[HEADER_BYTES..].iter().all(|byte| *byte == 0xA5),
                "native F32LE/Q24 partial error output"
            );
            let coordinate = usize::try_from(coordinate_word)
                .unwrap_or_else(|_| panic!("native F32LE/Q24 error coordinate extent"));
            assert!(coordinate < count, "native F32LE/Q24 error coordinate");
            let word = u32::try_from(bits_word)
                .unwrap_or_else(|_| panic!("native F32LE/Q24 error bits extent"));
            let at = coordinate * 4;
            assert_eq!(
                &input.values_f32le[at..at + 4],
                word.to_le_bytes().as_slice(),
                "native F32LE/Q24 error bits echo"
            );
            let cause = if status == 1 {
                F32Q24InputError::NonFinite
            } else {
                F32Q24InputError::OutOfRange
            };
            Err(MultimodalF32Error::Word {
                modality: input.modality_id.to_string(),
                coordinate,
                word,
                cause,
            })
        }
        _ => panic!("native F32LE/Q24 invalid semantic status"),
    }
}

fn read_word(output: &[u8], at: usize) -> u64 {
    u64::from_le_bytes([
        output[at],
        output[at + 1],
        output[at + 2],
        output[at + 3],
        output[at + 4],
        output[at + 5],
        output[at + 6],
        output[at + 7],
    ])
}
