use super::BoundedBytes;
use pretty_assertions::assert_eq;
use std::io::Write;

#[test]
fn byte_admission_preserves_the_prior_buffer_on_rejection() -> std::io::Result<()> {
    let mut output = BoundedBytes::new(/*limit*/ 9);
    output.write_all(b"ordinary")?;
    assert!(output.write_all(b"xx").is_err());
    assert_eq!(output.bytes, b"ordinary");
    assert_eq!(output.bytes.capacity(), 9);
    assert!(output.overflowed);
    Ok(())
}
