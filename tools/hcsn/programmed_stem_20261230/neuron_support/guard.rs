// Four score operators and all class comparisons run as serialized native HMCELL3 cells.
const PERCEPT_BYTES: &[u8] = include_bytes!("perception.bin");
const SIZES: [usize; 10] = [12, 35, 18, 18, 24, 18, 18, 24, 24, 24];
const SCAN: usize = 66;
type InputFrame = [i64; SCAN];
struct Vision {
    cells: Vec<MemoryCellArtifactV1>,
    final_head: Capture,
    weights: Digest32,
}

fn reveal(i: usize) -> usize {
    (3 * (i % 8) + 5 * (i / 8)) % 8 + 1
}
fn checked(x: &[i64]) -> bool {
    if x.len() != SCAN
        || !(1..=8).contains(&(x[64] / (Q / 8)))
        || x[64] % (Q / 8) != 0
        || ![0, Q].contains(&x[65])
    {
        return false;
    }
    let phase = (x[64] / (Q / 8)) as usize;
    if (phase == 1 && x[65] != Q) || (phase != 1 && phase != 8 && x[65] != 0) {
        return false;
    }
    x[..64]
        .iter()
        .enumerate()
        .all(|(i, t)| (0..=Q).contains(t) && *t % (Q / 16) == 0 && (reveal(i) <= phase || *t == 0))
}
fn from_bytes_frame(raw: &[u8]) -> InputFrame {
    assert!(raw.len() == 66 && raw[65] <= 1);
    let x = std::array::from_fn(|i| {
        i64::from(raw[i])
            * if i == 64 {
                Q / 8
            } else if i == 65 {
                Q
            } else {
                Q / 16
            }
    });
    assert!(checked(&x));
    x
}

#[derive(Clone, PartialEq)]
struct Ballot {
    valid: u32,
    flags: u32,
    stats: [i64; 4],
    top: [i64; 3],
    arms: [u32; 4],
    agree: u32,
    majority: u32,
    channel: Observation,
    scores: Vec<Vec<i64>>,
}
impl Ballot {
    fn view(&self) -> Value {
        json!({"arms":self.arms,"unanimous":self.agree,"majority":self.majority,
            "channel":self.channel,"pooled":self.scores,"admitted":self.valid,"support":self.flags,"stats":self.stats,"scores":self.top})
    }
}

impl Vision {
    fn new() -> Self {
        let mut tail = PERCEPT_BYTES;
        let mut cells = vec![];
        while !tail.is_empty() {
            let n = u32::from_le_bytes(tail[..4].try_into().unwrap()) as usize;
            let b = &tail[4..4 + n];
            let a = MemoryCellArtifactV1::from_bytes(b).unwrap();
            assert_eq!(a.digest(), digest(b));
            cells.push(a);
            tail = &tail[4 + n..];
        }
        assert_eq!(cells.len(), 48);
        assert_eq!(SIZES.iter().sum::<usize>(), 215);
        let final_head = Capture {
            model: Model::decode(&Model::from_parameters(parameters(ALPHA)).unwrap().encode())
                .unwrap(),
            head: stem(),
            art: MemoryCellArtifactV1::from_bytes(&memory()).unwrap(),
        };
        let weights = Digest32::of_parts(&[
            b"optical.support-network.v1",
            PERCEPT_BYTES,
            &memory(),
            &final_head.model.encode(),
            final_head.head.manifest_digest().as_array(),
        ]);
        Self {
            cells,
            final_head,
            weights,
        }
    }

