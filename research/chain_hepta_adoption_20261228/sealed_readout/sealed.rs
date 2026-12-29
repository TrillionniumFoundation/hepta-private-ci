//! Local qualification only. Transfers two finite ACT readout closures,
//! then invokes the numeric Hepta owner with sealed descriptors. The byte
//! revision is local and conveys no service, payment or adoption authority.
use codex_hcsn_event_bridge::BridgeSource;
use codex_hcsn_event_bridge::EventStemDriver;
use codex_hcsn_event_bridge::source_pins;
use codex_hcsn_event_bridge::wire::Context;
use codex_hcsn_event_bridge::wire::Frame;
use codex_hcsn_event_bridge::wire::Q24;
use codex_hcsn_event_bridge::wire::Result;
use codex_hcsn_event_bridge::wire::require;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::path::Path;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Cases {
    cases: Vec<Case>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    name: String,
    provenance: String,
    context: Context,
    frame_path: String,
    frame_sha256: String,
    projections: Vec<Spec>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Spec {
    name: String,
    path: String,
    sha256: String,
    expected_q24: Vec<Vec<i64>>,
    expected_f32: Vec<Vec<f64>>,
}

fn identity(frame: &Frame, projection_pin: &str, row: usize) -> Result<SharedFeatureIdentityV2> {
    let pins = source_pins(&frame.context, projection_pin)?;
    Ok(SharedFeatureIdentityV2 {
        principal_id: StableId::new("qualification-principal").map_err(|e| e.to_string())?,
        purpose_id: StableId::new("numeric-bridge-qualification").map_err(|e| e.to_string())?,
        scope_id: StableId::new("native-event-bridge-scope").map_err(|e| e.to_string())?,
        generation: Generation::new(frame.context.generation).map_err(|e| e.to_string())?,
        authority_epoch: 1,
        encoder_digest: pins.encoder_digest,
        tokenizer_digest: pins.tokenizer_digest,
        preprocessor_digest: pins.preprocessor_digest,
        normalizer_digest: pins.normalizer_digest,
        quantization_digest: pins.quantization_digest,
        source_frontier_digest: Digest32::of_bytes(b"independent-qualification-source-frontier"),
        input_digest: frame.input_digest(row)?,
    })
}

fn consume(driver: EventStemDriver) -> Result<serde_json::Value> {
    let request = driver.request();
    let ids = [
        StableId::new("cell:echo").map_err(|e| e.to_string())?,
        StableId::new("cell:negate").map_err(|e| e.to_string())?,
    ];
    let mut owner = SharedEncoderOwnerV1::new(request.encoder_digest, request.generation, driver)
        .map_err(|error| error.to_string())?;
    let batch = owner
        .encode_for_cells(&request, &ids)
        .map_err(|error| error.to_string())?;
    let driver = owner.into_driver();
    let snapshot = driver.snapshot().ok_or("missing actual cache snapshot")?;
    let values = batch.feature_vector_q24();
    require(
        values.len() == 4 && values == snapshot.features_q24.as_ref(),
        "consumer feature shape",
    )?;
    let shared = batch
        .features_for_cell(&ids[0])
        .ok_or("missing echo")?
        .as_ptr()
        == batch
            .features_for_cell(&ids[1])
            .ok_or("missing negate")?
            .as_ptr();
    let mut outputs = Vec::new();
    for (index, id) in ids.iter().enumerate() {
        let mut weights = vec![0; 24];
        for row in 0..4 {
            weights[row * 4 + row] = if index == 0 { Q24 } else { -Q24 };
        }
        let bias = vec![0, 0, 0, 0, 0, Q24];
        let head_digest = canonical_cell_head_digest_v1(
            id,
            request.generation,
            request.encoder_digest,
            4,
            4,
            &weights,
            &bias,
            Q24,
        );
        let head = CellHeadV1::new(
            id.clone(),
            request.generation,
            request.encoder_digest,
            head_digest,
            4,
            4,
            weights,
            bias,
            Q24,
        )
        .map_err(|error| error.to_string())?;
        let output = head.evaluate(&batch).map_err(|error| error.to_string())?;
        require(
            output.value_q24 == 0 && output.uncertainty_q24 == Q24 && !output.abstain,
            "declared auxiliary rows",
        )?;
        outputs.push(output.action_logits_q24.to_vec());
    }
    require(
        shared
            && outputs[0].as_slice() == values
            && outputs[1].iter().zip(values).all(|(a, b)| *a == -*b),
        "two cells",
    )?;
    require(driver.cached_entries() == 1, "snapshot")?;
    Ok(
        json!({"q24":values,"echo":outputs[0],"negate":outputs[1],"shared":shared,"cache":driver.cached_entries()}),
    )
}

fn evaluate(
    version: &str,
    mut read: impl FnMut(&str, usize) -> Result<Vec<u8>>,
) -> Result<serde_json::Value> {
    let src = read("CASES.json", 2_000_000)?;
    require(
        Digest32::of_bytes(&src) == codex_hcsn_event_bridge::wire::pin(INDEX)?,
        "index pin",
    )?;
    let cases: Cases = serde_json::from_slice(&src).map_err(|e| e.to_string())?;
    let mut records = Vec::new();
    for case in cases.cases {
        let raw = read(&case.frame_path, 8_388_608)?;
        let frame = Frame::decode(&raw, &case.frame_sha256, &case.context)?;
        require(
            case.context.steps == 4 && !case.provenance.is_empty(),
            "case",
        )?;
        for spec in case.projections {
            if spec.name != version {
                continue;
            }
            let packed = read(&spec.path, 8_388_608)?;
            for row in 0..4 {
                let driver = EventStemDriver::new(
                    BridgeSource {
                        frame_bytes: &raw,
                        frame_sha256: &case.frame_sha256,
                        context: &case.context,
                        projection_bytes: &packed,
                        projection_sha256: &spec.sha256,
                        row,
                    },
                    identity(&frame, &spec.sha256, row)?,
                    10,
                    100,
                )?;
                let result = consume(driver)?;
                require(
                    result["q24"] == json!(spec.expected_q24[row])
                        && spec.expected_f32[row].len() == 4,
                    "native reference",
                )?;
                records
                    .push(json!({"case":case.name,"version":spec.name,"row":row,"result":result}));
            }
        }
    }
    require(records.len() == 8, "retained rows")?;
    Ok(json!(records))
}
use sha2::Digest;
use sha2::Sha256;
use std::fs;
use std::net::TcpListener;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;
use std::time::Instant;
use trnm_data_availability::cell as da;

const CHUNK: usize = 16_384;
const PINS: [(&str, &str); 7] = [
    (
        "CASES.json",
        "3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71",
    ),
    (
        "fresh_tiny.frame.json",
        "d4347344f116dee28645ca31e12d92d8a81ec21c3720ce145dfcc5e72323e783",
    ),
    (
        "fresh_tiny.new.projection.json",
        "13274a933ac4426fcedb35f1128f03d9cbd07afe9c94d385ef1f2a220f794c62",
    ),
    (
        "fresh_tiny.old.projection.json",
        "619e5fa5740e88476b1f9b1015aca8ed3b2a6e94c7eb7dc22cb2416594b3150d",
    ),
    (
        "saved_0p1b.frame.json",
        "3a68b8522fb09385c3b8ae40a66214657781791ddfe44b4b177128a5fa6fdbcf",
    ),
    (
        "saved_0p1b.new.projection.json",
        "254519aa7b3613c39493baf1614ee1342001aece54620c15e1df4bc98d5493f2",
    ),
    (
        "saved_0p1b.old.projection.json",
        "d0a7c9fe53d9dd06f87b297df8018fdcce33c52d3cad17e354c396d4d2291c79",
    ),
];
const INDEX: &str = PINS[0].1;
fn sum(data: &[u8]) -> da::CellDigestV1 {
    Sha256::digest(data).into()
}
fn hex(d: da::CellDigestV1) -> String {
    d.iter().map(|b| format!("{b:02x}")).collect()
}
fn cache() -> da::CellCacheConfigV4 {
    da::CellCacheConfigV4 {
        max_database_bytes: 8 << 20,
        max_logical_bytes: 4 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 128,
    }
}
fn capacity() -> da::CellResidencyConfigV1 {
    da::CellResidencyConfigV1 {
        max_resident_bytes: 150759,
        max_resident_closures: 2,
        max_chunk_references: 24,
    }
}
fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(4)
}
fn limits() -> da::CellReleaseFetchLimitsV1 {
    da::CellReleaseFetchLimitsV1 {
        peer: da::CellPeerLimitsV1 {
            request_timeout: Duration::from_secs(2),
            overall_timeout: Duration::from_secs(4),
            max_cell_bytes: 1 << 20,
            parallelism: 2,
            max_connections: 64,
            max_response_bytes: 1 << 20,
        },
        release: da::CellReleaseLimitsV1 {
            max_payload_bytes: 1 << 20,
            max_chunks: 64,
            deadline: deadline(),
        },
    }
}
fn roles() -> Vec<da::CellFileRoleV1> {
    use da::CellFileRoleV1::*;
    vec![Configuration, Adapter, Preprocessor]
}
fn context(version: u64) -> da::CellContextV1 {
    da::CellContextV1 {
        family: "shared-encoder-readout-v1".into(),
        base: sum(INDEX.as_bytes()),
        parent: sum(&version.to_be_bytes()),
        tokenizer: sum(b"numeric-no-tokenizer"),
        layout: sum(b"hepta-json-rows-v1"),
        runtime: sum(b"rust-numeric-consumer-v1"),
    }
}
fn profile() -> da::CellDigestV1 {
    sum(b"event-bridge-local-qualification-v1")
}

