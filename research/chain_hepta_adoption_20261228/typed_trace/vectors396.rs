//! Independent frozen Python wires previously read by a Node.js process.
//! The reference table and expected digest are outside each encoded sidecar.
use crate::rate_reader::read_config;
use codex_hepta_types::Digest32;

#[test]
fn python_wires_restore_every_coordinate() {
    let mut data: &[u8] = include_bytes!("vectors396.bin");
    let mut n = 0;
    let mut coordinates = 0;
    let mut modes = [0_usize; 6];
    while !data.is_empty() {
        let len = usize::from(u16::from_be_bytes([data[0], data[1]]));
        let width = usize::from(u16::from_be_bytes([data[2], data[3]]));
        let mut expected = [0_u8; 32];
        expected.copy_from_slice(&data[4..36]);
        let pin = Digest32::from_array(expected);
        let wire = &data[36..36 + len];
        let original = &data[36 + len..36 + len + 16 * width];
        data = &data[36 + len + 16 * width..];
        let Ok(restored) = read_config(wire, pin) else {
            panic!("valid Python file {n} did not decode")
        };
        assert_eq!(restored.rates_q102.len(), width);
        assert_eq!(restored.model_digest, Digest32::of_bytes(b"head"));
        assert_eq!(restored.normalization_digest, Digest32::of_bytes(b"normalizer"));
        assert_eq!(restored.weights_digest, Digest32::of_bytes(b"weights"));
        assert_eq!(restored.generation.get(), 1);
        assert_eq!(restored.digest().ok(), Some(pin));
        for (word, bytes) in restored.rates_q102.iter().zip(original.chunks_exact(16)) {
            assert_eq!(word.to_be_bytes().as_slice(), bytes);
        }
        modes[usize::from(wire[4])] += 1;
        coordinates += width;
        n += 1;
    }
    assert_eq!((n, coordinates), (128, 15_838));
    assert_eq!(modes, [25, 3, 25, 25, 25, 25]);
}
