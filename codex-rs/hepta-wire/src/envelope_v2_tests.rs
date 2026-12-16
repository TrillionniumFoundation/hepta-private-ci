use super::*;

fn id(value: &str) -> Result<StableId, Box<dyn Error>> {
    Ok(StableId::new(value)?)
}

#[test]
fn v2_round_trip_and_frozen_bytes_are_exact() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("s")?,
        id("p")?,
        Generation::new(/*value*/ 1)?,
        vec![1, 2, 3],
    )?;
    let golden: [u8; 59] = [
        0x48, 0x50, 0x54, 0x41, 0x00, 0x02, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x01, 0x24, 0xc2, 0x25, 0xcf, 0x24, 0x2f, 0xbe, 0xf3, 0xf1, 0x42, 0x8a, 0xf4,
        0x82, 0x70, 0x91, 0x79, 0x3d, 0x13, 0xc0, 0x51, 0xc4, 0xf0, 0x19, 0x79, 0xa4, 0x76, 0x33,
        0xf0, 0x72, 0x9f, 0x1d, 0x5e, 0x00, 0x00, 0x00, 0x03, b's', b'p', 0x01, 0x02, 0x03,
    ];
    assert_eq!(envelope.encode(), golden);
    assert_eq!(WireEnvelopeV2::decode(&golden)?, envelope);
    Ok(())
}

#[test]
fn metadata_mutation_is_bound_by_v2_digest() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("schema.a")?,
        id("producer.a")?,
        Generation::new(/*value*/ 7)?,
        b"payload".to_vec(),
    )?;
    let encoded = envelope.encode();

    let mut schema_changed = encoded.clone();
    schema_changed[54 + "schema.".len()] = b'b';
    assert!(matches!(
        WireEnvelopeV2::decode(&schema_changed),
        Err(WireV2Error::DigestMismatch { .. })
    ));

    let producer_offset = 54 + "schema.a".len();
    let mut producer_changed = encoded.clone();
    producer_changed[producer_offset + "producer.".len()] = b'b';
    assert!(matches!(
        WireEnvelopeV2::decode(&producer_changed),
        Err(WireV2Error::DigestMismatch { .. })
    ));

    let mut generation_changed = encoded;
    generation_changed[17] ^= 1;
    assert!(matches!(
        WireEnvelopeV2::decode(&generation_changed),
        Err(WireV2Error::DigestMismatch { .. })
    ));
    Ok(())
}

#[test]
fn v2_digest_is_not_only_a_payload_digest() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("hepta.test.v2")?,
        id("platform.wire")?,
        Generation::new(/*value*/ 2)?,
        b"same-payload".to_vec(),
    )?;
    assert_ne!(
        envelope.frame_digest(),
        Digest32::of_bytes(envelope.payload())
    );
    Ok(())
}

#[test]
fn every_v2_truncation_rejects() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("hepta.test.v2")?,
        id("platform.wire")?,
        Generation::new(u64::MAX)?,
        b"bounded".to_vec(),
    )?;
    let encoded = envelope.encode();
    for length in 0..encoded.len() {
        assert!(WireEnvelopeV2::decode(&encoded[..length]).is_err());
    }
    assert_eq!(WireEnvelopeV2::decode(&encoded)?, envelope);
    Ok(())
}

#[test]
fn maximum_v2_frame_retains_full_payload_and_metadata() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id(&"s".repeat(MAX_ID_BYTES))?,
        id(&"p".repeat(MAX_ID_BYTES))?,
        Generation::new(u64::MAX)?,
        vec![b'x'; MAX_WIRE_PAYLOAD_BYTES],
    )?;
    let encoded = envelope.encode();
    assert!(encoded.len() > MAX_WIRE_PAYLOAD_BYTES);
    assert_eq!(WireEnvelopeV2::decode(&encoded)?, envelope);
    Ok(())
}

#[test]
fn v2_header_error_order_precedes_identity_and_digest_checks() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("s")?,
        id("p")?,
        Generation::new(/*value*/ 1)?,
        vec![0xaa],
    )?;
    let mut encoded = envelope.encode();
    encoded[0] = 0;
    encoded[4..6].copy_from_slice(&3_u16.to_be_bytes());
    encoded[6..10].fill(/*value*/ 0);
    encoded[10..18].fill(/*value*/ 0);
    encoded[50..54].fill(/*value*/ 0);
    encoded.push(/*value*/ 0xff);
    assert_eq!(
        WireEnvelopeV2::decode(&encoded[..53]),
        Err(WireV2Error::Truncated)
    );
    assert_eq!(WireEnvelopeV2::decode(&encoded), Err(WireV2Error::Magic));
    encoded[..4].copy_from_slice(&MAGIC);
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::Version(3))
    );
    encoded[4..6].copy_from_slice(&WIRE_V2_VERSION.to_be_bytes());
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::IdentityLength)
    );
    encoded[6..8].copy_from_slice(&1_u16.to_be_bytes());
    encoded[8..10].copy_from_slice(&1_u16.to_be_bytes());
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::Generation)
    );
    encoded[10..18].copy_from_slice(&1_u64.to_be_bytes());
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::PayloadLength)
    );
    encoded[50..54].copy_from_slice(&1_u32.to_be_bytes());
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::LengthMismatch)
    );
    let _ = encoded.pop();
    assert_eq!(WireEnvelopeV2::decode(&encoded)?, envelope);
    Ok(())
}

