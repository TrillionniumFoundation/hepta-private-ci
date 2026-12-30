// Only 8 by 8 pressure frames enter the three native workers.
use std::io::Read;
use std::thread;
const N: usize = 36;
const SIDE: usize = 8;
const PIX: usize = SIDE * SIDE;
const LANES: usize = 3;

fn sensor() -> MultimodalStemProjectionV1 {
    let mut w = vec![0_i64; 5 * PIX];
    for i in 0..PIX {
        let (y, x) = (i / SIDE, i % SIDE);
        let region = 2 * (y / 4) + x / 4;
        w[region * PIX + i] = Q / 8;
        w[4 * PIX + i] = if (x + y) % 2 == 0 { Q / 4 } else { -Q / 4 };
    }
    let source = id("pressure.grid");
    let bias = vec![0; 5];
    let key = canonical_modality_projector_digest_v1(&source, gen1(), PIX, 5, &w, &bias);
    let p = ModalityProjectorV1::new(source, gen1(), key, PIX, 5, w, bias).unwrap();
    MultimodalStemProjectionV1::new(gen1(), vec![p]).unwrap()
}

fn encode_panel(s: &MultimodalStemProjectionV1, raw: &[u8]) -> [f64; 5] {
    assert_eq!(raw.len(), PIX);
    let features = raw
        .iter()
        .map(|v| (i64::from(*v) - 128) * (Q / 128))
        .collect();
    let inputs = vec![ModalityInputV1 {
        modality_id: id("pressure.grid"),
        features_q24: features,
    }];
    let req = MultimodalStemRequestV1 {
        generation: gen1(),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: s.manifest_digest(),
        inputs,
    };
    let z = s.project(&req).unwrap();
    assert_eq!(z.missing_mask(), 0);
    std::array::from_fn(|i| z.feature_vector_q24()[i] as f64 / Q as f64)
}

struct Capture {
    model: Model,
    head: MultimodalStemProjectionV1,
    art: MemoryCellArtifactV1,
}
impl Capture {
    fn predict(&self, signals: &[[f64; 5]], markers: usize) -> (i32, Trial) {
        let mut series = signals.to_vec();
        series.extend(vec![[0.; 5]; markers]);
        let f = self
            .model
            .forward(&series, TraceMode::Omit)
            .unwrap()
            .features;
        let q = project(&self.head, &f);
        let input: Vec<i16> = q
            .iter()
            .map(|x| ((x + 2048).div_euclid(4096)) as i16)
            .collect();
        let out = self.art.predict_q12(&input).unwrap();
        let label = if out.value.count_ones() == 1 {
            out.value.trailing_zeros() as i32
        } else {
            -1
        };
        (label, (q, out.logits_q24))
    }
}

fn direct(frame: &[u8]) -> i32 {
    let mut sums = [0i64; 4];
    for (i, pixel) in frame[2 * N / 3 * PIX..].iter().enumerate() {
        let (y, x) = ((i / 8) % 8, i % 8);
        sums[2 * (y / 4) + x / 4] += i64::from(*pixel) - 128;
    }
    if sums.contains(&0) {
        return -1;
    }
    let label = sums
        .iter()
        .enumerate()
        .map(|(k, z)| i32::from(*z > 0) << k)
        .sum::<i32>();
    if label < 10 { label } else { -1 }
}

type LaneResult = ([i32; 5], Trial);
fn worker(
    s: &MultimodalStemProjectionV1,
    c: &Capture,
    input: &[u8],
    lane: usize,
) -> Vec<LaneResult> {
    let mut answers = Vec::new();
    for request in input.chunks_exact(N * PIX * LANES) {
        let port = &request[lane * N * PIX..(lane + 1) * N * PIX];
        let frames: Vec<[f64; 5]> = port.chunks_exact(PIX).map(|p| encode_panel(s, p)).collect();
        let window = &frames[N / 3..];
        let (value, trial) = c.predict(window, 1);
        let all = c.predict(&frames, 1).0;
        let stale = c.predict(window, 24).0;
        let mut axis = window.to_vec();
        for row in &mut axis {
            row[0] = -row[0];
        }
        let changed = c.predict(&axis, 1).0;
        answers.push(([value, direct(port), all, stale, changed], trial));
    }
    answers
}

pub fn process() {
    let mut raw = Vec::new();
    std::io::stdin()
        .take(32 * N as u64 * PIX as u64 * LANES as u64 + 1)
        .read_to_end(&mut raw)
        .unwrap();
    let count = raw.len() / (N * PIX * LANES);
    assert!((1..=32).contains(&count) && count * N * PIX * LANES == raw.len());
    let sensor = sensor();
    let c = Capture {
        model: Model::decode(&Model::from_parameters(parameters(ALPHA)).unwrap().encode()).unwrap(),
        head: stem(),
        art: MemoryCellArtifactV1::from_bytes(&memory()).unwrap(),
    };
    let mut answers = thread::scope(|scope| {
        let handles: Vec<_> = (0..LANES)
            .map(|lane| {
                let input = &raw;
                let s = &sensor;
                let capture = &c;
                scope.spawn(move || worker(s, capture, input, lane))
            })
            .collect();
        handles
            .into_iter()
            .map(|h| h.join().unwrap())
            .collect::<Vec<_>>()
    });
    let mut classes = Vec::new();
    let mut trials = Vec::new();
    for i in 0..count {
        let mut row = Vec::new();
        for lane in &mut answers {
            row.push(lane[i].0);
            trials.push(std::mem::take(&mut lane[i].1));
        }
        classes.push(row);
    }
    let source = codex_hepta_types::Digest32::of_parts(&[
        b"research.pressure.v1",
        digest(&c.model.encode()).as_array(),
        sensor.manifest_digest().as_array(),
    ]);
    let rt = ticks(&memory(), source, c.head.manifest_digest(), &trials);
    assert_eq!(rt["sparse_matches_drive"], count * LANES);
    println!(
        "{}",
        json!({"authority":"DENY_ALL","external_actions":0,"source":digest(&raw).to_string(),
        "sensor":sensor.manifest_digest().to_string(),"runtime":rt,"lanes":LANES,"frames":count*LANES*N,
        "qvi":digest(&c.model.encode()).to_string(),"classes":classes})
    );
}
