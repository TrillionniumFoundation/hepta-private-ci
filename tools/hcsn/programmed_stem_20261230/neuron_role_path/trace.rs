use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
};
use codex_hepta_types::{
    AuthorityPosture, CellCapabilityProfileV1, CellDefinitionV2, CellPersistenceClassV1,
    CellRoleMetricProfileV1, CellRoleV1, CellUpdateModeV1, Digest32,
};
use std::time::Instant;

fn qread(art: &MemoryCellArtifactV1, x: &[i64]) -> Vec<i64> {
    assert_eq!(x.len(), 33);
    let q12: Vec<_> = x
        .iter()
        .map(|v| i16::try_from((v + 2048).div_euclid(4096)).unwrap())
        .collect();
    art.predict_q12(&q12).unwrap().logits_q24
}
fn err(a: &[i64], p: &[i64]) -> i64 {
    assert_eq!(a.len(), p.len());
    a.iter().zip(p).map(|(v, w)| (v - w).abs()).max().unwrap()
}
fn word(x: &[i64]) -> i32 {
    let y: Vec<_> = x
        .iter()
        .enumerate()
        .filter_map(|(i, v)| (*v > 0).then_some(i as i32))
        .collect();
    if y.len() == 1 { y[0] } else { -1 }
}

fn trial(c: &Capture, a: usize, b: usize, noise: f64) -> Trial {
    let seq = sequence(a, b, 12, 0, noise);
    let (label, row) = c.predict(&seq, 1);
    assert_eq!(label, b as i32);
    row
}
fn cal(c: &Capture, profile: &mut NeuronCalibrationProfileV1) -> Value {
    let mut pos = vec![];
    let mut neg = vec![];
    let mut mismatched = 0;
    let mut ood = 0;
    for a in 0..16 {
        for previous in 0..9 {
            let pred = trial(c, a, previous, 0.).1;
            for actual in 0..9 {
                let drive = trial(c, (a + 5) % 16, actual, 0.).1;
                let error = err(&drive, &pred);
                let loss = error * 1_000_000 / profile.zero_confidence_error_q24;
                let accepted = (1_000_000 - loss >= profile.minimum_confidence_ppm as i64)
                    && (error * 1_000_000 / profile.maximum_in_domain_error_q24
                        <= profile.maximum_ood_ppm as i64);
                let hit = word(&drive) == actual as i32;
                let record = (a, previous, actual, error, accepted, hit);
                if actual == previous {
                    pos.push(record);
                    mismatched += usize::from(!accepted || !hit || loss != 0);
                } else {
                    neg.push(record);
                    ood += usize::from(accepted);
                }
            }
        }
    }
    // Gate the exact one-bin ECE calculation: every in-domain confidence must equal 1.
    assert_eq!((pos.len(), neg.len(), mismatched, ood), (144, 1152, 0, 0));
    profile.measured_ece_ppm = (mismatched * 1_000_000 / pos.len()) as u32;
    profile.measured_false_acceptance_ppm = (ood * 1_000_000 / neg.len()) as u32;
    profile.calibration_artifact_digest = digest(&serde_json::to_vec(&pos).unwrap());
    profile.ood_artifact_digest = digest(&serde_json::to_vec(&neg).unwrap());
    json!({"in":pos.len(),"out":neg.len(),"ece_ppm":profile.measured_ece_ppm,"far_ppm":profile.measured_false_acceptance_ppm,
    "calibration":profile.calibration_artifact_digest.to_string(),"ood":profile.ood_artifact_digest.to_string()})
}

fn revised(c: &Capture, mut cfg: NeuronRuntimeConfigV1) -> (NeuronRuntimeConfigV1, Value) {
    let base = cfg.calibration.clone();
    let metrics = cal(c, &mut cfg.calibration);
    let mut equal = cfg.calibration.clone();
    equal.calibration_artifact_digest = base.calibration_artifact_digest;
    equal.ood_artifact_digest = base.ood_artifact_digest;
    assert_eq!(base, equal);
    cfg.model_id = id("research.memory.pair");
    cfg.config_id = id("research.memory.pair.config");
    cfg.input_feature_dimension = 66;
    cfg.encoder_digest = Digest32::of_parts(&[
        b"ordered.previous.current.v1",
        cfg.encoder_digest.as_array(),
    ]);
    cfg.runtime_digest = Digest32::of_parts(&[
        b"offline.paired.cpu.6b1c5f94",
        include_bytes!("trace.rs"),
        include_bytes!("role.rs"),
    ]);
    cfg.device_digest = digest(
        format!(
            "local-cpu.{}.{}",
            std::env::consts::OS,
            std::env::consts::ARCH
        )
        .as_bytes(),
    );
    cfg.model_manifest_digest = Digest32::of_parts(&[
        b"paired-q12.persistence.v1",
        cfg.weights_digest.as_array(),
        cfg.encoder_digest.as_array(),
        cfg.runtime_digest.as_array(),
    ]);
    (cfg, metrics)
}

