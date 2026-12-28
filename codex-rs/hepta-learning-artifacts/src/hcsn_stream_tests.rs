use super::*;
use pretty_assertions::assert_eq;
use std::io::Cursor;

struct Fixture {
    index: Vec<u8>,
    files: Vec<Vec<u8>>,
    all: Vec<u8>,
    counts: HcsnStreamCountsV2,
}

fn fixture() -> Fixture {
    let mut index = MAGIC.to_vec();
    index.extend_from_slice(Digest32::of_bytes(b"raw fixture").as_array());
    let mut files = Vec::new();
    let mut all = Vec::new();
    let mut rows = Vec::new();
    let mut counts = HcsnStreamCountsV2::default();
    let mut add = |name: &str, owner: u32, role: u32, pieces: Vec<Vec<f32>>| {
        let numel = pieces.iter().map(Vec::len).sum::<usize>() as u64;
        let mut data = Vec::new();
        let mut parts = Vec::new();
        let number = pieces.len() as u32;
        for values in pieces {
            let n = values.len() as u32;
            let nz = values.iter().filter(|x| **x != 0.0).count() as u32;
            let label = format!("{{'descr': '<f4', 'fortran_order': False, 'shape': ({n},), }}");
            let mut frame = b"\x93NUMPY\x01\x00v\x00".to_vec();
            frame.extend_from_slice(label.as_bytes());
            frame.resize(/*new_len*/ 127, b' ');
            frame.push(/*value*/ 10);
            parts.extend_from_slice(&((data.len() / 4) as u64).to_be_bytes());
            for value in values {
                data.extend_from_slice(&value.to_le_bytes());
                frame.extend_from_slice(&value.to_le_bytes());
            }
            for field in [n, nz, frame.len() as u32] {
                parts.extend_from_slice(&field.to_be_bytes());
            }
            parts.extend_from_slice(Digest32::of_bytes(&frame).as_array());
            counts.physical_bytes += frame.len() as u64;
            if role == 0 {
                counts.nonzero_parameters += u64::from(nz);
            } else {
                counts.nonzero_buffers += u64::from(nz);
            }
            files.push(frame);
        }
        rows.extend_from_slice(&(name.len() as u32).to_be_bytes());
        rows.extend_from_slice(name.as_bytes());
        for field in [owner, role, 1] {
            rows.extend_from_slice(&field.to_be_bytes());
        }
        rows.extend_from_slice(&numel.to_be_bytes());
        rows.extend_from_slice(Digest32::of_bytes(&data).as_array());
        rows.extend_from_slice(&number.to_be_bytes());
        rows.extend_from_slice(&parts);
        all.extend_from_slice(&data);
        counts.tensors += 1;
        counts.frames += number;
        if role == 0 {
            counts.parameters += numel;
        } else {
            counts.buffers += numel;
        }
    };
    add(
        "layer.w",
        /*owner*/ 0,
        /*role*/ 0,
        vec![vec![1.25, -0.0], vec![-3.0; 8193]],
    );
    add(
        "bias",
        /*owner*/ 37,
        /*role*/ 0,
        vec![vec![-0.5, 0.0]],
    );
    add(
        "scale",
        /*owner*/ 0,
        /*role*/ 1,
        vec![vec![0.0, 1.0]],
    );
    counts.owners = 2;
    for x in [8 << 20, counts.tensors, counts.frames, counts.owners] {
        index.extend_from_slice(&x.to_be_bytes());
    }
    for x in [
        counts.physical_bytes,
        counts.parameters,
        counts.buffers,
        counts.nonzero_parameters,
        counts.nonzero_buffers,
    ] {
        index.extend_from_slice(&x.to_be_bytes());
    }
    index.extend_from_slice(&rows);
    Fixture {
        index,
        files,
        all,
        counts,
    }
}

impl Fixture {
    fn pins(&self) -> HcsnStreamPinsV2 {
        HcsnStreamPinsV2 {
            manifest: Digest32::of_bytes(b"raw fixture"),
            index: Digest32::of_bytes(&self.index),
        }
    }

    fn run(&self) -> io::Result<HcsnStreamReadbackV2> {
        verify_hcsn_stream_v2(&self.index, self.pins(), self.counts.physical_bytes, |i| {
            Ok(Cursor::new(&self.files[i as usize]))
        })
    }
}

