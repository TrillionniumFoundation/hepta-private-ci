//! Local checkpoint delivery exercise. All inputs come from two fixed movement tasks.
//! Network transfer is limited to loopback. The study never authorizes deployment.
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;
use std::fs;
use std::io::Write;
use std::net::TcpListener;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;
use std::time::Instant;
use trnm_data_availability::cell as da;

const CHUNK: usize = 16_384;
fn sum(data: &[u8]) -> da::CellDigestV1 {
    Sha256::digest(data).into()
}
fn hex(d: da::CellDigestV1) -> String {
    d.iter().map(|b| format!("{b:02x}")).collect()
}
fn cache() -> da::CellCacheConfigV4 {
    da::CellCacheConfigV4 {
        max_database_bytes: 32 << 20,
        max_logical_bytes: 12 << 20,
        max_chunk_rows: 1024,
        max_manifest_rows: 128,
    }
}
fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(30)
}
fn limits() -> da::CellReleaseFetchLimitsV1 {
    da::CellReleaseFetchLimitsV1 {
        peer: da::CellPeerLimitsV1 {
            request_timeout: Duration::from_secs(8),
            overall_timeout: Duration::from_secs(30),
            max_cell_bytes: 4 << 20,
            parallelism: 2,
            max_connections: 256,
            max_response_bytes: 4 << 20,
        },
        release: da::CellReleaseLimitsV1 {
            max_payload_bytes: 4 << 20,
            max_chunks: 256,
            deadline: deadline(),
        },
    }
}
fn roles() -> Vec<da::CellFileRoleV1> {
    use da::CellFileRoleV1::*;
    vec![Base, Adapter, Configuration]
}
fn context(version: u64) -> da::CellContextV1 {
    da::CellContextV1 {
        family: "hepta-transfer-replay-v1".into(),
        base: sum(b"two-public-tasks"),
        parent: sum(&version.to_be_bytes()),
        tokenizer: sum(b"numeric-no-tokenizer"),
        layout: sum(b"npz-motion-v1"),
        runtime: sum(b"paired-encoder-evidence-v1"),
    }
}
fn profile() -> da::CellDigestV1 {
    sum(b"transfer-readout-local-v1")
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

use da::CellAdoptionActionV1 as Action;
use da::CellAdoptionOwnerV1 as Owner;
use da::CellAdoptionPolicyV1 as Policy;
use da::CellAdoptionSnapshotV1 as Snapshot;
use da::CellCandidateEvidenceV1 as Evidence;
use da::CellExecutionBoundaryV1 as Execution;
use da::CellFileRoleV1 as Role;
use da::CellLoaderContextV1 as Pin;
use da::CellManifestV1 as Manifest;
use da::CellModelReleaseRootV1 as Root;
use da::CellModelUpdateBoundaryV1 as Boundary;
use da::CellReleaseClosureV1 as Closure;
use da::CellStoreV1 as Store;
use da::CellVersionLoaderContextV1 as Loader;
use da::CellVersionManifestV1 as Version;
use serde_json::Value;
use sha2::Sha512;

const CONFIG: [(&str, &[u8]); 2] = [
    ("Cargo.lock", include_bytes!("Cargo.lock")),
    ("Cargo.toml", include_bytes!("Cargo.toml")),
];

fn long(value: &[u8]) -> String {
    value.iter().map(|b| format!("{b:02x}")).collect()
}
fn execution() -> Execution {
    Execution {
        network: sum(b"loopback-research"),
        consensus: sum(b"no-consensus"),
        fees: sum(b"no-payments"),
        root_authority: sum(b"local-readout-only"),
        node_software: sum(include_bytes!("portable.rs")),
        protocol_configuration: sum(&[
            include_bytes!("consumer.py").as_slice(),
            include_bytes!("stage.py").as_slice(),
        ]
        .concat()),
    }
}
fn limits_ram() -> da::CellResidencyConfigV1 {
    da::CellResidencyConfigV1 {
        max_resident_bytes: 4_000_000,
        max_resident_closures: 3,
        max_chunk_references: 320,
    }
}
fn file(m: &Manifest, path: String, role: Role, dependencies: Vec<u16>) -> da::CellClosureFileV1 {
    da::CellClosureFileV1 {
        path,
        role,
        manifest: m.id(),
        payload_sha256: m.payload_sha256(),
        payload_bytes: m.size(),
        dependencies,
    }
}
fn build_environment(store: &Store) -> (Closure, Vec<Manifest>) {
    let ctx = context(1);
    let mut files = vec![];
    let mut manifests = vec![];
    for (name, bytes) in CONFIG {
        let path = Path::new(name);
        assert!(!path.exists());
        fs::write(path, bytes).unwrap();
        let m = store.pack_file(path, ctx.clone(), CHUNK as u32).unwrap();
        assert_eq!(sum(bytes), m.payload_sha256());
        files.push(file(&m, name.to_owned(), Role::Configuration, vec![]));
        manifests.push(m);
    }
    let env = Closure::new(
        ctx,
        1,
        sum(b"declared-build-metadata-only"),
        vec![0, 1],
        files,
    )
    .unwrap();
    (env, manifests)
}
const NAMES: [&str; 5] = [
    "heads.npz",
    "schema.json",
    "seed0.npz",
    "seed1.npz",
    "seed2.npz",
];
fn file_role(i: usize) -> Role {
    match i {
        0 => Role::Adapter,
        1 => Role::Configuration,
        _ => Role::Base,
    }
}
fn candidate(
    store: &Store,
    source: &Path,
    pins: &Value,
    env: &Closure,
    config: &[Manifest],
    parent: Option<&Root>,
) -> Version {
    let v = if parent.is_some() { 2 } else { 1 };
    let mut ctx = context(v);
    ctx.runtime = env.id();
    if let Some(p) = parent {
        ctx.parent = p.id();
    }
    let mut all = config.to_vec();
    let mut files = vec![];
    for (i, name) in NAMES.into_iter().enumerate() {
        let manifest = store
            .pack_file(&source.join(name), ctx.clone(), CHUNK as u32)
            .unwrap();
        store.verify_complete(&manifest).unwrap();
        assert_eq!(pins[name]["sha256"], hex(manifest.payload_sha256()));
        assert_eq!(pins[name]["bytes"], manifest.size());
        let dependencies = if i == 0 { vec![1, 2, 3, 4] } else { vec![] };
        files.push(file(&manifest, name.into(), file_role(i), dependencies));
        all.push(manifest);
    }
    let cl = Closure::new(ctx, v, profile(), vec![0], files).unwrap();
    let root = Root::new(cl, parent.iter().map(|p| p.id()).collect()).unwrap();
    if let Some(p) = parent {
        root.verify_parent_roots(std::slice::from_ref(p)).unwrap();
    }
    all.sort_by_key(Manifest::id);
    Version::new(root, env.clone(), all).unwrap()
}
fn catalog(source: &Path, plan: &Value) {
    let db = Store::open(Path::new("origin.sqlite"), cache()).unwrap();
    let (env, conf) = build_environment(&db);
    let base = candidate(
        &db,
        &source.join("initial"),
        &plan["files"][0],
        &env,
        &conf,
        None,
    );
    let updated = candidate(
        &db,
        &source.join("selected"),
        &plan["files"][1],
        &env,
        &conf,
        Some(base.model()),
    );
    let p = policy(&base);
    let mut versions = vec![];
    for (i, v) in [base, updated].iter().enumerate() {
        p.boundary().verify_version(v).unwrap();
        let bytes = v.encode();
        fs::write(format!("v{i}.tcv"), &bytes).unwrap();
        versions.push(json!({"id":long(&v.commitment()),"payload":hex(v.model().id()),"metadata_bytes":bytes.len(),
          "closure":hex(v.model().closure().id()),"env":hex(v.environment().id())}));
    }
    println!("{}", json!(versions));
}
fn policy(base: &Version) -> Policy {
    let b = Boundary::new(
        base,
        vec![Role::Base, Role::Adapter],
        execution(),
        2_000_000,
        160,
    )
    .unwrap();
    Policy::new(
        sum(b"local-training-replay"),
        sum(b"both-studies-direction-check-v1"),
        sum(b"post-hoc-training-fixture"),
        b,
    )
    .unwrap()
    .with_limits(2, 3)
    .unwrap()
}
fn loader(cl: &Closure, required_roles: Vec<Role>) -> Pin {
    Pin {
        closure_id: cl.id(),
        context: cl.release().context().clone(),
        selected_generation: cl.selected_generation(),
        loader_profile: cl.loader_profile(),
        required_roles,
        max_payload_bytes: 2_000_000,
        max_chunks: 160,
    }
}
fn read_sealed(file: &mut da::CellSealedLoaderFileV1<'_>, max: usize) -> Vec<u8> {
    use std::io::Read;
    assert!(file.payload_bytes() <= max as u64);
    let mut buf = vec![0; file.payload_bytes() as usize];
    file.read_exact(&mut buf).unwrap();
    assert_eq!(file.read(&mut [0; 1]).unwrap(), 0);
    assert_eq!(sum(&buf), file.payload_sha256());
    buf
}

struct Access<'a> {
    pool: &'a da::CellResidencyV1,
    config: &'a Pin,
    plan: &'a Value,
    cancel: &'a AtomicBool,
    python: &'a str,
    hepta: &'a str,
    datasets: &'a [String],
}
impl Access<'_> {
    fn read(&self, active: &Pin, id: da::CellDigestV1, mode: &str) -> Value {
        let pool = self.pool;
        let env = self.config;
        let cancel = self.cancel;
        let selected = active.selected_generation as usize - 1;
        let cut = deadline();
        let mut pins = [active.clone(), env.clone()];
        pins.sort_by_key(|p| p.closure_id);
        let ready = pool
            .admit_local_working_set(id, &pins, limits_ram(), cut, cancel)
            .unwrap();
        let model = pool
            .seal_declared_loader(
                active,
                da::CellSealedLoaderLimitsV1 {
                    max_snapshot_bytes: 2_000_000,
                    max_files: 5,
                },
                cut,
                cancel,
            )
            .unwrap();
        let config = pool
            .seal_declared_loader(
                env,
                da::CellSealedLoaderLimitsV1 {
                    max_snapshot_bytes: 64_000,
                    max_files: 2,
                },
                cut,
                cancel,
            )
            .unwrap();
        for (name, expected) in CONFIG {
            ready
                .with_local(id, env, |v| {
                    assert_eq!(v.closure_id(), config.closure_id());
                    let mut file = config.file(name, Role::Configuration).unwrap();
                    assert_eq!(read_sealed(&mut file, 64000), expected);
                })
                .unwrap();
        }
        let mut distinct = std::collections::BTreeSet::<Vec<u8>>::new();
        let mut logical = 0u64;
        for (_, raw) in CONFIG {
            logical += raw.len() as u64;
            distinct.extend(raw.chunks(CHUNK).map(<[u8]>::to_vec));
        }
        let mut wire = Vec::new();
        let mut files = vec![];
        for (i, name) in NAMES.into_iter().enumerate() {
            ready
                .with_local(id, active, |v| {
                    assert_eq!(v.closure_id(), model.closure_id());
                    let live = v.files().iter().find(|f| f.path() == name).unwrap();
                    assert_eq!(live.role(), file_role(i));
                    let mut file = model.file(name, live.role()).unwrap();
                    assert_eq!(file.manifest_id(), live.manifest_id());
                    let data = read_sealed(&mut file, 2_000_000);
                    let sha = hex(sum(&data));
                    logical += data.len() as u64;
                    distinct.extend(data.chunks(CHUNK).map(<[u8]>::to_vec));
                    let expected = &self.plan["files"][selected][name];
                    assert_eq!(expected["sha256"], sha);
                    assert_eq!(expected["bytes"], data.len());
                    files.push(json!({"name":name,"sha256":sha,"bytes":data.len()}));
                    wire.extend_from_slice(&(data.len() as u64).to_be_bytes());
                    wire.extend_from_slice(&data);
                })
                .unwrap();
        }
        assert_eq!(model.snapshot_bytes() + config.snapshot_bytes(), logical);
        let resident: u64 = distinct.iter().map(|v| v.len() as u64).sum();
        assert_eq!(resident, ready.usage().unique_payload_bytes);
        let mut child = Command::new(self.python)
            .current_dir(self.hepta)
            .args([
                "-sB",
                "-c",
                include_str!("consumer.py"),
                mode,
                if selected == 0 { "initial" } else { "selected" },
            ])
            .args(self.datasets)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        child.stdin.take().unwrap().write_all(&wire).unwrap();
        let result = child.wait_with_output().unwrap();
        assert!(result.status.success());
        let data: Value = serde_json::from_slice(&result.stdout).unwrap();
        assert_eq!(data["mode"], mode);
        assert_eq!(
            data["state"],
            if selected == 0 { "initial" } else { "selected" }
        );
        assert_eq!(data["wire"], hex(sum(&wire)));
        json!({"v":selected,"model":hex(model.closure_id()),"configuration":hex(config.closure_id()),
        "task":hex(id),"files":files,"bytes":resident,"logical":logical,"distinct":distinct.len(),"result":data})
    }
}

