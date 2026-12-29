        // The last handle is the one reopened after the final full seven-partition step.
        use std::io::Seek as _;
        let frozen = frame_hash(&f);
        let cursor = checked(handle.file.stream_position());
        let n = queries.len();
        assert_eq!(n, 112);
        assert_eq!(committed.len(), n);
        let current = queries.last().unwrap().commit_frame_anchor;
        assert_eq!(handle.head, Some(current));
        assert_eq!(batch.prefix, frozen.to_string());
        let before = native_probe::count();
        let mut invalid = vec![];
        let mut wrong = queries[1].clone();
        wrong.commit_frame_anchor = current;
        assert_eq!(handle.witnessed_history(&[wrong]), Err(CellExecutionError::OperationConflict));
        invalid.push("latest_head");
        let mut other = queries[1].clone();
        other.commit_frame_anchor.checkpoint_digest = d("different-chain");
        assert_eq!(handle.witnessed_history(&[other]), Err(CellExecutionError::OperationConflict));
        invalid.push("wrong_chain");
        assert_eq!(handle.witnessed_history(&[queries[0].clone(), queries[0].clone()]),
                   Err(CellExecutionError::OperationConflict));
        invalid.push("duplicate");
        assert_eq!(handle.witnessed_history(&queries[..65]), Err(CellExecutionError::CapacityExceeded));
        invalid.push("too_many");
        assert_eq!(checked(handle.file.stream_position()), cursor);
        assert_eq!(frozen, frame_hash(&f));
        let after_invalid = native_probe::count();
        queries.reverse();
        committed.reverse();
        let mut ordered = vec![];
        let mut all = vec![];
        let mut temporal_count = 0;
        let mut groups = vec![];
        let mut scan_cost = vec![];
        for (keys, saved) in queries.chunks(56).zip(committed.chunks(56)) {
            let calls = native_probe::count();
            let response = checked(handle.witnessed_history(keys));
            scan_cost.push(native_probe::count() - calls);
            assert_eq!(response.checkpoints.as_slice(), saved);
            assert_eq!(response.observed_current_head, current);
            assert_eq!(response.journal_header_digest, Digest32::of_bytes(&handle.header));
            assert_eq!(checked(handle.file.stream_position()), cursor);
            assert_eq!(frozen, frame_hash(&f));
            groups.push(response.checkpoints.len());
            for item in &response.checkpoints {
                let actual = item.partition_snapshot.checkpoint.as_ref().unwrap();
                let digest = actual.digest();
                assert_eq!(digest, item.receipt.checkpoint_after);
                all.extend_from_slice(&item.commit_frame_anchor.sequence.to_be_bytes());
                all.extend_from_slice(item.commit_frame_anchor.checkpoint_digest.as_array());
                all.extend_from_slice(digest.as_array());
                if let CellMixedCheckpointV1::TemporalV2(trace) = actual {
                    temporal_count += 1;
                    assert_eq!(trace.monotonic_micros(), item.partition_snapshot.revision * 1_000);
                    assert_eq!(trace.trace_q61().len(), 8);
                    ordered.extend_from_slice(digest.as_array());
                    for word in trace.trace_q61() {
                        ordered.extend_from_slice(&word.to_be_bytes());
                    }
                } else {
                    assert!(matches!(actual, CellMixedCheckpointV1::Sparse(_)));
                }
            }
        }
        assert_eq!(temporal_count,32);
        checked_history.push(json!({
            "generation":age.generation,"head_sequence":current.sequence,
            "head_digest":current.checkpoint_digest.to_string(),"disk":frozen.to_string(),
            "groups":groups,"temporal":temporal_count,"negative":invalid,
            "negative_vectors":after_invalid-before,"positive_vectors":scan_cost,
            "native_range":[before,native_probe::count()],
            "all_digest":Digest32::of_bytes(&all).to_string(),
            "reversed_trace":Digest32::of_bytes(&ordered).to_string()
        }));