#[test]
fn v2_new_and_decode_match_the_original_digest_across_padding_and_generation_boundaries()
-> Result<(), Box<dyn Error>> {
    for schema_length in [1, 31, 55, 64, MAX_ID_BYTES] {
        for producer_length in [1, 31, 55, 64, MAX_ID_BYTES] {
            let schema = id(&"s".repeat(schema_length))?;
            let producer = id(&"p".repeat(producer_length))?;
            for length in [1, 18, 19, 20, 26, 27, 28, 55, 56, 63, 64, 65, 127, 128, 129] {
                let payload: Vec<u8> = (0..length)
                    .map(|index| (index * 17 + length) as u8)
                    .collect();
                for raw_generation in [1, 255, 256, u32::MAX as u64, 1 << 63, u64::MAX] {
                    let generation = Generation::new(raw_generation)?;
                    let expected = reference_frame_digest(&schema, &producer, generation, &payload);
                    let envelope = WireEnvelopeV2::new(
                        schema.clone(),
                        producer.clone(),
                        generation,
                        payload.clone(),
                    )?;
                    assert_eq!(envelope.frame_digest(), expected);
                    assert_eq!(WireEnvelopeV2::decode(&envelope.encode())?, envelope);
                }
            }
        }
    }
    Ok(())
}

#[test]
fn identity_errors_still_precede_v2_digest_mismatch() -> Result<(), Box<dyn Error>> {
    let envelope = WireEnvelopeV2::new(
        id("schema")?,
        id("producer")?,
        Generation::new(/*value*/ 1)?,
        b"payload".to_vec(),
    )?;
    let mut encoded = envelope.encode();
    encoded[18..50].fill(/*value*/ 0);
    for position in [54, 60] {
        for invalid in [0, b' ', 0xff] {
            let mut changed = encoded.clone();
            changed[position] = invalid;
            assert_eq!(
                WireEnvelopeV2::decode(&changed),
                Err(WireV2Error::IdentityEncoding)
            );
        }
    }
    assert_eq!(
        WireEnvelopeV2::decode(&encoded),
        Err(WireV2Error::DigestMismatch {
            expected: Digest32::ZERO,
            observed: reference_frame_digest(
                envelope.schema(),
                envelope.producer(),
                envelope.generation(),
                envelope.payload(),
            ),
        }),
    );
    Ok(())
}

#[test]
fn identity_native_boundary_is_distinct_from_noncanonical_input() {
    assert_eq!(
        identity_error(codex_hepta_types::IdentityError::NativeBoundary),
        WireV2Error::NativeBoundary,
    );
}

#[test]
fn maximum_v2_digest_round_trip_matches_reference_and_complete_frame() -> Result<(), Box<dyn Error>>
{
    let schema = id(&"s".repeat(MAX_ID_BYTES))?;
    let producer = id(&"p".repeat(MAX_ID_BYTES))?;
    let generation = Generation::new(u64::MAX)?;
    let payload: Vec<u8> = (0..MAX_WIRE_PAYLOAD_BYTES)
        .map(|index| (index.wrapping_mul(/*rhs*/ 17) ^ (index >> 8)) as u8)
        .collect();
    let reference = reference_frame_digest(&schema, &producer, generation, &payload);
    let envelope = WireEnvelopeV2::new(
        schema.clone(),
        producer.clone(),
        generation,
        payload.clone(),
    )?;
    assert_eq!(envelope.frame_digest(), reference);
    let encoded = envelope.encode();
    assert_eq!(encoded.len(), 1_048_886);
    assert!(encoded.len() > MAX_WIRE_PAYLOAD_BYTES);
    assert_eq!(
        &encoded[..10],
        &[b'H', b'P', b'T', b'A', 0, 2, 0, 128, 0, 128]
    );
    assert_eq!(&encoded[10..18], &u64::MAX.to_be_bytes());
    assert_eq!(&encoded[18..50], reference.as_array());
    assert_eq!(&encoded[50..54], &[0, 16, 0, 0]);
    assert_eq!(&encoded[54..182], schema.as_str().as_bytes());
    assert_eq!(&encoded[182..310], producer.as_str().as_bytes());
    assert_eq!(&encoded[310..], payload);
    let decoded = WireEnvelopeV2::decode(&encoded)?;
    assert_eq!(decoded, envelope);
    assert_eq!(decoded.frame_digest(), reference);
    assert_eq!(decoded.payload().len(), MAX_WIRE_PAYLOAD_BYTES);
    assert_eq!(decoded.payload(), payload);
    assert_eq!(decoded.encode(), encoded);
    Ok(())
}
