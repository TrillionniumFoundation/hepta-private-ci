
#[test]
fn growth_receivers_converge_after_opposite_admission_orders_and_restart() {
    // All receivers see the same encoded packets. The sender fixes the two
    // valid histories once. The only variables are order and recovery entry.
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
    };
    let read = |node: &Node, tip: Hash, height: u64, side: usize| {
        let writes = node.db.total_changes();
        let (head, generation) = node.active().unwrap();
        assert_eq!(head, tip);
        let now = crate::ingress::now().unwrap();
        node.check_observed_history(head, now).unwrap();
        let batch = node.confirmations(&q, now).unwrap();
        assert_eq!(batch.observations.len(), 2);
        assert_eq!(node.next_nonces(&[payer]).unwrap(), vec![2]);
        assert_eq!(
            [balance(node, head, payer), balance(node, head, payee)],
            paid
        );
        for (i, row) in batch.observations.iter().enumerate() {
            let depth = (side == i).then_some(height - [2, 4][i]);
            assert_eq!(row.transaction, hex::encode(transaction));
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
        let active = &batch.observations[side];
        json!({"height":height,"tip":hex::encode(head),"active":side,
            "depth":active.depth,"work":active.work_delta,"confirmed":active.confirmed,
            "included_block":active.included_block,"balances":paid,"nonce":2})
    };
    let mut consensus = None;
    for (b_first, cold) in [(false, false), (true, true), (false, true), (true, false)] {
        let home = tempfile::tempdir().unwrap();
        let mut node = open(&home);
        receive(&mut node, shared, &common);
        let (first, second) = if b_first {
            (&b[..8], &a[..7])
        } else {
            (&a[..7], &b[..8])
        };
        for (pin, body) in first {
            receive(&mut node, *pin, body);
        }
        let head = first.last().unwrap().0;
        assert_eq!(
            node.activate_observed(head, crate::ingress::now().unwrap())
                .unwrap(),
            head
        );
        for (pin, body) in second {
            receive(&mut node, *pin, body);
        }
        let initial = read(
            &node,
            head,
            if b_first { 9 } else { 8 },
            usize::from(b_first),
        );
        let before = node.active().unwrap().1;
        if cold {
            drop(node);
            node = open(&home);
        } else {
            assert_eq!(node.recover().unwrap(), b[7].0);
        }
        let pending = read(&node, b[7].0, 9, 1);
        let after = node.active().unwrap().1;
        assert_eq!(after, before + u64::from(!b_first));
        receive(&mut node, b[8].0, &b[8].1);
        assert_eq!(
            node.activate_observed(b[8].0, crate::ingress::now().unwrap())
                .unwrap(),
            b[8].0
        );
        let confirmed = read(&node, b[8].0, 10, 1);
        for (pin, body) in &a[7..] {
            receive(&mut node, *pin, body);
        }
        assert_eq!(read(&node, b[8].0, 10, 1), confirmed);
        if cold {
            assert_eq!(node.recover().unwrap(), a[9].0);
        } else {
            drop(node);
            node = open(&home);
        }
        let restored = read(&node, a[9].0, 11, 0);
        let end = node.active().unwrap().1;
        assert_eq!(end, after + 2);
        drop(node);
        let reopened = open(&home);
        assert_eq!(read(&reopened, a[9].0, 11, 0), restored);
        assert_eq!(reopened.active().unwrap().1, end);
        let business = json!([pending, confirmed, restored]);
        if let Some(prior) = &consensus {
            assert_eq!(prior, &business);
        } else {
            consensus = Some(business.clone());
        }
        let report = json!({"b_first":b_first,"cold_first":cold,"start":initial,
            "generations":[before,after,end],"business":business});
        println!("PON_RECEIVER_ORDER {report}");
    }
}
