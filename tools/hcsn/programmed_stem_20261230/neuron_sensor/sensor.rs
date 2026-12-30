// Real benchmark bytes have already been reduced to a bounded four-coordinate
// host observation. No label column, sample answer or test outcome enters Rust.
type Observation = [i16; 4];
fn read_observation(buf: &[u8]) -> Observation {
    assert_eq!(buf.len(), 8);
    std::array::from_fn(|i| {
        let a = i16::from_le_bytes(buf[i * 2..i * 2 + 2].try_into().unwrap());
        assert!((900..=1000).contains(&(a as i32).abs()));
        a
    })
}

fn sense(c: &Capture, previous: Option<Observation>, current: Observation) -> (Trial, [u64; 8]) {
    let mut inputs = vec![];
    for column in [previous, Some(current)] {
        for t in 0..12 {
            let row = std::array::from_fn(|j| {
                if j == 4 {
                    sign(t, 0)
                } else {
                    column.map_or(0., |v| v[j] as f64 / 1000.)
                }
            });
            inputs.push(row);
        }
    }
    inputs.push([0.; 5]);
    let features = c.model.forward(&inputs, TraceMode::Omit).unwrap().features;
    let x = project(&c.head, &features);
    let y = qread(&c.art, &x);
    ((x, y), features.map(f64::to_bits))
}

