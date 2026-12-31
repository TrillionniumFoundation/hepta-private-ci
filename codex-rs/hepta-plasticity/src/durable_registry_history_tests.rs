use super::*;

fn history_bytes(store: &DurableProposalRegistry) -> Vec<u8> {
    let mut file = &*store.file;
    file.seek(SeekFrom::Start(0)).expect("read start");
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes).expect("read complete history");
    bytes
}

#[test]
fn historical_parameter_preserves_old_frame_after_frontier_advance() -> Result<(), Box<dyn StdError>>
{
    let fixture = TestFile::new("history");
    let scope = digest(b"history-scope");
    let mut store = DurableProposalRegistry::open_bootstrap_empty(fixture.create(), scope, 7, 8)?;
    let first = proposal("proposal:history:first", b"first");
    let query = ParameterProposalHistoryQueryV1 {
        registry_scope_digest: scope,
        writer_fence: 7,
        proposal_id: first.proposal_id.clone(),
        proposal_digest: first.proposal_digest,
        predecessor_frame_digest: Digest32::ZERO,
    };
    assert_eq!(store.historical_parameter_v1(&query, None)?, None);
    let original_append = store.append_v2(Digest32::ZERO, first.clone())?;
    let old_anchor = store.current_anchor()?;
    let mut later = proposal_request("proposal:history:later", b"later");
    later.window.window_id = id("window:history:later");
    store.append_v2(original_append.frame_digest, crate::propose_v2(later)?)?;
    let anchor = store.current_anchor()?;
    let before = history_bytes(&store);
    assert_eq!(
        store.historical_parameter_v1(&query, anchor)?,
        Some(HistoricalParameterProposalV1 {
            proposal: first,
            original_append,
            checked_current_anchor: anchor.expect("nonempty anchor"),
        })
    );
    assert_eq!(
        store.historical_parameter_v1(&query, old_anchor),
        Err(DurableProposalRegistryError::AnchorMismatch)
    );
    for wrong in [
        ParameterProposalHistoryQueryV1 {
            writer_fence: 8,
            ..query.clone()
        },
        ParameterProposalHistoryQueryV1 {
            registry_scope_digest: digest(b"other-scope"),
            ..query.clone()
        },
    ] {
        assert_eq!(
            store.historical_parameter_v1(&wrong, anchor),
            Err(DurableProposalRegistryError::ContextMismatch)
        );
    }
    for wrong in [
        ParameterProposalHistoryQueryV1 {
            proposal_digest: digest(b"changed-expected-proposal"),
            ..query.clone()
        },
        ParameterProposalHistoryQueryV1 {
            predecessor_frame_digest: digest(b"changed-original-predecessor"),
            ..query.clone()
        },
    ] {
        assert_eq!(
            store.historical_parameter_v1(&wrong, anchor),
            Err(DurableProposalRegistryError::Conflict)
        );
    }
    let missing = ParameterProposalHistoryQueryV1 {
        proposal_id: id("proposal:missing"),
        ..query
    };
    assert_eq!(store.historical_parameter_v1(&missing, anchor)?, None);
    assert_eq!(history_bytes(&store), before);
    Ok(())
}

#[test]
fn historical_parameter_rejects_complete_and_incomplete_corrupt_suffixes_without_repair()
-> Result<(), Box<dyn StdError>> {
    let fixture = TestFile::new("history-corrupt");
    let scope = digest(b"history-scope");
    let mut store = DurableProposalRegistry::open_bootstrap_empty(fixture.create(), scope, 7, 8)?;
    let first = proposal("proposal:history:first", b"first");
    let query = ParameterProposalHistoryQueryV1 {
        registry_scope_digest: scope,
        writer_fence: 7,
        proposal_id: first.proposal_id.clone(),
        proposal_digest: first.proposal_digest,
        predecessor_frame_digest: Digest32::ZERO,
    };
    store.append_v2(Digest32::ZERO, first)?;
    let anchor = store.current_anchor()?;
    let before = history_bytes(&store);
    let mut damaged_frame = before.clone();
    *damaged_frame.last_mut().expect("frame") ^= 1;
    for damaged in [
        [before.as_slice(), &[0, 0, 0]].concat(),
        before[..before.len() - 1].to_vec(),
        damaged_frame,
        [before.as_slice(), &before[HEADER_SIZE..]].concat(),
    ] {
        store.file.set_len(0)?;
        store.file.seek(SeekFrom::Start(0))?;
        store.file.write_all(&damaged)?;
        assert_eq!(
            store.historical_parameter_v1(&query, anchor),
            Err(DurableProposalRegistryError::Corrupt)
        );
        assert_eq!(history_bytes(&store), damaged);
    }
    Ok(())
}