fn pack(origin: &da::CellStoreV1, folder: &Path, version: u64) -> da::CellReleaseClosureV1 {
    use da::CellFileRoleV1::*;
    let ctx = context(version);
    let mut files = vec![];
    for &(name, pin) in &PINS {
        if name.contains(if version == 1 { ".new." } else { ".old." }) {
            continue;
        }
        let data = fs::read(folder.join(name)).unwrap();
        assert_eq!(hex(sum(&data)), pin);
        let m = origin
            .pack_file(&folder.join(name), ctx.clone(), CHUNK as u32)
            .unwrap();
        assert_eq!(hex(m.payload_sha256()), pin);
        origin.verify_complete(&m).unwrap();
        let index = name == "CASES.json";
        let role = if index {
            Configuration
        } else if name.ends_with(".frame.json") {
            Preprocessor
        } else {
            Adapter
        };
        files.push(da::CellClosureFileV1 {
            path: name.to_string(),
            role,
            manifest: m.id(),
            payload_sha256: m.payload_sha256(),
            payload_bytes: m.size(),
            dependencies: if index { vec![1, 2, 3, 4] } else { vec![] },
        });
    }
    da::CellReleaseClosureV1::new(ctx, version, profile(), vec![0], files).unwrap()
}
fn expected(v: u64, id: da::CellDigestV1) -> da::CellLoaderContextV1 {
    da::CellLoaderContextV1 {
        closure_id: id,
        context: context(v),
        selected_generation: v,
        loader_profile: profile(),
        required_roles: roles(),
        max_payload_bytes: 1 << 20,
        max_chunks: 64,
    }
}
fn publish(src: &str) {
    let path = Path::new("origin.sqlite");
    assert!(!path.exists() && !Path::new("v1.tcd").exists() && !Path::new("v2.tcd").exists());
    let db = da::CellStoreV1::open(path, cache()).unwrap();
    for v in 1..=2 {
        let c = pack(&db, Path::new(src), v);
        c.verify_for_loader(&expected(v, c.id())).unwrap();
        fs::write(format!("v{v}.tcd"), c.encode()).unwrap();
        println!("{} {} {}", v, hex(c.id()), c.encode().len());
    }
}
fn fetch(
    cold: bool,
    c: &da::CellReleaseClosureV1,
    p: &da::CellLoaderContextV1,
    db: &da::CellStoreV1,
    pool: &mut da::CellResidencyV1,
    cancelled: &AtomicBool,
) -> serde_json::Value {
    let start = Instant::now();
    let count = if cold {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let handle = {
            let shutdown = stop.clone();
            thread::spawn(move || {
                let source = da::CellStoreV1::open_read_only(Path::new("origin.sqlite")).unwrap();
                da::serve_cells(&listener, &source, &shutdown, limits().peer).unwrap()
            })
        };
        let prefetch = Instant::now();
        let response = pool.prefetch(db, c, p, &[addr], limits(), cancelled);
        let dt = prefetch.elapsed().as_micros();
        stop.store(true, Ordering::Relaxed);
        let served = handle.join().unwrap();
        eprintln!(
            "{}",
            json!({"event":"prefetch","us":dt,"v":c.selected_generation(),"served":served,"ok":response.is_ok()})
        );
        let report = response.unwrap().fetch.unwrap().release;
        assert_eq!(served, report.connection_attempts);
        assert!(
            pool.prefetch(db, c, p, &[addr], limits(), cancelled)
                .unwrap()
                .fetch
                .is_none()
        );
        json!({
            "attempts": report.connection_attempts,
            "served": served,
            "rx": report.received_response_bytes,
            "chunks": report.downloaded_chunks,
            "bytes": report.downloaded_bytes
        })
    } else {
        pool.prepare_cached(db, c, p, deadline(), cancelled)
            .unwrap();
        json!(null)
    };
    let u = pool.usage();
    json!({
        "elapsed_us": start.elapsed().as_micros(),
        "fetch": count,
        "resident": u.unique_payload_bytes,
        "unique": u.unique_chunks,
        "refs": u.chunk_references,
        "members": u.resident_closures
    })
}

