
// Exercise the original model writes at two observed group boundaries.
// This is a separate recovery test. It does not extend the complete-catalog
// test's deadline or count a partial source as a complete plan.
#[test]
#[ignore = "waits for the original ten-second write budget on a persistent store"]
fn capacity_expired_fifth_batch_reopens_and_resumes_verified_eight_chunk_groups() {
    check_expired_capacity_group(64, 32);
}

#[test]
#[ignore = "waits for the original ten-second write budget on a persistent store"]
fn capacity_expired_ninth_batch_reopens_and_resumes_partial_final_group() {
    check_expired_capacity_group(127, 64);
}

fn check_expired_capacity_group(total: usize, boundary: usize) {
    use crate::cell::store::MAX_CHUNK_COMMIT_BATCH;

    assert_eq!(MAX_CHUNK_COMMIT_BATCH, 8);
    let dir = tempfile::tempdir().unwrap();
    let seed = capacity_cache(&dir.path().join("seed.sqlite"));
    let context = make_contract(&seed, 33).model.context;
    drop(seed);
    assert!(boundary < total && boundary.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
    let mut bytes = vec![0x53; total * 16_384];
    for (index, chunk) in bytes.chunks_mut(16_384).enumerate() {
        chunk[..8].copy_from_slice(&(index as u64).to_be_bytes());
    }
    let chunks = bytes
        .chunks_exact(16_384)
        .map(|chunk| CellChunkV1 {
            size: chunk.len() as u32,
            sha256: Sha256::digest(chunk).into(),
        })
        .collect();
    let manifest = CellManifestV1::new(
        context,
        bytes.len() as u64,
        Sha256::digest(&bytes).into(),
        16_384,
        chunks,
    )
    .unwrap();
    let members: Vec<_> = manifest
        .chunks()
        .iter()
        .zip(bytes.chunks_exact(16_384))
        .collect();
    let prefix = |store: &CellStoreV1, until: Instant| {
        let actual = store
            .manifest_with_deadline(manifest.id(), Some(until))
            .unwrap()
            .unwrap();
        assert_eq!(actual, manifest);
        let mut count = 0_usize;
        for (index, &(chunk, expected)) in members.iter().enumerate() {
            if let Some(payload) = store
                .chunk_with_deadline(chunk.sha256, Some(until))
                .unwrap()
            {
                assert_eq!(index, count, "non-contiguous source");
                assert_eq!(payload.as_slice(), expected);
                count += 1;
            }
        }
        let usage = store.cache_usage().unwrap();
        assert_eq!((usage.manifest_rows, usage.chunk_rows), (1, count as u64));
        // The final group can be short. Only an unfinished prefix must
        // end at an eight-chunk boundary.
        assert!(count == total || count == boundary);
        if count != total {
            assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
        }
        assert!(Instant::now() < until);
        count
    };

    let path = dir.path().join("model.sqlite");
    let writer = capacity_cache(&path);
    let mut groups = members.chunks(MAX_CHUNK_COMMIT_BATCH);
    let original = deadline();
    writer
        .put_retained_prefix_with_deadline(&manifest, groups.next().unwrap(), original)
        .unwrap();
    for _ in 1..boundary / MAX_CHUNK_COMMIT_BATCH {
        writer
            .put_chunk_batch_with_deadline(groups.next().unwrap(), Some(original))
            .unwrap();
    }
    let pending = groups.next().unwrap();
    assert_eq!(
        pending,
        &members[boundary..boundary + MAX_CHUNK_COMMIT_BATCH]
    );
    // Let the real, shared budget expire without holding the writer lock.
    // Do not renew it, including after the writer is reopened.
    if let Some(left) = original.checked_duration_since(Instant::now()) {
        std::thread::sleep(left);
    }
    let refused = |store: &CellStoreV1| match store
        .put_chunk_batch_with_deadline(pending, Some(original))
        .unwrap_err()
    {
        CellErrorV1::Io(error) => {
            assert_eq!(error.kind(), std::io::ErrorKind::TimedOut);
            assert_eq!(error.to_string(), "cell absolute deadline");
        }
        error => panic!("pending batch should retain its expired deadline: {error:?}"),
    };
    refused(&writer);
    drop(writer);
    let cold = CellStoreV1::open_read_only(&path).unwrap();
    assert_eq!(prefix(&cold, deadline()), boundary);
    let retained = cold.cache_usage().unwrap();
    drop(cold);

    let resumed = capacity_cache(&path);
    refused(&resumed);
    assert_eq!(resumed.cache_usage().unwrap(), retained);
    // A new admission has its own single deadline, including all prefix reads.
    let next = deadline();
    let start = prefix(&resumed, next);
    assert_eq!(start, boundary);
    let mut committed = 0;
    for group in members[start..].chunks(MAX_CHUNK_COMMIT_BATCH) {
        let remaining = total - start - committed * MAX_CHUNK_COMMIT_BATCH;
        assert_eq!(group.len(), remaining.min(MAX_CHUNK_COMMIT_BATCH));
        resumed
            .put_chunk_batch_with_deadline(group, Some(next))
            .unwrap();
        committed += 1;
    }
    assert_eq!(
        committed,
        (total - boundary).div_ceil(MAX_CHUNK_COMMIT_BATCH)
    );
    resumed.verify_complete_until(&manifest, next).unwrap();
    drop(resumed);

    let final_reader = CellStoreV1::open_read_only(&path).unwrap();
    let check = deadline();
    assert_eq!(prefix(&final_reader, check), members.len());
    final_reader
        .verify_complete_until(&manifest, check)
        .unwrap();
}