    // A learned-label-free tournament. Each comparison bit comes from the same HMCELL3.
    fn compare(&self, pairs: &[(i64, i64)]) -> Vec<usize> {
        let mut result = vec![];
        for group in pairs.chunks(16) {
            let mut input = [0i16; 64];
            for (i, (a, b)) in group.iter().enumerate() {
                for (j, t) in [a, b].into_iter().enumerate() {
                    let p = 4 * i + 2 * j;
                    input[p] = t.div_euclid(1024).try_into().unwrap();
                    input[p + 1] = t.rem_euclid(1024).try_into().unwrap();
                }
            }
            let y = self.cells[28].predict_q12(&input).unwrap().value;
            for i in 0..group.len() {
                result.push(((y >> i) & 1) as usize);
            }
        }
        result
    }
    fn classify(&self, mode: usize, input: &[i16]) -> (u32, Vec<i64>) {
        let mut pool = Vec::with_capacity(215);
        let start = if mode < 4 {
            mode * 7
        } else {
            33 + (mode - 4) * 7
        };
        for cell in &self.cells[start..start + 7] {
            for v in cell.predict_q12(input).unwrap().logits_q24 {
                assert!(v % 4096 == 0 && v.abs() <= 4096 * 442368);
                pool.push(v / 4096);
            }
        }
        assert_eq!(pool.len(), 215);
        // Route by the comparison bits, never classify by a host-side maximum.
        let mut widths = SIZES;
        while pool.len() > 10 {
            let mut at = 0;
            let mut pairs = vec![];
            for &n in &widths {
                for j in 0..n / 2 {
                    pairs.push((pool[at + 2 * j], pool[at + 2 * j + 1]));
                }
                at += n;
            }
            let decisions = self.compare(&pairs);
            let (mut index, mut start) = (0, 0);
            let mut next = Vec::with_capacity(pool.len());
            for n in &mut widths {
                for j in 0..*n / 2 {
                    next.push(pool[start + 2 * j + 1 - decisions[index]]);
                    index += 1;
                }
                if *n % 2 != 0 {
                    next.push(pool[start + *n - 1]);
                }
                start += *n;
                *n = (*n + 1) / 2;
            }
            assert_eq!(index, decisions.len());
            pool = next;
        }
        let mut pairs = vec![];
        for a in 0..10 {
            for b in a + 1..10 {
                pairs.push((pool[a], pool[b]));
            }
        }
        let votes: Vec<i16> = self
            .compare(&pairs)
            .into_iter()
            .map(|v| if v == 1 { 4096 } else { -4096 })
            .collect();
        let ten = self.cells[29].predict_q12(&votes).unwrap().value;
        assert_eq!(ten.count_ones(), 1);
        (ten, pool)
    }
    fn observe(&self, x: &[i64], phase: usize) -> Ballot {
        let mut masked = [0i16; 72];
        for i in 0..64 {
            if reveal(i) <= phase {
                masked[i] = (x[i] / 4096) as i16;
            }
        }
        masked[64..64 + phase].fill(4096);
        let mut arms = [0u32; 4];
        let mut scores = vec![];
        let mut input = [0i16; 40];
        for mode in 0..4 {
            let (bits, pool) = self.classify(mode, &masked);
            scores.push(pool);
            arms[mode] = bits;
            for j in 0..10 {
                input[10 * mode + j] = (((bits >> j) & 1) * 4096) as i16;
            }
        }
        let vote = self.cells[30].predict_q12(&input).unwrap().value;
        let agree = vote & 1023;
        let majority = vote >> 10;
        assert!(agree.count_ones() <= 1 && majority.count_ones() <= 1);
        let summaries = self.cells[32]
            .predict_q12(&masked[..64])
            .unwrap()
            .logits_q24;
        let stats: [i64; 4] = std::array::from_fn(|i| {
            assert_eq!(summaries[i] % 256, 0);
            summaries[i] / 256
        });
        let mut top = [0_i64; 3];
        top[0] = scores[0][arms[0].trailing_zeros() as usize];
        for i in 1..3 {
            let (bit, values) = self.classify(i + 3, &masked);
            top[i] = values[bit.trailing_zeros() as usize];
        }
        let support = self.compare(&[
            (stats[1], 64),
            (stats[2], 8),
            (stats[3], 8),
            (2 * top[0], stats[0]),
            (top[0] - 1, top[1]),
            (top[0] - 1, top[2]),
        ]);
        let flags = support
            .iter()
            .enumerate()
            .map(|(j, n)| (*n as u32) << j)
            .sum::<u32>();
        let gate: [i16; 16] = std::array::from_fn(|k| {
            if k < 10 {
                (((agree >> k) & 1) * 4096) as i16
            } else {
                (4096 * support[k - 10]) as i16
            }
        });
        let valid = self.cells[47].predict_q12(&gate).unwrap().value;
        let selected: [i16; 10] = std::array::from_fn(|k| (((valid >> k) & 1) * 4096) as i16);
        let code = self.cells[31].predict_q12(&selected).unwrap();
        let channel = std::array::from_fn(|k| (950 * code.logits_q24[k] / Q).try_into().unwrap());
        assert!(channel.iter().all(|v: &i16| v.abs() == 950));
        Ballot {
            arms,
            agree,
            majority,
            valid,
            flags,
            stats,
            top,
            channel,
            scores,
        }
    }
}
#[derive(Clone, PartialEq)]
struct Internal {
    current: Ballot,
    earlier: Option<Observation>,
    vector: Vec<i64>,
    prev: Vec<i64>,
    y: Vec<i64>,
    prediction: Vec<i64>,
    features: [u64; 8],
}
impl Vision {
    fn infer(&self, x: &[i64]) -> Internal {
        assert!(checked(x));
        let n = (x[64] / (Q / 8)) as usize;
        let previous = if x[65] != 0 {
            None
        } else {
            Some(self.observe(x, n - 1).channel)
        };
        let current = self.observe(x, n);
        let ((vector, y), features) = sense(&self.final_head, previous, current.channel);
        let prev = if let Some(first) = previous {
            let before = if n > 2 {
                Some(self.observe(x, n - 2).channel)
            } else {
                None
            };
            sense(&self.final_head, before, first).0.0
        } else {
            vec![0; 33]
        };
        let prediction = qread(&self.final_head.art, &prev);
        Internal {
            current,
            earlier: previous,
            vector,
            prev,
            y,
            prediction,
            features,
        }
    }
    fn storage(&self) -> usize {
        PERCEPT_BYTES.len()
            + self.final_head.model.encode().len()
            + memory().len()
            + (32 * 8 + 32) * 8
    }
}
struct PixelPort<'a> {
    vision: &'a Vision,
    cfg: &'a NeuronRuntimeConfigV1,
    calls: usize,
    trace: Option<Internal>,
}
impl NeuronInferenceControlPort for PixelPort<'_> {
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
            || r.weights_digest != self.vision.weights
            || r.expected_output_width != 10
            || !checked(&r.feature_vector_q24)
        {
            return Err(NeuronModelError::Rejected);
        }
        self.calls += 1;
        let x = self.vision.infer(&r.feature_vector_q24);
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: cfg.model_id.clone(),
            model_manifest_digest: cfg.model_manifest_digest,
            weights_digest: self.vision.weights,
            tokenizer_digest: cfg.tokenizer_digest,
            preprocessor_digest: cfg.preprocessor_digest,
            quantization_digest: cfg.quantization_digest,
            runtime_digest: cfg.runtime_digest,
            device_digest: cfg.device_digest,
        };
        let obs = NeuronFeatureObservationV1 {
            encoder_digest: cfg.encoder_digest,
            head_digest: self.vision.final_head.art.head_digest(),
            drive_q24: x.y.clone(),
            prediction_q24: x.prediction.clone(),
            observed_memory_bytes: self.vision.storage() as u64,
            // Charge a fixed reservation for both transient arrays and previous trace.
            transient_allocation_bytes: 131072,
            queue_age_micros: 0,
            latency_micros: start.elapsed().as_micros() as u64,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = build_neuron_feature_receipt_v1(r, runtime, obs).unwrap();
        assert!(!receipt.authority.grants_any());
        self.trace = Some(x);
        Ok(receipt)
    }
}
fn wire(
    v: &Vision,
    source: Digest32,
) -> (
    SparseConfig,
    NeuronRuntimeConfigV1,
    MemoryCellModelPortV1,
    Value,
) {
    let c = &v.final_head;
    let (native, baseline, manifest) = host_config(&c.art, source, c.head.manifest_digest());
    let denied = MemoryCellModelPortV1::from_bytes(&memory(), &manifest, &baseline).unwrap();
    let (mut cfg, calibration) = revised(c, baseline);
    cfg.model_id = id("research.ink.support");
    cfg.config_id = id("research.ink.support.config");
    cfg.weights_digest = v.weights;
    cfg.encoder_digest = Digest32::of_parts(&[
        b"optical.raw-mask.phase.reset.v1",
        source.as_array(),
        v.weights.as_array(),
    ]);
    cfg.runtime_digest = Digest32::of_parts(&[
        cfg.runtime_digest.as_array(),
        include_bytes!("sense.rs"),
        include_bytes!("guard.rs"),
    ]);
    cfg.model_manifest_digest = Digest32::of_parts(&[
        b"optical.path.v1",
        cfg.weights_digest.as_array(),
        cfg.encoder_digest.as_array(),
        cfg.runtime_digest.as_array(),
        cfg.head_digest.as_array(),
    ]);
    (native, cfg, denied, calibration)
}
fn physical(v: &Vision, raw: &[u8], slot: u8) -> Value {
    assert!(slot < 9 && raw.len() == 2050 * SCAN);
    let scope_key = format!("offline.support.v1.{slot}");
    let source = Digest32::of_parts(&[
        scope_key.as_bytes(),
        v.weights.as_array(),
        include_bytes!("guard.rs"),
    ]);
    let (native, cfg, mut denied, calibration) = wire(v, source);
    assert!(v.storage() + 131072 <= 1 << 20);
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
    let control = || PixelPort {
        vision: v,
        cfg: &cfg,
        calls: 0,
        trace: None,
    };
    let mut backend = control();
    let mut role = control();
    let mut prev = Digest32::ZERO;
    let mut prior: Option<InputFrame> = None;
    let mut feature = vec![0; 33];
    let mut operators = vec![];
    let mut arm_log = vec![];
    let mut audits = vec![];
    let mut activation = vec![];
    let mut readouts = vec![];
    let mut votes = vec![];
    let mut rejected = 0;
    let mut resource_failures = 0;
    let mut evidence = vec![];
    for (i, packet) in raw.chunks_exact(SCAN).enumerate() {
        let n = i as u64 + 1;
        if n == 1025 || n == 2049 {
            rt.rollover(file(if n == 1025 { "1" } else { "2" }, true), 1024)
                .unwrap();
        }
        let pixels = from_bytes_frame(packet);
        let hold = (slot == 7 || slot == 8) && n == 2050;
        let phase = if n == 1 || hold {
            8
        } else {
            ((n - 2) % 8 + 1) as usize
        };
        let reset = n == 1 || phase == 1;
        assert_eq!(pixels[64], phase as i64 * (Q / 8));
        assert_eq!(pixels[65], if reset { Q } else { 0 });
        if reset {
            feature.fill(0);
        } else {
            let last = prior.unwrap();
            for i in 0..64 {
                if hold || reveal(i) < phase {
                    assert_eq!(last[i], pixels[i]);
                }
            }
        }
        let mut req = host_input(n, prev, &pixels);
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
        let tr = backend.trace.as_ref().unwrap();
        assert_eq!(feature, tr.prev);
        let (x, y, prediction, bits) = (&tr.vector, &tr.y, &tr.prediction, &tr.features);
        let current = tr.current.channel;
        let combined = [tr.prev.as_slice(), x.as_slice()].concat();
        let code = word(y);
        assert_eq!(
            tr.current.valid,
            if code >= 0 {
                1u32 << (code as usize)
            } else {
                0
            }
        );
        arm_log.push((
            tr.current.arms,
            tr.current.agree,
            tr.current.majority,
            tr.current.valid,
            tr.current.flags,
        ));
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
        let selected = submit_pixels(
            &def,
            &mut owner,
            &mut role,
            source,
            n,
            &pixels,
            &out,
            slot == 7 && n == 2049,
        );
        assert!(role.trace.as_ref().unwrap() == tr);
        if slot == 7 && n == 2049 {
            assert_eq!(selected, 9);
        }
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
            operators.push(json!({"stage":phase,"reset":reset,"pixels_q24_sha256":canonical_feature_vector_digest_v1(&pixels).to_string(),"network":tr.current.view()}));
            let q12: Vec<_> = x.iter().map(|z| (z + 2048).div_euclid(4096)).collect();
            let hidden: Vec<_> = (0..4)
                .map(|j| (48_i64 * q12[j]).clamp(-4096, 4096))
                .collect();
            audits.push(json!({"n":n,"previous":tr.earlier,"current":current,"features_f64_bits":bits,
                "input_q24":combined,"current_q12":q12,"hidden_q12":hidden,
                "prediction_q24":prediction,"drive_q24":y,"spikes_q24":out.signal.signals_q24,
                "error":tick.prediction_error_q24,"confidence":tick.confidence_ppm,"ood":tick.ood_ppm,
                "abstain":tick.abstain,"active":tick.active_indices,"selected":selected,
                "before":tick.checkpoint_before.to_string(),"after":tick.checkpoint_after.to_string(),
                "activation":tick.activation_digest.to_string()}));
        }
        feature = x.clone();
        prior = Some(pixels);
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
    json!({"expired_pre_dispatch":2,"late":(if slot==7{vec![2049u64]}else{vec![]}),"slot":slot,"bound_pixels":digest(raw).to_string(),"operators":operators,"arm_log":digest(&serde_json::to_vec(&arm_log).unwrap()).to_string(),
           "model":cfg.model_manifest_digest.to_string(),"weights":cfg.weights_digest.to_string(),
           "binding":binding().tuple_digest().to_string(),"calibration":calibration,
           "ticks":backend.calls,"commits":role.calls,"generic_denials":2050,"resource_failures":resource_failures,
           "abstentions":rejected,"readouts":readouts,"role":votes,"window":audits,
           "signal_chain":digest(&activation).to_string(),
           "evidence":digest(&serde_json::to_vec(&evidence).unwrap()).to_string(),
           "authority":"DENY_ALL","external_actions":0})
}

