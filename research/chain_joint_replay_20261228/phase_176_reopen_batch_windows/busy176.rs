
// A live reader of the eighth committed WAL generation prevents TRUNCATE.
// This exercises a pre-write refusal with time left, not a deadline expiry.
#[test]
fn capacity_reader_blocks_ninth_batch_then_reopens_and_resumes_partial_final_group() {
    use crate::cell::{cache_wal, store::MAX_CHUNK_COMMIT_BATCH};
    use rusqlite::{Connection, OpenFlags};

    assert_eq!(MAX_CHUNK_COMMIT_BATCH, 8);
    let dir = tempfile::tempdir().unwrap();
    let seed = capacity_cache(&dir.path().join("seed.sqlite"));
    let context = make_contract(&seed, 33).model.context;
    drop(seed);
    let mut bytes = vec![0x53; 127 * 16_384];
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
    let path = dir.path().join("model.sqlite");
    let writer = capacity_cache(&path);
    let mut groups = members.chunks(MAX_CHUNK_COMMIT_BATCH);
    let end = deadline();
    writer
        .put_retained_prefix_with_deadline(&manifest, groups.next().unwrap(), end)
        .unwrap();
    for _ in 1..8 {
        writer
            .put_chunk_batch_with_deadline(groups.next().unwrap(), Some(end))
            .unwrap();
    }
    let ninth = groups.next().unwrap();
    assert_eq!(ninth, &members[64..72]);
    let wal = cache_wal::sidecar(&path, "-wal");
    let committed = fs::read(&wal).unwrap();
    assert!(!committed.is_empty());
    let snapshot = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    cache_wal::prevent_close_checkpoint(&snapshot).unwrap();
    snapshot.execute_batch("BEGIN").unwrap();
    let count = || {
        snapshot
            .query_row("SELECT count(*) FROM cell_chunks_v1", [], |row| {
                row.get::<_, u64>(0)
            })
            .unwrap()
    };
    assert_eq!(count(), 64);
    let started = Instant::now();
    let error = writer
        .put_chunk_batch_with_deadline(ninth, Some(end))
        .unwrap_err();
    let refused = Instant::now();
    assert!(matches!(error, CellErrorV1::CacheWriterBusy), "{error:?}");
    assert!(refused < end);
    assert!(refused.duration_since(started) < cache_wal::WRITER_BUDGET);
    assert_eq!(count(), 64);
    assert_eq!(fs::read(&wal).unwrap(), committed);
    snapshot.execute_batch("ROLLBACK").unwrap();
    drop(snapshot);
    drop(writer);
    assert_eq!(fs::read(&wal).unwrap(), committed);

    // Recheck the entire prefix and all absent suffix positions before retrying.
    // Keep one source deadline through both attempts and final verification.
    let verify = |store: &CellStoreV1, retained: usize| {
        let stored = store
            .manifest_with_deadline(manifest.id(), Some(end))
            .unwrap();
        assert_eq!(stored.as_ref(), Some(&manifest));
        let usage = store.cache_usage().unwrap();
        assert_eq!(
            (usage.manifest_rows, usage.chunk_rows),
            (1, retained as u64)
        );
        for (index, &(chunk, expected)) in members.iter().enumerate() {
            let actual = store.chunk_with_deadline(chunk.sha256, Some(end)).unwrap();
            assert_eq!(actual.as_deref(), (index < retained).then_some(expected));
        }
        assert!(Instant::now() < end);
    };
    let cold = CellStoreV1::open_read_only(&path).unwrap();
    verify(&cold, 64);
    drop(cold);
    let resumed = capacity_cache(&path);
    verify(&resumed, 64);
    let mut widths = Vec::new();
    for batch in members[64..].chunks(MAX_CHUNK_COMMIT_BATCH) {
        resumed
            .put_chunk_batch_with_deadline(batch, Some(end))
            .unwrap();
        widths.push(batch.len());
    }
    assert_eq!(widths, [8, 8, 8, 8, 8, 8, 8, 7]);
    resumed.verify_complete_until(&manifest, end).unwrap();
    drop(resumed);
    let final_reader = CellStoreV1::open_read_only(&path).unwrap();
    verify(&final_reader, 127);
    final_reader.verify_complete_until(&manifest, end).unwrap();
    assert!(Instant::now() < end);
}
