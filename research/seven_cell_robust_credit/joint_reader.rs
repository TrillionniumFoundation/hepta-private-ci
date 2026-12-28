//! Stand-alone comparison of the six feature gates with the locked HIA archive.
use codex_utils_hia_native as native;
use native::{NativeAbiError, NativeBuffer};
use std::io::{self, Read};

fn num(input: &mut impl Read) -> usize {
    let mut word = [0u8; 4];
    input.read_exact(&mut word).unwrap();
    u32::from_le_bytes(word) as usize
}

fn frame(input: &mut impl Read) -> Vec<u8> {
    let n = num(input);
    assert!(n <= 1_048_576);
    let mut bytes = vec![0_u8; n];
    input.read_exact(&mut bytes).unwrap();
    bytes
}

fn array(bytes: &[u8]) -> Vec<i64> {
    assert!(bytes.len().is_multiple_of(8));
    bytes
        .chunks_exact(8)
        .map(|w| i64::from_le_bytes(w.try_into().unwrap()))
        .collect()
}

fn unpack(values: Vec<i64>) -> Vec<u8> {
    values.into_iter().flat_map(i64::to_le_bytes).collect()
}

fn main() {
    let mut input = io::stdin().lock();
    let mut counts = [0_usize; 8];
    loop {
        let tag = num(&mut input);
        if tag == 8 {
            break;
        }
        let source = frame(&mut input);
        let mut out = frame(&mut input);
        let mut work = frame(&mut input);
        let size = match tag {
            0..=2 => {
                let mut dst = array(&out);
                let size = match tag {
                    0 => {
                        assert!(work.len().is_multiple_of(2));
                        let mut x: Vec<i16> = work
                            .chunks_exact(2)
                            .map(|v| i16::from_le_bytes(v.try_into().unwrap()))
                            .collect();
                        let n = native::memory_cell_q12_dot(&source, &mut dst, &mut x);
                        work = x.into_iter().flat_map(i16::to_le_bytes).collect();
                        n
                    }
                    1 => {
                        assert!(work.is_empty());
                        native::memory_cell_q12_clip(&source, &mut dst)
                    }
                    _ => {
                        let mut h = array(&work);
                        let n = native::memory_cell_q12_logits(&source, &mut dst, &mut h);
                        work = unpack(h);
                        n
                    }
                };
                out = unpack(dst);
                size
            }
            3 => native::neuron_plasticity(&source, &mut out, &mut work),
            4 => native::neuron_temporal_credit(&source, &mut out, &mut work),
            5 => native::neuron_calibration(&source, &mut out, &mut work),
            6 => native::ndu_recursive(&source, &mut out, &mut work),
            7 => native::intuition_calibrated(&source, &mut out, &mut work),
            _ => panic!("unexpected opcode"),
        };
        assert_eq!(size.unwrap() as usize, out.len());
        assert!(out == frame(&mut input));
        assert!(work == frame(&mut input));
        counts[tag] += 1;
    }
    assert_eq!(input.read(&mut [0]).unwrap(), 0);
    let mut big = vec![0; 1_048_577];
    for buffer in [
        NativeBuffer::Source,
        NativeBuffer::Output,
        NativeBuffer::Workspace,
    ] {
        let got = match buffer {
            NativeBuffer::Source => native::neuron_calibration(&big, &mut [], &mut []),
            NativeBuffer::Output => native::neuron_calibration(&[], &mut big, &mut []),
            NativeBuffer::Workspace => native::neuron_calibration(&[], &mut [], &mut big),
        };
        assert_eq!(
            got,
            Err(NativeAbiError::BufferTooLarge {
                buffer,
                actual: big.len(),
            })
        );
    }
    println!("{counts:?}");
}
