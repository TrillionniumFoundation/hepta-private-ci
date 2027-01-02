use super::Digest32;
use super::Digest32Builder;
use std::io;
use std::io::Read;

#[test]
fn known_answer_digests_preserve_padding_and_stream_buffer_boundaries() {
    // Expected bytes were independently checked with Python hashlib/OpenSSL.
    // Keep them fixed so the one-shot and streaming APIs cannot agree on the
    // same backend defect and silently change content-addressed receipts.
    let mut cases = vec![
        (
            Vec::new(),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        (
            b"abc".to_vec(),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        ),
        (
            vec![b'a'; 1_000_000],
            "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0",
        ),
    ];
    cases.extend(
        [
            (
                55_usize,
                "8a52da0bc8e94aa5ebfb7f89f5aad17eb88311f0d0da441175f00ce53e500b29",
            ),
            (
                56,
                "f3840601e0b78a2f485043e5942bb0bc66f2470e0db7d32ad6e211cd8313b801",
            ),
            (
                63,
                "ad829d8b94de5894743d4af721e5e4f9af0ab8e1f7b11b2fcf61de528c2b6e87",
            ),
            (
                64,
                "8475296d288e998a6229e1d619766aa6373a73e75e72b0a35b81b9c26d7ad8a4",
            ),
            (
                65,
                "d71f070856295d590aa19439218ec03429d035d5f19123fd6b267434b418a42b",
            ),
            (
                255,
                "50e92bb5b51a2f4b8cda9017c1f6a275269837c342a7f63550abd3731241f24f",
            ),
            (
                256,
                "c97a8e0f0bc7c194779dda94975b93558a898c2961f55b7b403262563a133252",
            ),
            (
                257,
                "f4c38a2b36e85f599fa4254747e02b329985082b25820ee416527a18d09bd0ee",
            ),
            (
                131_072,
                "fea2a05640d342d4e65e963435f26ad767618759a93c9ce2b239eb8dfddd05d5",
            ),
        ]
        .map(|(length, expected)| {
            (
                (0..length).map(|n| ((n * 29 + 7) % 251) as u8).collect(),
                expected,
            )
        }),
    );

    for (bytes, expected) in cases {
        let expected = expected.parse::<Digest32>().expect("frozen digest");
        assert_eq!(Digest32::of_bytes(&bytes), expected);
        let (left, right) = bytes.split_at(bytes.len() / 2);
        assert_eq!(Digest32::of_parts(&[left, &[], right]), expected);
        let limit = u64::try_from(bytes.len()).expect("bounded test input");
        assert_eq!(
            Digest32::of_reader(bytes.as_slice(), limit).unwrap(),
            expected
        );
        for width in [63, 256, 257, 8192] {
            let mut builder = Digest32Builder::default();
            for chunk in bytes.chunks(width) {
                builder.update(&[]);
                builder.update(chunk);
            }
            assert_eq!(builder.finish(), expected);
        }
    }
}

#[test]
fn incremental_digest_preserves_exact_stream_across_chunk_boundaries() {
    for length in [0, 1, 63, 64, 65, 32769, 131072] {
        let bytes: Vec<u8> = (0..length).map(|index| (index % 251) as u8).collect();
        for chunk_size in [1, 63, 64, 65, 8192] {
            let mut builder = Digest32Builder::default();
            builder.update(&[]);
            for chunk in bytes.chunks(chunk_size) {
                builder.update(chunk);
            }
            assert_eq!(builder.finish(), Digest32::of_bytes(&bytes));
        }
    }
}

#[test]
fn bounded_stream_digest_matches_bytes_at_buffer_boundaries() {
    for length in [0, 1, 32767, 32768, 32769, 131072] {
        let bytes = vec![37; length];
        assert_eq!(
            Digest32::of_reader(bytes.as_slice(), length as u64).unwrap(),
            Digest32::of_bytes(&bytes)
        );
    }
}

struct CountingReader {
    reads: usize,
    bytes: usize,
}

impl Read for CountingReader {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
        self.reads += 1;
        if self.reads == 1 {
            return Err(io::ErrorKind::Interrupted.into());
        }
        output.fill(1);
        self.bytes += output.len();
        Ok(output.len())
    }
}

#[test]
fn unbounded_reader_stops_after_one_overflow_byte() {
    for limit in [0, 1, 32768, 70000] {
        let mut reader = CountingReader { reads: 0, bytes: 0 };
        let error = Digest32::of_reader(&mut reader, limit).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert_eq!(reader.bytes as u64, limit + 1);
    }
}

struct BrokenReader;

impl Read for BrokenReader {
    fn read(&mut self, _output: &mut [u8]) -> io::Result<usize> {
        Err(io::ErrorKind::PermissionDenied.into())
    }
}

#[test]
fn stream_error_never_returns_a_partial_digest() {
    assert_eq!(
        Digest32::of_reader(BrokenReader, /*maximum_bytes*/ 4096)
            .unwrap_err()
            .kind(),
        io::ErrorKind::PermissionDenied
    );
}

#[test]
fn every_buffer_boundary_preserves_mixed_and_empty_update_framing() {
    for length in [255, 256, 257, 1023, 1024, 1025, 4095, 4096, 4097, 32771] {
        let bytes: Vec<u8> = (0..length).map(|n| ((n * 29 + 7) % 251) as u8).collect();
        for width in [
            1, 31, 63, 64, 65, 255, 256, 257, 1023, 1024, 1025, 4096, 8192,
        ] {
            let mut builder = Digest32Builder::default();
            let mut position = 0;
            while position < bytes.len() {
                builder.update(&[]);
                let take = (width + (position % 7)).min(bytes.len() - position);
                builder.update(&bytes[position..position + take]);
                builder.update(&[]);
                position += take;
            }
            assert_eq!(
                builder.finish(),
                Digest32::of_bytes(&bytes),
                "length={length} width={width}"
            );
        }
    }
}

#[test]
fn interleaved_streams_keep_independent_partial_buffers() {
    let left: Vec<u8> = (0..10003).map(|n| (n % 251) as u8).collect();
    let right: Vec<u8> = (0..10003).map(|n| (250 - n % 251) as u8).collect();
    let mut a = Digest32Builder::default();
    let mut b = Digest32Builder::default();
    for (x, y) in left.chunks(37).zip(right.chunks(37)) {
        a.update(x);
        b.update(y);
        a.update(&[]);
        b.update(&[]);
    }
    assert_eq!(a.finish(), Digest32::of_bytes(&left));
    assert_eq!(b.finish(), Digest32::of_bytes(&right));
}