struct Local<'a> {
    cfg: &'a NeuronRuntimeConfigV1,
    art: &'a MemoryCellArtifactV1,
    calls: usize,
    corrupt: bool,
}
impl NeuronInferenceControlPort for Local<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let start = Instant::now();
        let cfg = self.cfg;
        if r.generation != cfg.generation
            || r.model_id != cfg.model_id
            || r.encoder_digest != cfg.encoder_digest
            || r.head_digest != cfg.head_digest
            || r.weights_digest != self.art.digest()
            || r.expected_output_width != 10
            || r.feature_vector_q24.len() != 66
            || r.feature_vector_q24.iter().any(|v| v.abs() > Q)
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let prediction_q24 = qread(self.art, &r.feature_vector_q24[..33]);
        let drive_q24 = qread(self.art, &r.feature_vector_q24[33..]);
        let transient = 2 * 33
            + 8 * (self.art.hidden_width() + 1 + prediction_q24.capacity() + drive_q24.capacity());
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: cfg.model_id.clone(),
            model_manifest_digest: cfg.model_manifest_digest,
            weights_digest: self.art.digest(),
            tokenizer_digest: cfg.tokenizer_digest,
            preprocessor_digest: cfg.preprocessor_digest,
            quantization_digest: cfg.quantization_digest,
            runtime_digest: cfg.runtime_digest,
            device_digest: cfg.device_digest,
        };
        let mut receipt = build_neuron_feature_receipt_v1(
            r,
            runtime,
            NeuronFeatureObservationV1 {
                encoder_digest: cfg.encoder_digest,
                head_digest: self.art.head_digest(),
                drive_q24,
                prediction_q24,
                observed_memory_bytes: memory().len() as u64,
                transient_allocation_bytes: transient as u64,
                queue_age_micros: 0,
                latency_micros: start.elapsed().as_micros() as u64,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .unwrap();
        assert!(!receipt.authority.grants_any());
        if self.corrupt {
            receipt.prediction_q24[0] ^= 1;
        }
        Ok(receipt)
    }
}

fn resources(cfg: &NeuronRuntimeConfigV1, r: &NeuronRuntimeOutputV1) -> bool {
    let p = &cfg.resource_envelope;
    let v = &r.tick.resource_receipt;
    v.execution_micros <= p.p99_latency_micros
        && v.checkpoint_bytes <= p.checkpoint_bytes
        && v.transient_allocation_bytes <= p.transient_allocation_bytes
        && v.write_amplification_ppm <= p.write_amplification_ppm
}
fn rows(c: &Capture, raw: &[u8]) -> Vec<Trial> {
    assert_eq!(raw.len(), 221184);
    let sensor = sensor();
    let mut cases = vec![];
    for panel in raw.chunks_exact(36 * 64) {
        let x: Vec<_> = panel
            .chunks_exact(64)
            .skip(12)
            .map(|frame| encode_panel(&sensor, frame))
            .collect();
        cases.push(c.predict(&x, 1).1);
    }
    assert_eq!(cases.len(), 96);
    for a in 0..13 {
        for b in 0..10 {
            for k in 1..=15 {
                cases.push(trial(c, a, b, k as f64 / 100.));
            }
        }
    }
    for (a, b, n) in [
        (13, 4, 0.031),
        (14, 4, 0.073),
        (13, 6, 0.107),
        (15, 6, 0.061),
    ] {
        cases.push(trial(c, a, b, n));
    }
    assert_eq!(cases.len(), 2050);
    cases
}

