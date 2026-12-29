fn growth_receiver_observes_confirmation_across_retarget_and_reopen() {
    use std::time::{Instant, SystemTime, UNIX_EPOCH};

    let cfg = settings();
    let sender_dir = tempfile::tempdir().unwrap();
    let receiver_dir = tempfile::tempdir().unwrap();
    let mut sender =
        Node::open_with_permanent_account_growth_v2(sender_dir.path(), cfg.clone()).unwrap();
    let open =
        || Node::open_with_permanent_account_growth_v2(receiver_dir.path(), cfg.clone()).unwrap();
    let mut receiver = open();
    let transfer = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transfer]);
    let mut tip = cfg.genesis();
    let mut included = tip;
    let mut observed = Vec::new();
    let mut first_confirmation = None;
    let origin = Instant::now();
    // Bracket each local wall reading with two monotonic samples. Protocol
    // seconds below are fixture inputs and cannot calibrate a system clock.
    let stamp = || {
        let lo = origin.elapsed().as_nanos();
        let wall = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        let hi = origin.elapsed().as_nanos();
        [
            u64::try_from(lo).unwrap(),
            u64::try_from(wall.as_nanos()).unwrap(),
            u64::try_from(hi).unwrap(),
        ]
    };
    for height in 1..=55_u64 {
        let (now, packet) = growth_receiver_fixture_packet(&sender, tip, height, &transfer);
        let id = sender.admit_growth(&packet, now).unwrap();
        let header = &packet.header.ledger;
        assert_eq!(header.height, height);
        assert_eq!(header.parent, tip);
        assert_eq!(header.timestamp, now);
        assert_eq!(receiver.growth_expected_target(tip).unwrap(), header.target);
        let bytes = packet.encode().unwrap();
        // Local byte handoff. The receiver has a different persistent store.
        let ready = stamp();
        let received = GrowthPacket::decode(&bytes).unwrap();
        let decoded = stamp();
        let admitted = receiver.admit_growth(&received, now).unwrap();
        let stored = stamp();
        assert_eq!(admitted, id);
        assert_eq!(receiver.active().unwrap(), (tip, height - 1));
        assert_eq!(receiver.growth_packet(id).unwrap().encode().unwrap(), bytes);
        let before_activation = stamp();
        assert_eq!(receiver.activate_observed(id, now).unwrap(), id);
        let active = stamp();
        assert_eq!(receiver.active().unwrap(), (id, height));
        assert_eq!(
            sender.record(id).unwrap().work.bytes(),
            receiver.record(id).unwrap().work.bytes()
        );
        if height == 31 {
            included = id;
        }
        let query = |node: &Node| {
            if height < 31 {
                return serde_json::Value::Null;
            }
            let value = node.confirmation(member, included, now).unwrap();
            assert_eq!(value.depth, Some(height - 31));
            assert!(!value.reorged && !value.finalized && !value.execution_authority);
            let delta = node
                .record(id)
                .unwrap()
                .work
                .checked_sub(node.record(included).unwrap().work)
                .unwrap();
            assert_eq!(value.work_delta, Some(hex::encode(delta.bytes())));
            serde_json::to_value(value).unwrap()
        };
        let view = query(&receiver);
        if height == 37 {
            assert_eq!(view["confirmed"], false);
        }
        if view["confirmed"] == true {
            first_confirmation.get_or_insert(height);
        }
        let recovery = if matches!(height, 15 | 16 | 31 | 32 | 37 | 48 | 55) {
            receiver.check_observed_history(id, now).unwrap();
            let start = stamp();
            drop(receiver);
            receiver = open();
            let reopened = stamp();
            assert_eq!(receiver.active().unwrap(), (id, height));
            receiver.check_observed_history(id, now).unwrap();
            assert_eq!(query(&receiver), view);
            Some([start, reopened, stamp()])
        } else {
            None
        };
        observed.push(json!({
            "height": height, "now": now, "tip": hex::encode(id), "parent": hex::encode(tip),
            "bytes": bytes.len(), "target": hex::encode(header.target),
            "work": hex::encode(receiver.record(id).unwrap().work.bytes()),
            "marks": [ready, decoded, stored, before_activation, active],
            "reopen": recovery, "view": view,
        }));
        tip = id;
    }
    let first = first_confirmation.unwrap();
    assert!(first > 37);
    let data = json!({
        "schema": "growth-local-receiver-clock-v1", "first": first,
        "transaction": hex::encode(member), "observed": observed,
    });
    println!("PON_LOCAL_RECEIVER_CLOCK {data}");
}

