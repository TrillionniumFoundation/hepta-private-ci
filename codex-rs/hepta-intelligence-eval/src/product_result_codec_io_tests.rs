//! Primitive wire checks; these values make no evaluation or authority claim.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn fixed_values_preserve_signed_raw_bits() -> Result<(), ResultCodecErrorV1> {
    let raw_values = [i64::MIN, -1, i64::MAX];
    let mut writer = Writer::reserve(/*length*/ 24)?;
    for raw in raw_values {
        writer.fixed(FixedQ32::from_raw(raw))?;
    }
    let bytes = writer.finish()?;
    let mut reader = Reader::new(&bytes, /*maximum*/ 24)?;
    for raw in raw_values {
        assert_eq!(reader.fixed()?.raw(), raw);
    }
    reader.finish()
}

#[test]
fn ids_keep_order_and_repetitions() -> Result<(), ResultCodecErrorV1> {
    let values = ["z", "a", "z"]
        .into_iter()
        .map(|value| match StableId::new(value) {
            Ok(id) => id,
            Err(error) => panic!("test ID: {error}"),
        })
        .collect::<Vec<_>>();
    let mut measured = Writer::measure(/*limit*/ 17);
    measured.rows(&values, /*maximum*/ 3, Writer::id)?;
    let mut writer = Writer::reserve(measured.len())?;
    writer.rows(&values, /*maximum*/ 3, Writer::id)?;
    let bytes = writer.finish()?;
    let mut reader = Reader::new(&bytes, bytes.len())?;
    assert_eq!(
        reader.rows(/*maximum*/ 3, /*minimum_bytes*/ 3, Reader::id)?,
        values,
    );
    reader.finish()
}

#[test]
fn row_count_is_bounded_before_any_element_read() -> Result<(), ResultCodecErrorV1> {
    let mut bytes = 2_u64.to_be_bytes().to_vec();
    bytes.extend_from_slice(&[0, 1, b'a']);
    let mut reader = Reader::new(&bytes, bytes.len())?;
    let mut called = false;
    let rows = reader.rows(/*maximum*/ 2, /*minimum_bytes*/ 3, |reader| {
        called = true;
        reader.id()
    });
    assert_eq!(rows, Err(ResultCodecErrorV1::Encoding));
    assert!(!called);

    let bytes = u64::MAX.to_be_bytes();
    let mut reader = Reader::new(&bytes, bytes.len())?;
    let rows = reader.rows(usize::MAX, /*minimum_bytes*/ 3, |reader| {
        called = true;
        reader.id()
    });
    // A narrower usize rejects conversion; a 64-bit usize rejects missing data.
    assert!(matches!(
        rows,
        Err(ResultCodecErrorV1::Capacity | ResultCodecErrorV1::Encoding)
    ));
    assert!(!called);
    Ok(())
}

#[test]
fn authority_is_strict_zero_and_ids_are_bounded() -> Result<(), ResultCodecErrorV1> {
    for value in [1, 2, 255] {
        let bytes = [value];
        let mut reader = Reader::new(&bytes, bytes.len())?;
        assert_eq!(reader.authority(), Err(ResultCodecErrorV1::Encoding));
    }
    let zero = [0];
    let mut reader = Reader::new(&zero, zero.len())?;
    assert_eq!(reader.authority()?, AuthorityPosture::DENY_ALL);
    reader.finish()?;
    for bytes in [&[0, 0][..], &[0, 129][..], &[0, 1, 255][..]] {
        let mut reader = Reader::new(bytes, bytes.len())?;
        assert_eq!(reader.id(), Err(ResultCodecErrorV1::Encoding));
    }
    Ok(())
}
