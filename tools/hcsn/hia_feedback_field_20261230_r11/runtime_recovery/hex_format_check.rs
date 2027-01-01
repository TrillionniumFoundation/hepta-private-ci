// Exhaustive standard-library formatting check; no hashing or observer calls.
fn main() {
    let alphabet = b"0123456789abcdef";
    let bytes: Vec<u8> = (0..=255).collect();
    let actual: String = bytes.iter().map(|b| format!("{b:02x}")).collect();
    let mut reference = String::new();
    for byte in &bytes {
        reference.push(alphabet[(byte >> 4) as usize] as char);
        reference.push(alphabet[(byte & 15) as usize] as char);
    }
    assert_eq!(actual, reference);
    assert_eq!(actual.len(), 512);
    for (byte, encoded) in bytes.iter().zip(actual.as_bytes().chunks_exact(2)) {
        let text = std::str::from_utf8(encoded).unwrap();
        assert_eq!(u8::from_str_radix(text, 16).unwrap(), *byte);
    }
    let zeroes: [u8; 32] = [0; 32];
    let ff: [u8; 32] = [255; 32];
    assert_eq!(zeroes.iter().map(|b| format!("{b:02x}")).collect::<String>(), "0".repeat(64));
    assert_eq!(ff.iter().map(|b| format!("{b:02x}")).collect::<String>(), "f".repeat(64));
    println!("all_256_byte_encodings_and_two_32_byte_edge_cases_passed");
}