fn execute(c: &Capture, raw: &[u8], sequence: &[Trial], paired: bool) -> Value {
    let source = Digest32::of_parts(&[
        b"research.pressure.v1",
        digest(&c.model.encode()).as_array(),
        sensor().manifest_digest().as_array(),
    ]);
    let (native, original, manifest) = host_config(&c.art, source, c.head.manifest_digest());
    let mut memory_port =
        MemoryCellModelPortV1::from_bytes(&memory(), &manifest, &original).unwrap();
    let (cfg, calibration) = if paired {
        revised(c, original.clone())
    } else {
        (original.clone(), Value::Null)
    };
    let mut subject = b"hepta.neuron.subject-scope.v1".to_vec();
    subject.extend_from_slice(&(b"research.subject".len() as u32).to_be_bytes());
    subject.extend_from_slice(b"research.subject");
    let journal_scope = JournalScope {
        scope_digest: digest(&subject),
        objective_digest: digest(b"research.observe"),
    };
    let file = |name: &str, new| {
        handle(
            &format!("{}.{name}", if paired { "forecast" } else { "reference" }),
            new,
        )
    };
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
    let stream: Vec<_> = sequence
        .iter()
        .flat_map(|(x, _)| x.iter().flat_map(|v| v.to_le_bytes()))
        .collect();
    let window = digest(&stream);
    let mut cell = paired.then(|| create_cell(native.clone(), cfg.clone(), window));
    let new_control = || Local {
        cfg: &cfg,
        art: &c.art,
        calls: 0,
        corrupt: false,
    };
    let mut controller = new_control();
    let mut cell_port = new_control();
    let mut prev = Digest32::ZERO;
    let mut prior = vec![0; 33];
    let mut forecast = qread(&c.art, &prior);
    let mut selected = vec![];
    let mut open = vec![];
    let mut sentinels = vec![];
    let mut former = vec![];
    let mut chain = vec![];
    let mut usable = 0;
    let mut safety = 0;
    let mut drift = 0;
    let mut resource_over = 0;
    let mut active = 0;
    for (i, (x, y)) in sequence.iter().enumerate() {
        let n = (i + 1) as u64;
        if n == 49 {
            let anchor = rt.current_anchor().unwrap().unwrap();
            assert_eq!(anchor.checkpoint_digest, prev);
            drop(rt);
            rt = NeuronRuntime::recover_bound_v2(
                file("0", false),
                file("binding", false),
                journal_scope,
                1024,
                binding(),
                anchor,
                witness(false),
            )
            .unwrap();
        }
        if n == 1025 || n == 2049 {
            rt.rollover(file(if n == 1025 { "1" } else { "2" }, true), 1024)
                .unwrap();
        }
        let input = if paired {
            [prior.as_slice(), x.as_slice()].concat()
        } else {
            x.clone()
        };
        let query = host_input(n, prev, &input);
        let before = rt.current_anchor().unwrap();
        assert!(matches!(
            rt.tick(&mut memory_port, query.clone()),
            Err(NeuronRuntimeError::MissingFinalUseAuthorization)
        ));
        assert_eq!(before, rt.current_anchor().unwrap());
        if n == 2048 && paired {
            let mut bad = new_control();
            bad.corrupt = true;
            let mut reject = InferenceControlModelPort::new(&mut bad);
            assert!(matches!(
                rt.tick_with_inference_control(&mut reject, query.clone()),
                Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
            ));
            let mut request = rt.model_request(&query).unwrap();
            request.generation = codex_hepta_types::Generation::new(2).unwrap();
            assert!(matches!(
                reject.execute(&request),
                Err(NeuronModelError::Rejected)
            ));
            assert_eq!(before, rt.current_anchor().unwrap());
            drift += 2;
        }
        let out = if paired {
            rt.tick_with_inference_control(
                &mut InferenceControlModelPort::new(&mut controller),
                query,
            )
            .unwrap()
        } else {
            rt.tick_reference_memory(&mut memory_port, query).unwrap()
        };
        let t = &out.tick;
        assert_eq!(prev, t.checkpoint_before);
        assert_eq!(t.abstain, out.signal.abstain);
        assert_eq!(t.ood_ppm, out.signal.ood_ppm);
        assert_eq!(out.signal.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(out.model_runtime.weights_digest, c.art.digest());
        let a = rt.current_anchor().unwrap().unwrap();
        assert_eq!((a.sequence, a.checkpoint_digest), (n, t.checkpoint_after));
        let e = if paired {
            err(y, &forecast)
        } else {
            y.iter().map(|v| v.abs()).max().unwrap()
        };
        assert_eq!(t.prediction_error_q24, e);
        let loss = (e * 1_000_000 / (16 * Q)) as u32;
        let inside = (2048..=2049).contains(&n);
        assert_eq!(
            (t.confidence_ppm, t.ood_ppm),
            if inside {
                (1_000_000 - loss, loss)
            } else {
                (0, 1_000_000)
            }
        );
        let budget = resources(&cfg, &out);
        resource_over += usize::from(!budget);
        assert!(t.resource_receipt.saturation_count <= 256);
        assert_eq!(t.abstain, !inside || loss > 0 || !budget);
        let expected = word(y);
        let matches: Vec<_> = y
            .iter()
            .enumerate()
            .filter_map(|(j, z)| (*z > 0).then_some(j as u32))
            .collect();
        assert_eq!(t.active_indices, matches);
        if !t.abstain {
            open.push((n, expected));
        }
        if n <= 96 {
            chain.extend_from_slice(t.activation_digest.as_array());
            former.push((expected, e, loss));
            usable += usize::from(loss == 0);
            safety += usize::from(t.abstain);
            active += usize::from(!matches.is_empty());
        }
        let vote = cell
            .as_mut()
            .map(|(def, owner)| commit_one(def, owner, &mut cell_port, window, n, &input, &out));
        if let Some(index) = vote {
            assert_eq!(index, if t.abstain { 9 } else { expected as usize });
            if index < 9 {
                selected.push((n, index));
            }
        }
        if n >= 2047 {
            sentinels.push(json!([
                n,
                expected,
                e,
                t.confidence_ppm,
                t.ood_ppm,
                t.abstain,
                vote
            ]));
        }
        prior = x.clone();
        forecast = y.clone();
        prev = t.checkpoint_after;
    }
    drop(rt);
    let mut verified = NeuronRuntime::recover_bound_chain_root_v2(
        file("0", false),
        file("binding", false),
        journal_scope,
        1024,
        binding(),
        witness(false),
    )
    .unwrap();
    for name in ["1", "2"] {
        verified
            .recover_next_segment(file(name, false), 1024)
            .unwrap();
    }
    assert_eq!(
        verified
            .current_anchor()
            .unwrap()
            .unwrap()
            .checkpoint_digest,
        prev
    );
    assert_eq!(resource_over, 0);
    assert_eq!(safety, 96);
    assert_eq!(controller.calls, if paired { 2050 } else { 0 });
    assert_eq!(cell_port.calls, controller.calls);
    if paired {
        assert_eq!(selected, vec![(2048, 4)]);
        assert_eq!(open, vec![(2048, 4)]);
    } else {
        assert!(selected.is_empty() && open.is_empty());
    }
    json!({"calibration":calibration,"weights":cfg.weights_digest.to_string(),"manifest":cfg.model_manifest_digest.to_string(),
    "input":digest(raw).to_string(),"stream":window.to_string(),"binding":binding().tuple_digest().to_string(),
    "old96":{"active":active,"all_abstentions":safety,"would_pass_error_only":usable,"chain":digest(&chain).to_string(),"details":former},
    "ticks":sequence.len(),"generic_denials":sequence.len(),"resource_failures":resource_over,"corrupt_or_stale":drift,
    "rollovers":2,"recoveries":2,"signal_non_abstain":open,"role_non_abstain":selected,"committed_role_steps":cell_port.calls,
    "sentinels":sentinels,"authority":"DENY_ALL","external_actions":0})
}
pub fn run() {
    let mut raw = vec![];
    std::io::stdin().take(221185).read_to_end(&mut raw).unwrap();
    let c = Capture {
        model: Model::decode(&Model::from_parameters(parameters(ALPHA)).unwrap().encode()).unwrap(),
        head: stem(),
        art: MemoryCellArtifactV1::from_bytes(&memory()).unwrap(),
    };
    let records = rows(&c, &raw);
    let reference = execute(&c, &raw, &records, false);
    let forecast = execute(&c, &raw, &records, true);
    println!(
        "{}",
        json!({"reference":reference,"forecast":forecast,"authority":"DENY_ALL","external_actions":0})
    );
}
