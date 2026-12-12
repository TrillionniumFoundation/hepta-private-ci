use super::*;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::io::Cursor;

fn binding(owners: u32, parameters: u64) -> PftBoundaryBindingV1 {
    let digest = Digest32::of_bytes(b"independently admitted fixture");
    PftBoundaryBindingV1 {
        operation_id: StableId::new("shard-fixture").fixture("id"),
        request_digest: digest,
        training_code_digest: digest,
        runtime_tuple_digest: digest,
        graph_digest: digest,
        variable_metric_digest: digest,
        residual_metric_digest: digest,
        variable_layout_digest: digest,
        batch_measure_digest: digest,
        base_checkpoint_digest: digest,
        dataset_digest: digest,
        boundary_digest: digest,
        target_generation: Generation::new(/*value*/ 1).fixture("generation"),
        outer_step_budget: 2,
        logical_owners: owners,
        trainable_parameters: parameters,
    }
}

fn fixture() -> (PftBoundaryBindingV1, Vec<PftParameterShardV1>, Vec<Vec<u8>>) {
    let data = vec![vec![0; 12], vec![1; 16]];
    let shards = [
        PftParameterEncodingV1::Float32LittleEndian,
        PftParameterEncodingV1::Float64LittleEndian,
    ]
    .into_iter()
    .enumerate()
    .map(|(owner, encoding)| PftParameterShardV1 {
        spec: PftParameterShardSpecV1 {
            owner: owner as u32,
            parameters: data[owner].len() as u64 / encoding.width(),
            encoding,
            layout_digest: Digest32::of_bytes(&[owner as u8, 5]),
        },
        bytes_digest: Digest32::of_bytes(&data[owner]),
    })
    .collect();
    (binding(/*owners*/ 2, /*parameters*/ 5), shards, data)
}

fn layouts(shards: &[PftParameterShardV1]) -> Vec<PftParameterShardSpecV1> {
    shards.iter().map(|shard| shard.spec.clone()).collect()
}

#[test]
fn manifest_binds_mixed_encodings_and_independently_admitted_layouts() {
    let (binding, shards, data) = fixture();
    let bytes = encode_pft_parameter_shards_v1(&binding, &shards).fixture("encode");
    assert_eq!(
        decode_pft_parameter_shards_v1(&binding, &layouts(&shards), &bytes).fixture("decode"),
        shards
    );
    let mut cursors: Vec<_> = data.into_iter().map(Cursor::new).collect();
    let mut readers: Vec<_> = cursors
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    let proof = verify_pft_parameter_shards_v1(&binding, &layouts(&shards), &bytes, &mut readers)
        .fixture("complete streams");
    assert_eq!(proof.shards(), shards);
    assert_eq!(proof.manifest_digest(), Digest32::of_bytes(&bytes));
    let mut wrong = layouts(&shards);
    wrong[0].layout_digest = wrong[1].layout_digest;
    assert_eq!(
        decode_pft_parameter_shards_v1(&binding, &wrong, &bytes).err(),
        Some(PftParameterShardErrorV1::LayoutMismatch)
    );
}

#[test]
fn rejects_noncanonical_metadata_overflow_and_rebinding() {
    let (binding, shards, _) = fixture();
    let bytes = encode_pft_parameter_shards_v1(&binding, &shards).fixture("encode");
    let entry = MAGIC.len() + HEADER_BYTES;
    for (offset, value) in [
        (entry, u64::MAX),
        (entry + 8, u64::MAX),
        (entry + 16, 11),
        (entry + 24, 3),
    ] {
        let mut bad = bytes.clone();
        bad[offset..offset + 8].copy_from_slice(&value.to_be_bytes());
        assert!(decode_pft_parameter_shards_v1(&binding, &layouts(&shards), &bad).is_err());
    }
    for case in 0..7 {
        let mut bad = bytes.clone();
        match case {
            0 => bad.push(0),
            1 => {
                bad.pop();
            }
            2 => bad[0] ^= 1,
            3 => bad[MAGIC.len()] ^= 1,
            4 => bad[MAGIC.len() + 32] ^= 1,
            5 => bad[MAGIC.len() + 64] ^= 1,
            6 => bad[MAGIC.len() + 96 + 7] ^= 1,
            _ => unreachable!(),
        }
        assert!(decode_pft_parameter_shards_v1(&binding, &layouts(&shards), &bad).is_err());
    }
    let mut excessive = shards.clone();
    excessive[0].spec.parameters = MAX_SHARD_BYTES / 4 + 1;
    assert!(encode_pft_parameter_shards_v1(&binding, &excessive).is_err());
    let mut wrong = binding;
    wrong.trainable_parameters += 1;
    assert_eq!(
        encode_pft_parameter_shards_v1(&wrong, &shards).err(),
        Some(PftParameterShardErrorV1::BindingMismatch)
    );
}