#[test]
fn two_encounters_with_zero_and_a_split_tensor() -> io::Result<()> {
    let f = fixture();
    let expected = HcsnStreamReadbackV2 {
        counts: f.counts,
        pins: f.pins(),
        flat_f32le: Digest32::of_bytes(&f.all),
    };
    assert_eq!(f.run()?, expected);
    Ok(())
}

#[test]
fn budget_and_pins_resolved_before_io() {
    let f = fixture();
    let pins = f.pins();
    let cost = f.counts.physical_bytes;
    let mut calls = 0;
    for (limit, refs) in [
        (cost - 1, pins),
        (
            cost,
            HcsnStreamPinsV2 {
                manifest: Digest32::of_bytes(b"prior"),
                ..pins
            },
        ),
        (
            cost,
            HcsnStreamPinsV2 {
                index: Digest32::of_bytes(b"prior"),
                ..pins
            },
        ),
    ] {
        let result = verify_hcsn_stream_v2(&f.index, refs, limit, |_| {
            calls += 1;
            Ok(io::empty())
        });
        assert!(result.is_err());
    }
    assert_eq!(calls, 0);
}

#[test]
fn complete_streams_only() {
    for i in 0..4 {
        let mut f = fixture();
        f.files[i].pop();
        assert!(f.run().is_err());
        let mut extra = fixture();
        extra.files[i].push(/*value*/ 0);
        assert!(extra.run().is_err());
    }
}

#[test]
fn changed_content_does_not_produce_a_receipt() {
    let mut f = fixture();
    f.files[0][128..132].copy_from_slice(&(-1.25_f32).to_le_bytes());
    assert!(f.run().is_err());
    let mut g = fixture();
    g.files[2][128..132].copy_from_slice(&f32::INFINITY.to_le_bytes());
    assert!(g.run().is_err());
}

#[test]
fn declared_extents_precede_reads() {
    let mut f = fixture();
    let final_offset = f.index.len() - 52;
    f.index[final_offset..final_offset + 8].copy_from_slice(&1_u64.to_be_bytes());
    let mut calls = 0;
    let result = verify_hcsn_stream_v2(&f.index, f.pins(), u64::MAX, |_| {
        calls += 1;
        Ok(io::empty())
    });
    assert!(result.is_err());
    assert_eq!(calls, 0);
}

#[test]
fn bounded_ranges_in_a_combined_container() -> io::Result<()> {
    let f = fixture();
    let bytes = f.files.concat();
    let mut start = 0;
    let combined = verify_hcsn_stream_v2(&f.index, f.pins(), f.counts.physical_bytes, |i| {
        let n = f.files[i as usize].len();
        let src = &bytes[start..start + n];
        start += n;
        Ok(src)
    })?;
    assert_eq!(start, bytes.len());
    assert_eq!(combined, f.run()?);
    Ok(())
}

#[test]
fn fragmented_sequence_matches_individual_files() -> io::Result<()> {
    struct Fragments(Cursor<Vec<u8>>);
    impl Read for Fragments {
        fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
            let n = 3.min(buf.len());
            self.0.read(&mut buf[..n])
        }
    }
    let f = fixture();
    let source = Fragments(Cursor::new(f.files.concat()));
    let result = verify_hcsn_sequence_v2(&f.index, f.pins(), f.counts.physical_bytes, source)?;
    assert_eq!(result, f.run()?);
    Ok(())
}

#[test]
fn sequence_requires_all_bytes_and_final_eof() {
    let f = fixture();
    let mut bytes = f.files.concat();
    let read =
        |src: &[u8]| verify_hcsn_sequence_v2(&f.index, f.pins(), f.counts.physical_bytes, src);
    for i in 0..bytes.len() {
        assert!(read(&bytes[..i]).is_err());
    }
    bytes.push(/*value*/ 0);
    assert!(read(&bytes).is_err());
}

#[test]
fn sequence_budget_precedes_first_read() {
    let f = fixture();
    let mut bytes = Cursor::new(f.files.concat());
    let result =
        verify_hcsn_sequence_v2(&f.index, f.pins(), f.counts.physical_bytes - 1, &mut bytes);
    assert!(result.is_err());
    assert_eq!(bytes.position(), 0);
}