fn restore(mode: &str, filename: &str, reverse: bool) {
    assert!(!filename.is_empty());
    let path = Path::new(filename);
    let cold = mode == "cold";
    assert_eq!(path.exists(), !cold);
    let start = Instant::now();
    let db = da::CellStoreV1::open(path, cache()).unwrap();
    eprintln!(
        "{}",
        json!({"event":"open","us":start.elapsed().as_micros()})
    );
    let mut pool = da::CellResidencyV1::new(capacity()).unwrap();
    let cancel = AtomicBool::new(false);
    let mut pins = vec![];
    let mut receipts = vec![];
    let roots = [
        "2cf6981064c996e9563875de56ca6b38ac4dfcbe2126bfc46afe6cee86bfbd2d",
        "33b3e6b6e7540e5c43e321dea7ac4faa0bc9b68743f0a2caf4988595758d4ece",
    ];
    for v in if reverse { [2, 1] } else { [1, 2] } {
        let data = fs::read(format!("v{v}.tcd")).unwrap();
        let closure = da::CellReleaseClosureV1::decode(&data).unwrap();
        assert_eq!(hex(closure.id()), roots[v as usize - 1]);
        let pin = expected(v, closure.id());
        closure.verify_for_loader(&pin).unwrap();
        let receipt = fetch(cold, &closure, &pin, &db, &mut pool, &cancel);
        receipts.push(json!({"version":v,"id":hex(closure.id()),"receipt":receipt}));
        pins.push(pin);
    }
    let close = Instant::now();
    drop(db);
    eprintln!(
        "{}",
        json!({"event":"close","us":close.elapsed().as_micros()})
    );
    pins.sort_by_key(|c| c.closure_id);
    assert!(pool.selection().is_none());
    let loaded = start.elapsed().as_micros();
    let mut operations = vec![];
    let mut previous = None;
    for (step, v) in [1, 2, 1].into_iter().enumerate() {
        let begin = Instant::now();
        let pin = pins.iter().find(|c| c.selected_generation == v).unwrap();
        let cut = deadline();
        let selected = pool.select_local(previous, pin, cut, &cancel).unwrap();
        assert_eq!(selected.revision(), step as u64 + 1);
        previous = Some(selected);
        pool.with_selected(pin, cut, |view| {
            assert_eq!(view.closure_id(), pin.closure_id)
        })
        .unwrap();
        let task = sum(format!("numerical-readout-{filename}-{mode}-{step}").as_bytes());
        let ready = pool
            .admit_local_working_set(task, &pins, capacity(), cut, &cancel)
            .unwrap();
        let u = ready.usage();
        assert_eq!(u.unique_payload_bytes, 150759);
        assert_eq!(u.resident_closures, 2);
        let admission = begin.elapsed().as_micros();
        let seal_start = Instant::now();
        let limit = da::CellSealedLoaderLimitsV1 {
            max_snapshot_bytes: 103260,
            max_files: 5,
        };
        let sealed = pool.seal_declared_loader(pin, limit, cut, &cancel).unwrap();
        assert_eq!(sealed.closure_id(), selected.closure_id());
        assert_eq!(sealed.file_count(), 5);
        assert_eq!(
            sealed.snapshot_bytes(),
            if v == 1 { 103246 } else { 103260 }
        );
        let seal_us = seal_start.elapsed().as_micros();
        let mut consumed = vec![];
        let mut bytes_us = 0;
        let mut access_us = 0;
        let result = evaluate(if v == 1 { "old" } else { "new" }, |name, limit| {
            let t = Instant::now();
            let bytes = ready
                .with_local(task, pin, |view| {
                    access_us += t.elapsed().as_micros();
                    let file = view
                        .files()
                        .iter()
                        .find(|f| f.path() == name)
                        .ok_or("file")?;
                    use std::io::Read;
                    let mut src = sealed
                        .file(name, file.role())
                        .map_err(|e| format!("{e:?}"))?;
                    require(
                        src.manifest_id() == file.manifest_id()
                            && src.payload_sha256() == file.payload_sha256()
                            && src.payload_bytes() <= limit as u64,
                        "sealed declaration",
                    )?;
                    let mut bytes = vec![0; src.payload_bytes() as usize];
                    src.read_exact(&mut bytes).map_err(|e| e.to_string())?;
                    require(
                        src.read(&mut [0; 1]).map_err(|e| e.to_string())? == 0,
                        "end of sealed file",
                    )?;
                    require(
                        bytes.len() <= limit && sum(&bytes) == file.payload_sha256(),
                        "file content",
                    )?;
                    let digest = hex(file.payload_sha256());
                    require(PINS.contains(&(name, digest.as_str())), "pinned input")?;
                    consumed.push(json!({"name":name,"sha256":digest,"bytes":bytes.len()}));
                    Ok::<_, String>(bytes)
                })
                .map_err(|e| format!("{e:?}"))??;
            bytes_us += t.elapsed().as_micros();
            Ok(bytes)
        })
        .unwrap();
        assert_eq!(consumed.len(), 5);
        let elapsed = begin.elapsed().as_micros();
        operations.push(json!({
            "revision": selected.revision(),
            "version": v,
            "closure": hex(pin.closure_id),
            "task": hex(task),
            "elapsed_us": elapsed,
            "admit_us": admission,
            "seal_us": seal_us,
            "snapshot_bytes": sealed.snapshot_bytes(),
            "snapshot_files": sealed.file_count(),
            "bytes_us": bytes_us,
            "access_us": access_us,
            "consumed": consumed,
            "rows": result
        }));
    }
    pool.evict(
        pins.iter()
            .find(|c| c.selected_generation == 2)
            .unwrap()
            .closure_id,
    )
    .unwrap();
    println!(
        "{}",
        json!({
            "mode": mode,
            "reversed": reverse,
            "load_us": loaded,
            "total_us": start.elapsed().as_micros(),
            "loads": receipts,
            "tasks": operations,
            "after_evict": pool.usage().unique_payload_bytes
        })
    );
}
mod adoption;
fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [op, manifest, output] if op == "enumerate" => adoption::traces::run(manifest, output),
        [op, step] if op == "decision" => adoption::step(step.parse().map_err(|_| "step 0 to 4")?),
        [op, folder] if op == "catalog" => adoption::catalog(folder),
        [operation, source] if operation == "publish" => publish(source),
        [mode, file, order]
            if matches!(mode.as_str(), "cold" | "cache")
                && matches!(order.as_str(), "forward" | "reverse") =>
        {
            restore(mode, file, order == "reverse");
        }
        _ => return Err("usage: publish FIXTURES | (cold|cache) DB (forward|reverse)".into()),
    }
    Ok(())
}