fn hash(x: &Value) -> [u8; 64] {
    Sha512::digest(serde_json::to_vec(x).unwrap()).into()
}

fn material(i: usize, candidate: [u8; 64], source: &Value, run: &Value) -> Evidence {
    let mut rows = vec![];
    for name in ["dsads", "mhealth"] {
        rows.push(json!({"study":name,"reference":source["inputs"][name],
            "body":source["files"][i],"candidate":long(&candidate)}));
    }
    Evidence {
        evaluation: Some(hash(&json!(rows))),
        reproduction: Some(hash(run)),
        ..Evidence::default()
    }
}

fn compare(x: &Value, y: &Value) -> Value {
    let mut parts = vec![];
    for (name, people) in [("dsads", 8), ("mhealth", 10)] {
        let a = &x["result"]["tasks"][name];
        let b = &y["result"]["tasks"][name];
        let mut per = vec![0.; people];
        let mut seeds = [0.; 3];
        assert_eq!(a["counts"], b["counts"]);
        for (j, mean) in per.iter_mut().enumerate() {
            let n = a["counts"][j].as_u64().unwrap();
            assert!(n > 0);
            for (s, delta) in seeds.iter_mut().enumerate() {
                let old = a["hits"][s][j].as_u64().unwrap();
                let new = b["hits"][s][j].as_u64().unwrap();
                assert!(old <= n && new <= n);
                let d = (new as f64 - old as f64) / (n as f64);
                *mean += d / 3.;
                *delta += d / (people as f64);
            }
        }
        let total: f64 = per.iter().sum();
        let pass = total > 0. && seeds.iter().all(|v| *v > 0.) && per.iter().all(|v| total > *v);
        parts.push(
            json!({"name":name,"pass":pass,"person":per,"seeds":seeds,"mean":total/people as f64}),
        );
    }
    let favorable = parts.iter().all(|a| a["pass"] == true);
    json!({"positive_on_both":favorable,"parts":parts,"scope":"local comparison only"})
}

