//! Integer parity for the existing Rust arithmetic. No HIA modules are linked.
use super::integrate_q61;

#[test]
fn distinct_integer_references() {
    let bytes: &[u8] = include_bytes!("states400.bin");
    assert_eq!(bytes.len(), 3887 * 64);
    for row in bytes.chunks_exact(64) {
        let mut buf = [0_u8; 16];
        buf.copy_from_slice(&row[..16]);
        let old = i128::from_be_bytes(buf);
        let mut s = [0_u8; 8];
        s.copy_from_slice(&row[16..24]);
        let drive = i128::from(i64::from_be_bytes(s)) << 37;
        s.copy_from_slice(&row[24..32]);
        let tau = i128::from(u64::from_be_bytes(s));
        s.copy_from_slice(&row[32..40]);
        let dt = i128::from(u64::from_be_bytes(s));
        let actual = integrate_q61(old, drive, tau, dt);
        assert_eq!(actual.to_be_bytes().as_slice(), &row[40..56]);
        let visible = (actual / (1_i128 << 37)) as i64;
        assert_eq!(visible.to_be_bytes().as_slice(), &row[56..64]);
    }
}