pub fn from_pixels() {
    let v = Vision::new();
    let mut bytes = vec![];
    std::io::stdin()
        .take(1100000)
        .read_to_end(&mut bytes)
        .unwrap();
    assert!(bytes.len() >= 2);
    let raw = &bytes[2..];
    let data = match bytes[0] {
        0 => physical(&v, raw, bytes[1]),
        1 => {
            assert!(
                bytes[1] == 0
                    && raw.len() >= SCAN
                    && raw.len() <= 16000 * SCAN
                    && raw.len() % SCAN == 0
            );
            let mut out = vec![];
            for packet in raw.chunks_exact(SCAN) {
                let x = from_bytes_frame(packet);
                let a = v.observe(&x, (x[64] / (Q / 8)) as usize);
                out.push((
                    a.arms, a.agree, a.majority, a.valid, a.flags, a.stats, a.top,
                ));
            }
            json!(out)
        }
        2 => {
            assert!(bytes.len() == 2 && bytes[1] == 0);
            let mut u = [0; SCAN];
            u[64] = Q / 8;
            u[65] = Q;
            assert!(checked(&u));
            u[1] = Q;
            assert!(!checked(&u));
            let alternatives = [(0, 0), (1, 2), (4, 1), (-90000, 31221), (300000, -340000)];
            assert_eq!(v.compare(&alternatives), vec![1, 0, 1, 0, 1]);
            let mut z = [0i16; 10];
            assert_eq!(v.cells[31].predict_q12(&z).unwrap().value, 15);
            z[9] = 4096;
            assert_eq!(v.cells[31].predict_q12(&z).unwrap().value, 9);
            for z in 0..=16i16 {
                let q = [256 * z; 64];
                let measure = v.cells[32].predict_q12(&q).unwrap().logits_q24;
                let p = z as i64;
                assert_eq!(
                    measure,
                    vec![256 * 64 * p * p, 256 * 64 * p, 256 * 24 * p, 256 * 24 * p]
                );
            }
            json!({"synthetic_only":true})
        }
        _ => panic!("bad mode"),
    };
    println!(
        "{}",
        json!({"weights":v.weights.to_string(),"storage":v.storage(),"bundle":digest(PERCEPT_BYTES).to_string(),"data":data})
    );
}