#[test]
fn rejects_owner_coverage_before_consuming_any_stream() {
    let (binding, shards, data) = fixture();
    let bytes = encode_pft_parameter_shards_v1(&binding, &shards).fixture("encode");
    for owners in [vec![0], vec![0, 0], vec![1, 0], vec![0, 2]] {
        let mut cursors: Vec<_> = data.iter().map(Cursor::new).collect();
        let mut readers: Vec<_> = cursors
            .iter_mut()
            .zip(owners)
            .map(|(reader, owner)| PftParameterShardReaderV1 { owner, reader })
            .collect();
        assert_eq!(
            verify_pft_parameter_shards_v1(&binding, &layouts(&shards), &bytes, &mut readers).err(),
            Some(PftParameterShardErrorV1::ReaderCoverage)
        );
        assert!(cursors.iter().all(|cursor| cursor.position() == 0));
    }
}

#[test]
fn rejects_truncated_changed_and_oversized_actual_streams() {
    let (binding, shards, data) = fixture();
    let bytes = encode_pft_parameter_shards_v1(&binding, &shards).fixture("encode");
    for case in 0..3 {
        let mut bad = data.clone();
        match case {
            0 => {
                bad[0].pop();
            }
            1 => bad[0][3] ^= 1,
            _ => bad[0].push(0),
        }
        let mut cursors: Vec<_> = bad.into_iter().map(Cursor::new).collect();
        let mut readers: Vec<_> = cursors
            .iter_mut()
            .enumerate()
            .map(|(owner, reader)| PftParameterShardReaderV1 {
                owner: owner as u32,
                reader,
            })
            .collect();
        let expected = if case == 2 {
            PftParameterShardErrorV1::ReadFailed(io::ErrorKind::InvalidData)
        } else {
            PftParameterShardErrorV1::PayloadMismatch
        };
        assert_eq!(
            verify_pft_parameter_shards_v1(&binding, &layouts(&shards), &bytes, &mut readers).err(),
            Some(expected)
        );
        assert_eq!(cursors[1].position(), 0);
    }
}

struct GeneratedReader {
    remaining: u64,
    largest_buffer: usize,
    interrupted: bool,
    failure: Option<io::ErrorKind>,
}

impl Read for GeneratedReader {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        self.largest_buffer = self.largest_buffer.max(buffer.len());
        if self.interrupted {
            self.interrupted = false;
            return Err(io::ErrorKind::Interrupted.into());
        }
        if let Some(kind) = self.failure {
            return Err(kind.into());
        }
        let count = self.remaining.min(buffer.len() as u64) as usize;
        buffer[..count].fill(0);
        self.remaining -= count as u64;
        Ok(count)
    }
}

#[test]
fn verifies_full_pythia_shard_sizes_with_bounded_streaming_space() {
    let parameters = 6_304_768;
    let size = parameters * 8;
    let binding = binding(/*owners*/ 3, 3 * parameters);
    let zero_hash = Digest32::of_reader(io::repeat(0).take(size), size).fixture("reference stream");
    let shards: Vec<_> = (0..3)
        .map(|owner| PftParameterShardV1 {
            spec: PftParameterShardSpecV1 {
                owner,
                parameters,
                encoding: PftParameterEncodingV1::Float64LittleEndian,
                layout_digest: Digest32::of_bytes(&[owner as u8, 9]),
            },
            bytes_digest: zero_hash,
        })
        .collect();
    let manifest = encode_pft_parameter_shards_v1(&binding, &shards).fixture("manifest");
    let mut streams: Vec<_> = (0..3)
        .map(|_| GeneratedReader {
            remaining: size,
            largest_buffer: 0,
            interrupted: true,
            failure: None,
        })
        .collect();
    let mut readers: Vec<_> = streams
        .iter_mut()
        .enumerate()
        .map(|(owner, reader)| PftParameterShardReaderV1 {
            owner: owner as u32,
            reader,
        })
        .collect();
    assert!(
        verify_pft_parameter_shards_v1(&binding, &layouts(&shards), &manifest, &mut readers)
            .is_ok()
    );
    assert_eq!(size * 3, 151_314_432);
    assert!(
        streams
            .iter()
            .all(|reader| reader.remaining == 0 && reader.largest_buffer <= 32 * 1024)
    );
}

#[test]
fn preserves_io_failure_without_returning_partial_proof() {
    let (binding, shards, data) = fixture();
    let bytes = encode_pft_parameter_shards_v1(&binding, &shards).fixture("encode");
    let mut failed = GeneratedReader {
        remaining: 12,
        largest_buffer: 0,
        interrupted: true,
        failure: Some(io::ErrorKind::PermissionDenied),
    };
    let mut untouched = Cursor::new(&data[1]);
    let mut readers = [
        PftParameterShardReaderV1 {
            owner: 0,
            reader: &mut failed,
        },
        PftParameterShardReaderV1 {
            owner: 1,
            reader: &mut untouched,
        },
    ];
    assert_eq!(
        verify_pft_parameter_shards_v1(&binding, &layouts(&shards), &bytes, &mut readers).err(),
        Some(PftParameterShardErrorV1::ReadFailed(
            io::ErrorKind::PermissionDenied
        ))
    );
    assert_eq!(untouched.position(), 0);
}
