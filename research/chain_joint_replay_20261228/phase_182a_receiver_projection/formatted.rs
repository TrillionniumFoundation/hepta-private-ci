
#[test]
#[ignore = "explicit 60-store receiver and recovery coverage"]
fn growth_receiver_grid_and_both_recovery_entries() {
    // Use the same two eligible histories for every local receiver.
    let cfg = settings();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2_and_workers(dir.path(), cfg.clone(), 1).unwrap()
    };
    let source = tempfile::tempdir().unwrap();
    let mut producer = open(&source);
    let genesis = cfg.genesis();
    let initial_packet = make(&producer, genesis, vec![]);
    let shared = admit(&mut producer, &initial_packet);
    let common = producer.growth_packet(shared).unwrap().encode().unwrap();
    let payee = public(100);
    let payer = public(0);
    let payment = transfer(&cfg, 0, 1, payee, 1000);
    let transaction = hash(b"tx-id", &[&payment]);
    let mut branch = |end: u64, at: u64| {
        let mut parent = shared;
        let mut frames = Vec::new();
        for height in 2..=end {
            let txs = if height == at {
                vec![payment.clone()]
            } else {
                vec![]
            };
            let packet = make(&producer, parent, txs);
            parent = producer.admit_growth(&packet, 100_000).unwrap();
            frames.push((parent, packet.encode().unwrap()));
        }
        frames
    };
    let a = branch(11, 2);
    let b = branch(10, 4);
    let q = [(transaction, a[0].0), (transaction, b[2].0)];
    let balance = |node: &Node, tip, account| {
        node.growth_account(tip, account)
            .unwrap()
            .map_or(0, |v| v.balance)
    };
    let paid = [
        balance(&producer, a[0].0, payer),
        balance(&producer, shared, payee) + 1000,
    ];
    let receive = |node: &mut Node, pin: Hash, body: &[u8]| {
        let active = node.active().unwrap();
        let packet = GrowthPacket::decode(body).unwrap();
        let id = node
            .admit_growth(&packet, crate::ingress::now().unwrap())
            .unwrap();
        assert_eq!(id, pin);
        assert_eq!(node.growth_packet(id).unwrap().encode().unwrap(), body);
        assert_eq!(node.active().unwrap(), active);
        id
    };
    let read = |node: &Node, tip: Hash, height: u64, side: usize, expected_generation: u64| {
        let writes = node.db.total_changes();
        let (head, generation) = node.active().unwrap();
        assert_eq!((head, generation), (tip, expected_generation));
        let now = crate::ingress::now().unwrap();
        node.check_observed_history(head, now).unwrap();
        let batch = node.confirmations(&q, now).unwrap();
        assert_eq!(batch.observations.len(), 2);
        let nonce = node.next_nonces(&[payer]).unwrap();
        assert_eq!(nonce, vec![2]);
        assert_eq!(batch.ancestry_checked, height);
        assert_eq!(batch.distinct_bodies_checked, 2);
        let reverse = node.confirmations(&[q[1], q[0]], now).unwrap();
        assert_eq!(reverse.observations.len(), 2);
        let balances = [balance(node, head, payer), balance(node, head, payee)];
        assert_eq!(balances, paid);
        for (i, row) in batch.observations.iter().enumerate() {
            let depth = (side == i).then_some(height - [2, 4][i]);
            assert_eq!(row.transaction, hex::encode(transaction));
            assert_eq!(json!(row), json!(reverse.observations[1 - i]));
            assert_eq!(row.included_block, hex::encode(q[i].1));
            assert_eq!(row.included_height, [2, 4][i]);
            assert_eq!(row.observed_height, height);
            assert_eq!(row.observed_tip, hex::encode(head));
            assert_eq!(row.observed_now, now);
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.depth, depth);
            assert_eq!(row.confirmed, depth.is_some_and(|d| d >= 6));
            assert_eq!(row.reorged, side != i);
            assert_eq!(row.work_delta.is_some(), side == i);
            assert!(!row.finalized && !row.execution_authority);
        }
        assert_eq!(node.db.total_changes(), writes);

        json!({"batch":batch,"balances":balances,"nonces":nonce})
    };
    // Each word visits a row or column of the 7 by 8 admission grid.
    // The two outer paths are shared. The central cut has 15 edges.
    let mut routes = Vec::new();
    for i in 0..=7 {
        routes.push(format!(
            "{}{}{}",
            "A".repeat(i),
            "B".repeat(8),
            "A".repeat(7 - i)
        ));
    }
    for j in 1..8 {
        routes.push(format!(
            "{}{}{}",
            "B".repeat(j),
            "A".repeat(7),
            "B".repeat(8 - j)
        ));
    }
    let mut edges = std::collections::BTreeSet::new();
    let mut runs = 0;
    for route in routes {
        for (cold_one, cold_two) in [(false, false), (false, true), (true, false), (true, true)] {
            let home = tempfile::tempdir().unwrap();
            let mut node = open(&home);
            receive(&mut node, shared, &common);
            assert_eq!(node.active().unwrap(), (genesis, 0));
            let mut trace = Vec::new();
            let (mut i, mut j) = (0, 0);
            let mut first = None;
            for step in route.bytes() {
                edges.insert((i, j, step));
                let (pin, body) = match step {
                    b'A' => {
                        i += 1;
                        &a[i - 1]
                    }
                    b'B' => {
                        j += 1;
                        &b[j - 1]
                    }
                    _ => unreachable!(),
                };
                let id = receive(&mut node, *pin, body);
                if first.is_none() && (i == 7 || j == 8) {
                    assert_eq!(
                        node.activate_observed(id, crate::ingress::now().unwrap())
                            .unwrap(),
                        id
                    );
                    first = Some(id);
                }
                let (tip, generation) = node.active().unwrap();
                assert_eq!(
                    (tip, generation),
                    (first.unwrap_or(genesis), u64::from(first.is_some()))
                );
                trace.push(json!([hex::encode(id), hex::encode(tip), generation]));
            }
            assert_eq!((i, j), (7, 8));
            let (head, height, side) = if route.ends_with('B') {
                (a[6].0, 8, 0)
            } else {
                (b[7].0, 9, 1)
            };
            assert_eq!(first, Some(head));
            let start = read(&node, head, height, side, 1);
            if cold_one {
                drop(node);
                node = open(&home);
            } else {
                assert_eq!(node.recover().unwrap(), b[7].0);
            }
            let after = 1 + u64::from(side == 0);
            let pending = read(&node, b[7].0, 9, 1, after);
            receive(&mut node, b[8].0, &b[8].1);
            assert_eq!(
                node.activate_observed(b[8].0, crate::ingress::now().unwrap())
                    .unwrap(),
                b[8].0
            );
            let confirmed = read(&node, b[8].0, 10, 1, after + 1);
            for (pin, body) in &a[7..] {
                receive(&mut node, *pin, body);
            }
            let held = read(&node, b[8].0, 10, 1, after + 1);
            if cold_two {
                drop(node);
                node = open(&home);
            } else {
                assert_eq!(node.recover().unwrap(), a[9].0);
            }
            let restored = read(&node, a[9].0, 11, 0, after + 2);
            drop(node);
            let last = open(&home);
            let reopened = read(&last, a[9].0, 11, 0, after + 2);
            let writes = last.db.total_changes();
            assert_eq!(
                last.growth_packet(shared).unwrap().encode().unwrap(),
                common
            );
            for (pin, body) in a.iter().chain(&b) {
                assert_eq!(&last.growth_packet(*pin).unwrap().encode().unwrap(), body);
            }
            assert_eq!(last.db.total_changes(), writes);
            let report = json!({"route":route,"cold":[cold_one,cold_two],"trace":trace,
            "views":[start,pending,confirmed,held,restored,reopened]});
            println!("PON_RECEIVER_GRID {report}");
            runs += 1;
        }
    }
    assert_eq!((runs, edges.len()), (60, 127));
}