fn lanes(raw: &[u8], sensor_id: u8, index: u8, c: &Capture) -> Value {
    assert!(sensor_id < 2 && index < 3 && raw.len() == 2050 * 8);
    let scope_key = format!("offline.sensor.v1.{sensor_id}.{index}");
    let source = Digest32::of_parts(&[
        scope_key.as_bytes(),
        digest(&c.model.encode()).as_array(),
        include_bytes!("sensor.rs"),
        include_bytes!("sensor.py"),
    ]);
    let (native, baseline, manifest) = host_config(&c.art, source, c.head.manifest_digest());
    let mut denied = MemoryCellModelPortV1::from_bytes(&memory(), &manifest, &baseline).unwrap();
    let (cfg, calibration) = revised(c, baseline);
    let subject = id(&scope_key);
    let mut identity = b"hepta.neuron.subject-scope.v1".to_vec();
    identity.extend_from_slice(&(scope_key.len() as u32).to_be_bytes());
    identity.extend_from_slice(scope_key.as_bytes());
    let journal_scope = JournalScope {
        scope_digest: digest(&identity),
        objective_digest: digest(b"research.observe"),
    };
    let file = |name: &str, new| handle(&format!("sensor.{name}"), new);
    let witness = |new| {
        FileAnchorWitnessStore::open(file("witness", new), journal_scope, gen1(), 4096).unwrap()
    };
    let binding = || NeuronRuntimeBindingV2::new(native.clone(), cfg.clone()).unwrap();
    let mut rt = NeuronRuntime::bootstrap_bound_v2(
        file("0", true),
        file("binding", true),
        journal_scope,
        1024,
        binding(),
        witness(true),
    )
    .unwrap();
    let (def, mut owner) = create_cell(native.clone(), cfg.clone(), source);
    let control = || Local {
        cfg: &cfg,
        art: &c.art,
        calls: 0,
        corrupt: false,
    };
    let mut backend = control();
    let mut role = control();
    let mut prev = Digest32::ZERO;
    let mut prior = None;
    let mut feature = vec![0; 33];
    let mut audits = vec![];
    let mut activation = vec![];
    let mut readouts = vec![];
    let mut votes = vec![];
    let mut rejected = 0;
    let mut resource_failures = 0;
    let mut evidence = vec![];
    for (i, packet) in raw.chunks_exact(8).enumerate() {
        let n = i as u64 + 1;
        if n == 1025 || n == 2049 {
            rt.rollover(file(if n == 1025 { "1" } else { "2" }, true), 1024)
                .unwrap();
        }
        if n == 1 || n % 8 == 2 {
            prior = None;
            feature.fill(0);
        }
        let prediction = qread(&c.art, &feature);
        let current = read_observation(packet);
        let ((x, y), bits) = sense(c, prior, current);
        let combined = [feature.as_slice(), x.as_slice()].concat();
        let mut req = host_input(n, prev, &combined);
        req.subject_id = subject.clone();
        let before = rt.current_anchor().unwrap();
        assert!(matches!(
            rt.tick(&mut denied, req.clone()),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        assert_eq!(rt.current_anchor().unwrap(), before);
        let out = rt
            .tick_with_inference_control(&mut InferenceControlModelPort::new(&mut backend), req)
            .unwrap();
        let tick = &out.tick;
        assert_eq!(tick.checkpoint_before, prev);
        prev = tick.checkpoint_after;
        let anchor = rt.current_anchor().unwrap().unwrap();
        assert_eq!((anchor.sequence, anchor.checkpoint_digest), (n, prev));
        assert_eq!(out.signal.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(tick.abstain, out.signal.abstain);
        assert_eq!(tick.prediction_error_q24, err(&y, &prediction));
        assert!(y.iter().map(|x| x.abs()).max().unwrap() >= 2 * Q);
        let budget = resources(&cfg, &out);
        resource_failures += usize::from(!budget);
        assert!(tick.resource_receipt.saturation_count <= 256);
        let loss = (tick.prediction_error_q24 * 1_000_000 / (16 * Q)) as u32;
        let score = if (2048..=2049).contains(&n) {
            loss
        } else {
            1_000_000
        };
        assert_eq!(
            (tick.confidence_ppm, tick.ood_ppm),
            (1_000_000 - score, score)
        );
        assert_eq!(tick.abstain, !budget || score > 0);
        let selected = commit_one(&def, &mut owner, &mut role, source, n, &combined, &out);
        if !tick.abstain {
            readouts.push((n, word(&y)));
        }
        if selected != 9 {
            votes.push((n, selected));
        }
        if tick.abstain {
            rejected += 1;
        }
        activation.extend_from_slice(tick.activation_digest.as_array());
        evidence.push([word(&y) as i64, tick.prediction_error_q24, selected as i64]);
        if n >= 2046 {
            let q12: Vec<_> = x.iter().map(|z| (z + 2048).div_euclid(4096)).collect();
            let hidden: Vec<_> = (0..4)
                .map(|j| (48_i64 * q12[j]).clamp(-4096, 4096))
                .collect();
            audits.push(json!({"n":n,"previous":prior,"current":current,"features_f64_bits":bits,
                "input_q24":combined,"current_q12":q12,"hidden_q12":hidden,
                "prediction_q24":prediction,"drive_q24":y,"spikes_q24":out.signal.signals_q24,
                "error":tick.prediction_error_q24,"confidence":tick.confidence_ppm,"ood":tick.ood_ppm,
                "abstain":tick.abstain,"active":tick.active_indices,"selected":selected,
                "before":tick.checkpoint_before.to_string(),"after":tick.checkpoint_after.to_string(),
                "activation":tick.activation_digest.to_string()}));
        }
        feature = x;
        prior = Some(current);
    }
    drop(rt);
    let mut restored = NeuronRuntime::recover_bound_chain_root_v2(
        file("0", false),
        file("binding", false),
        journal_scope,
        1024,
        binding(),
        witness(false),
    )
    .unwrap();
    for name in ["1", "2"] {
        restored
            .recover_next_segment(file(name, false), 1024)
            .unwrap();
    }
    assert_eq!(
        restored
            .current_anchor()
            .unwrap()
            .unwrap()
            .checkpoint_digest,
        prev
    );
    assert_eq!(backend.calls, 2050);
    assert_eq!(role.calls, 2050);
    assert_eq!(resource_failures, 0);
    json!({"source":sensor_id,"slot":index,"raw_codes":digest(raw).to_string(),
           "model":cfg.model_manifest_digest.to_string(),"weights":cfg.weights_digest.to_string(),
           "binding":binding().tuple_digest().to_string(),"calibration":calibration,
           "ticks":backend.calls,"commits":role.calls,"generic_denials":2050,"resource_failures":resource_failures,
           "abstentions":rejected,"readouts":readouts,"role":votes,"window":audits,
           "signal_chain":digest(&activation).to_string(),
           "evidence":digest(&serde_json::to_vec(&evidence).unwrap()).to_string(),
           "authority":"DENY_ALL","external_actions":0})
}

pub fn from_sensor() {
    let c = Capture {
        model: Model::decode(&Model::from_parameters(parameters(ALPHA)).unwrap().encode()).unwrap(),
        head: stem(),
        art: MemoryCellArtifactV1::from_bytes(&memory()).unwrap(),
    };
    let mut bytes = vec![];
    std::io::stdin()
        .take(300000)
        .read_to_end(&mut bytes)
        .unwrap();
    assert!(bytes.len() >= 3 && bytes[1] < 2);
    let payload = &bytes[3..];
    if bytes[0] == 0 {
        println!("{}", lanes(payload, bytes[1], bytes[2], &c));
    } else {
        assert!(bytes[0] == 1 && bytes[2] == 0);
        let n = if bytes[1] == 0 { 3498 } else { 1797 };
        assert_eq!(payload.len(), 64 * n);
        let mut result = vec![];
        for row in payload.chunks_exact(64) {
            let mut previous = None;
            let mut last = qread(&c.art, &vec![0; 33]);
            let mut outputs = vec![];
            for packet in row.chunks_exact(8) {
                let current = read_observation(packet);
                let ((_, drive), _) = sense(&c, previous, current);
                let delta = err(&drive, &last);
                assert!(drive.iter().map(|x| x.abs()).max().unwrap() >= 2 * Q);
                outputs.push((word(&drive), delta));
                previous = Some(current);
                last = drive;
            }
            result.push(outputs);
        }
        println!("{}", serde_json::to_string(&result).unwrap());
    }
}