fn run(args: &[String], source: &Value, initial: bool) {
    let expected: Value = serde_json::from_slice(&fs::read("catalog.json").unwrap()).unwrap();
    let versions: [Version; 2] = std::array::from_fn(|i| {
        let v = Version::decode(&fs::read(format!("v{i}.tcv")).unwrap()).unwrap();
        assert_eq!(expected[i]["id"], long(&v.commitment()));
        v
    });
    let policy = policy(&versions[0]);
    let db = Store::open(Path::new("receiver.sqlite"), cache()).unwrap();
    let mut pool = da::CellResidencyV1::new(limits_ram()).unwrap();
    let cancel = AtomicBool::new(false);
    let environment = versions[0].environment();
    let config = loader(environment, vec![Role::Configuration]);
    let mut transfers = vec![fetch(
        initial,
        environment,
        &config,
        &db,
        &mut pool,
        &cancel,
    )];
    let mut pins = vec![];
    for v in &versions {
        policy.boundary().verify_version(v).unwrap();
        let c = v.model().closure();
        let pin = loader(c, roles());
        transfers.push(fetch(initial, c, &pin, &db, &mut pool, &cancel));
        let r = v
            .verify_cached(
                &db,
                &Loader {
                    commitment: v.commitment(),
                    model: &pin,
                    environment: &config,
                },
                limits().release,
            )
            .unwrap();
        assert_eq!(r.commitment, v.commitment());
        assert_eq!(r.manifests, 7);
        pins.push(pin);
    }
    drop(db);
    let access = Access {
        pool: &pool,
        config: &config,
        plan: source,
        cancel: &cancel,
        python: &args[0],
        hepta: &args[1],
        datasets: &args[2..],
    };
    let work = std::env::current_dir().unwrap().join("decisions");
    let path = work.join("adoption.sqlite");
    if initial {
        fs::create_dir(&work).unwrap();
        for (i, pin) in pins.iter().enumerate() {
            let trial = access.read(pin, sum(format!("paired-trial-{i}").as_bytes()), "review");
            assert_eq!(trial["result"]["members"], 27);
            fs::write(
                format!("trial{i}.json"),
                serde_json::to_vec(&trial).unwrap(),
            )
            .unwrap();
            eprintln!("review {i} completed");
        }
    }
    let studies: [Value; 2] = std::array::from_fn(|i| {
        serde_json::from_slice(&fs::read(format!("trial{i}.json")).unwrap()).unwrap()
    });
    let result = compare(&studies[0], &studies[1]);
    // This is a replay of a specific observed negative transfer outcome.
    // A favorable outcome does not grant automatic upgrade authority.
    assert_eq!(result["positive_on_both"], false);
    let mut receipts = vec![];
    let mut refs = vec![];
    let mut owner = if initial {
        let mut agent = Owner::create(&path, &policy).unwrap();
        fs::write("floor0.bin", agent.snapshot().unwrap().encode()).unwrap();
        let mut last = None;
        for (i, v) in versions.iter().enumerate() {
            let record = material(i, v.commitment(), source, &studies[i]);
            let commit = record.commitment();
            let r = agent.observe_candidate(v, last, record).unwrap();
            assert_eq!(r.evidence, commit);
            assert_eq!(r.candidate, v.commitment());
            refs.push(long(&r.evidence));
            last = Some(v.commitment());
        }
        agent
    } else {
        let floor = Snapshot::decode(&fs::read("floor3.bin").unwrap()).unwrap();
        Owner::open(&path, &policy, &floor).unwrap()
    };
    for (j, (action, k)) in [
        (Action::Adopt, 0usize),
        (Action::Defer, 1),
        (Action::Retain, 0),
    ]
    .into_iter()
    .enumerate()
    {
        let prior = Snapshot::decode(&fs::read(format!("floor{j}.bin")).unwrap()).unwrap();
        let id = sum(format!("local-transfer-review-{j}").as_bytes());
        let candidate = versions[k].commitment();
        let evidence = material(k, candidate, source, &studies[k]).commitment();
        let mut set = Sha512::new();
        set.update(b"TRNM/Cell/LocalCandidateEvidenceSet/v1\0");
        set.update(candidate);
        set.update(evidence);
        let tag: [u8; 64] = set.finalize().into();
        let review = hash(&json!({"decision":j,"evidence":long(&evidence),"comparison":result}));
        let r = owner.decide(id, &prior, action, candidate, review).unwrap();
        assert_eq!(r.evidence_set_commitment(), tag);
        assert_eq!(r.after().selected(), Some(versions[0].commitment()));
        assert_eq!(r.after().revision(), (j + 1) as u64);
        let file = format!("floor{}.bin", j + 1);
        if initial {
            fs::write(&file, r.after().encode()).unwrap();
        }
        assert_eq!(fs::read(file).unwrap(), r.after().encode());
        receipts.push(json!({"index":j,"action":format!("{action:?}"),"candidate":long(&candidate),
           "evidence":long(&evidence),"set":long(&tag),"review":long(&review),"request":hex(id),"floor":long(&r.after().encode())}));
    }
    let floor = owner.snapshot().unwrap();
    assert_eq!(floor.revision(), 3);
    assert_eq!(floor.selected(), Some(versions[0].commitment()));
    let output = owner
        .with_selected_guard(&floor, &versions[0], &execution(), || {
            Ok(access.read(&pins[0], sum(b"post-review-local-evaluation"), "consume"))
        })
        .unwrap();
    assert_eq!(owner.snapshot().unwrap(), floor);
    assert_eq!(output["result"]["members"], 2);
    println!(
        "{}",
        json!({"initial":initial,"transfers":transfers,"refs":refs,"comparison":result,"decisions":receipts,"guarded":output})
    );
}
fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let catalog_bytes = fs::read("pins.json").unwrap();
    assert_eq!(hex(sum(&catalog_bytes)), args[1]);
    let pins: Value = serde_json::from_slice(&catalog_bytes).unwrap();
    match args[0].as_str() {
        "catalog" if args.len() == 3 => catalog(Path::new(&args[2]), &pins),
        "evaluate" | "reopen" if args.len() == 6 => run(&args[2..], &pins, args[0] == "evaluate"),
        _ => panic!("run through the paired benchmark driver"),
    }
}
