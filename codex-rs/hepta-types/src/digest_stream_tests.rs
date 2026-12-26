use super::Digest32;
use super::Digest32Builder;
use std::io;
use std::io::Read;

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
        Digest32::of_reader(BrokenReader, 4096).unwrap_err().kind(),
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
