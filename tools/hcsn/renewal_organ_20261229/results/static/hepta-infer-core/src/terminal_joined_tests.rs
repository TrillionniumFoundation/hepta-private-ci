#[test]
fn static_group_terminal_reopens_exact_serial_and_parked_feature_prefix() {
    let a = Fixture::new();
    let b = Fixture::new();
    let q = request("terminal-agreement");
    let id = q.request_id.as_str();
    let expected;
    {
        let mut c = a.open();
        checked(joined(&mut c, &q, 100, runtime()));
        expected = checked(c.record_neuron_feature_observation(&q, runtime(), observation(&q)));
        let row = c.get(id).unwrap().clone();
        let t = super::super::TerminalObservation {
            request_id: id.into(),
            reservation_id: row.reservation.unwrap().reservation_id,
            worker_id: "worker".into(),
            worker_generation: 1,
            model_digest: row.request.model_digest,
            payload_digest: row.request.payload_digest,
            terminal_observed: true,
            terminal_status: Some(RequestState::Completed),
            output_digest: Some(expected.output_digest.to_string()),
            consumed_tokens: 0,
            usage_units: 1,
        };
        checked(c.settle(id, row.revision, expected.receipt_digest.to_string(), t));
    }
    {
        let mut c = b.open();
        checked(joined(&mut c, &q, 100, runtime()));
        assert_eq!(
            checked(c.settle_feature_group_fixture(&q, runtime(), observation(&q), 1)),
            expected
        );
    }
    let bytes = checked(fs::read_to_string(&a.0));
    assert_eq!(bytes, checked(fs::read_to_string(&b.0)));
    let lines: Vec<_> = bytes.split_inclusive('\n').collect();
    assert_eq!(lines.len(), 6);
    for n in 4..=6 {
        let f = Fixture::new();
        let prefix = lines[..n].concat();
        checked(fs::write(&f.0, &prefix));
        let c = f.open();
        let row = c.get(id).unwrap();
        let saved = checked(c.neuron_feature_record(&q)).unwrap();
        assert_eq!(
            row.state,
            if n == 6 {
                RequestState::Completed
            } else {
                RequestState::Assigned
            }
        );
        assert_eq!(row.usage_units, u64::from(n == 6));
        assert_eq!(
            saved.receipt.as_ref(),
            if n >= 5 { Some(&expected) } else { None }
        );
        drop(c);
        checked(fs::write(&f.0, &prefix.as_bytes()[..prefix.len() - 1]));
        assert!(DurableInferenceControl::open(&f.0, 2048).is_err());
    }
}
#[test]
fn static_group_terminal_refuses_bad_binding_bad_output_over_budget_and_non_live() {
    let f = Fixture::new();
    let mut c = f.open();
    let q = request("terminal-guards");
    let id = q.request_id.as_str();
    checked(joined(&mut c, &q, 100, runtime()));
    let bytes = checked(fs::read(&f.0));
    for units in [0, 2] {
        assert_eq!(
            c.settle_feature_group_fixture(&q, runtime(), observation(&q), units),
            Err(Error::UsageExceeded)
        );
    }
    let mut wrong = runtime();
    wrong.device_digest = d("other");
    assert!(
        c.settle_feature_group_fixture(&q, wrong, observation(&q), 1)
            .is_err()
    );
    let mut obs = observation(&q);
    obs.drive_q24.clear();
    assert!(
        c.settle_feature_group_fixture(&q, runtime(), obs, 1)
            .is_err()
    );
    let mut obs = observation(&q);
    obs.status = NeuronFeatureTerminalStatusV1::Indeterminate;
    assert!(
        c.settle_feature_group_fixture(&q, runtime(), obs, 1)
            .is_err()
    );
    assert_eq!(bytes, checked(fs::read(&f.0)));
    let rev = c.get(id).unwrap().revision;
    checked(c.cancel(id, rev));
    let bytes = checked(fs::read(&f.0));
    assert!(
        c.settle_feature_group_fixture(&q, runtime(), observation(&q), 1)
            .is_err()
    );
    assert_eq!(bytes, checked(fs::read(&f.0)));
}
