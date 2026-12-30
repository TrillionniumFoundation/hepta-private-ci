fn joined(
    c: &mut DurableInferenceControl,
    request: &NeuronFeatureRequestV1,
    expire: u64,
    selected: NeuronModelRuntimeTupleV1,
) -> Result<(), Error> {
    let id = request.request_id.as_str();
    c.admit_feature_group_fixture(
        10,
        InferenceRequest {
            request_id: id.into(),
            principal_id: "principal".into(),
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(request)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: d(id).to_string(),
        },
        Reservation {
            reservation_id: format!("reservation:{id}"),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: expire,
        },
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 1,
            assignment_digest: d("assignment").to_string(),
        },
        request.clone(),
        selected,
    )
}

#[test]
fn joined_feature_bytes_equal_serial_and_restart_all_complete_prefixes() {
    let a = Fixture::new();
    let b = Fixture::new();
    let q = request("joined-admit");
    {
        let mut legacy = a.open();
        checked(assign(&mut legacy, &q));
        checked(legacy.begin_neuron_feature(10, q.clone(), runtime()));
    }
    {
        let mut fast = b.open();
        checked(joined(&mut fast, &q, 100, runtime()));
    }
    let same = checked(fs::read_to_string(&a.0));
    assert_eq!(checked(fs::read_to_string(&b.0)), same);
    let lines: Vec<_> = same.split_inclusive('\n').collect();
    assert_eq!(lines.len(), 4);
    for (m, status) in [
        RequestState::Pending,
        RequestState::Reserved,
        RequestState::Assigned,
        RequestState::Assigned,
    ]
    .into_iter()
    .enumerate()
    {
        let part = Fixture::new();
        checked(fs::write(&part.0, lines[..=m].concat()));
        let reopened = part.open();
        assert_eq!(reopened.get(q.request_id.as_str()).unwrap().state, status);
        assert_eq!(
            checked(reopened.neuron_feature_record(&q)).is_some(),
            m == 3
        );
        drop(reopened);
        let bad = lines[..=m].concat();
        checked(fs::write(&part.0, &bad.as_bytes()[..bad.len() - 1]));
        assert!(DurableInferenceControl::open(&part.0, 2048).is_err());
    }
}
#[test]
fn joined_feature_refuses_incompatible_or_expired_and_duplicate_without_writes() {
    let f = Fixture::new();
    let mut fast = f.open();
    let q = request("no-enqueue");
    let mut wrong = runtime();
    wrong.model_manifest_digest = d("alternate");
    assert!(joined(&mut fast, &q, 100, wrong).is_err());
    assert!(joined(&mut fast, &q, 10, runtime()).is_err());
    assert!(fast.get(q.request_id.as_str()).is_none());
    assert!(checked(fs::read(&f.0)).is_empty());
    checked(joined(&mut fast, &q, 100, runtime()));
    let before = checked(fs::read(&f.0));
    assert_eq!(joined(&mut fast, &q, 100, runtime()), Err(Error::Conflict));
    assert_eq!(before, checked(fs::read(&f.0)));
}

#[test]
fn joined_feature_near_limit_keeps_reserved_response_space() {
    // Arithmetic unit case, not a claim that the fixture physically filled a disk.
    let f = Fixture::new();
    let mut c = f.open();
    let q = request("reserve-byte-bound");
    let previous = c.journal_bytes;
    c.journal_bytes = super::super::MAX_JOURNAL_BYTES - MAX_EVENT_BYTES as u64;
    assert_eq!(
        joined(&mut c, &q, 100, runtime()),
        Err(Error::CapacityExceeded)
    );
    assert!(c.get(q.request_id.as_str()).is_none());
    assert!(checked(fs::read(&f.0)).is_empty());
    c.journal_bytes = previous;
    checked(joined(&mut c, &q, 100, runtime()));
    assert_eq!(c.neuron.pending_receipt_bytes(), MAX_EVENT_BYTES as u64);
}
