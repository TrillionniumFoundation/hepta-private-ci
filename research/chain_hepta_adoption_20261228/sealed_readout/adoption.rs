//! TCV1 readout trial in an isolated local adoption journal.
//! The pinned environment here is build metadata for the toy numeric readout.
//! A successful journal action confers no right to deploy or settle anything.
use super::*;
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
        node_software: sum(include_bytes!("sealed.rs")),
        protocol_configuration: sum(&[
            include_bytes!("adoption.rs").as_slice(),
            include_bytes!("adoption/traces.rs").as_slice(),
        ]
        .concat()),
    }
}
fn limits_ram() -> da::CellResidencyConfigV1 {
    da::CellResidencyConfigV1 {
        max_resident_bytes: 200_000,
        max_resident_closures: 3,
        max_chunk_references: 32,
    }
}
fn logical(name: &str) -> String {
    name.replace(".old.", ".head.").replace(".new.", ".head.")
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
fn candidate(
    store: &Store,
    source: &Path,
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
    let mut manifests = config.to_vec();
    let mut files = vec![];
    for (name, pin) in PINS {
        if name.contains(if v == 1 { ".new." } else { ".old." }) {
            continue;
        }
        let m = store
            .pack_file(&source.join(name), ctx.clone(), CHUNK as u32)
            .unwrap();
        assert_eq!(hex(m.payload_sha256()), pin);
        store.verify_complete(&m).unwrap();
        let (role, dependencies) = if name == "CASES.json" {
            (Role::Configuration, vec![1, 2, 3, 4])
        } else if name.ends_with(".frame.json") {
            (Role::Preprocessor, vec![])
        } else {
            (Role::Adapter, vec![])
        };
        files.push(file(&m, logical(name), role, dependencies));
        manifests.push(m);
    }
    files.sort_by(|a, b| a.path.cmp(&b.path));
    let c = Closure::new(ctx, v, profile(), vec![0], files).unwrap();
    let root = Root::new(c, parent.iter().map(|p| p.id()).collect()).unwrap();
    if let Some(p) = parent {
        root.verify_parent_roots(std::slice::from_ref(p)).unwrap();
    }
    manifests.sort_by_key(Manifest::id);
    Version::new(root, env.clone(), manifests).unwrap()
}
pub(super) fn catalog(folder: &str) {
    let path = Path::new("origin.sqlite");
    assert!(!path.exists());
    let db = Store::open(path, cache()).unwrap();
    let (env, config) = build_environment(&db);
    let base = candidate(&db, Path::new(folder), &env, &config, None);
    let successor = candidate(&db, Path::new(folder), &env, &config, Some(base.model()));
    let boundary = Boundary::new(&base, vec![Role::Adapter], execution(), 103260, 9).unwrap();
    boundary.verify_version(&successor).unwrap();
    for ver in [&base, &successor] {
        let v = ver.model().closure().selected_generation();
        let name = format!("v{v}.tcv");
        assert!(!Path::new(&name).exists());
        fs::write(name, ver.encode()).unwrap();
        println!(
            "{}",
            json!({"v":v,"commitment":long(&ver.commitment()),"root":hex(ver.model().id()),"closure":hex(ver.model().closure().id()),"environment":hex(env.id()),"wire_bytes":ver.encode().len()})
        );
    }
}

const PUBLISHED: [&str; 2] = [
    "42d2b3c514799c53609d200c311337d87a06c252eae4ff0d4c14ea7c708973a70e6030e5bd95a74c9b704c600ce306ca7c6fbfefd6045a018ed9f06383b4fdf0",
    "1ae253cff19011071277589a53eb493666ae6f9494892679900205a39e1aca4354729761206a7d996d51e16acfa51ae389e840d0ec4a4950f11aeef7b984a799",
];
fn catalog_version(i: usize) -> Version {
    let v = Version::decode(&fs::read(format!("v{}.tcv", i + 1)).unwrap()).unwrap();
    assert_eq!(long(&v.commitment()), PUBLISHED[i]);
    v
}
fn loader(cl: &Closure, required_roles: Vec<Role>) -> Pin {
    Pin {
        closure_id: cl.id(),
        context: cl.release().context().clone(),
        selected_generation: cl.selected_generation(),
        loader_profile: cl.loader_profile(),
        required_roles,
        max_payload_bytes: 110_000,
        max_chunks: 9,
    }
}
fn binding(ver: &Version, store: &Store, model: &Pin, env: &Pin) -> Value {
    let expected = Loader {
        commitment: ver.commitment(),
        model,
        environment: env,
    };
    let r = ver
        .verify_cached(store, &expected, limits().release)
        .unwrap();
    assert_eq!(r.manifests, 7);
    assert_eq!(r.chunks, 12);
    assert_eq!(
        r.payload_bytes,
        26_541
            + if model.selected_generation == 1 {
                103_246
            } else {
                103_260
            }
    );
    json!({"version":model.selected_generation,"commitment":long(&r.commitment),
        "model_root":hex(r.model_root),"env":hex(r.environment_closure),
        "manifests":r.manifests,"chunks":r.chunks,"bytes":r.payload_bytes})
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
fn guarded_read(
    pool: &da::CellResidencyV1,
    active: &Pin,
    env: &Pin,
    id: da::CellDigestV1,
    cancel: &AtomicBool,
) -> Value {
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
                max_snapshot_bytes: 103260,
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
                max_snapshot_bytes: 26541,
                max_files: 2,
            },
            cut,
            cancel,
        )
        .unwrap();
    assert_eq!(config.snapshot_bytes(), 26541);
    for (name, expected) in CONFIG {
        ready
            .with_local(id, env, |v| {
                assert_eq!(v.closure_id(), config.closure_id());
                let mut file = config.file(name, Role::Configuration).unwrap();
                assert_eq!(read_sealed(&mut file, 26541), expected);
            })
            .unwrap();
    }
    let mut reads = vec![];
    let tag = if active.selected_generation == 1 {
        "old"
    } else {
        "new"
    };
    let rows = evaluate(tag, |name, limit| {
        let stable = logical(name);
        let bytes = ready
            .with_local(id, active, |v| {
                assert_eq!(v.closure_id(), model.closure_id());
                let live = v.files().iter().find(|f| f.path() == stable).unwrap();
                let mut file = model.file(&stable, live.role()).unwrap();
                assert_eq!(file.manifest_id(), live.manifest_id());
                let data = read_sealed(&mut file, limit);
                let hash = hex(sum(&data));
                assert!(PINS.contains(&(name, hash.as_str())));
                reads.push(json!({"declared":stable,"name":name,"sha256":hash,"bytes":data.len()}));
                data
            })
            .unwrap();
        Ok(bytes)
    })
    .unwrap();
    assert_eq!(reads.len(), 5);
    assert_eq!(
        ready.usage().unique_payload_bytes,
        model.snapshot_bytes() + config.snapshot_bytes()
    );
    json!({"selected":active.selected_generation,"closure":hex(model.closure_id()),"env":hex(config.closure_id()),
           "bytes":ready.usage().unique_payload_bytes,"task":hex(id),"files":reads,"rows":rows})
}

const PLAN: [(Action, usize, usize); 5] = [
    (Action::Adopt, 0, 0),
    (Action::Defer, 1, 0),
    (Action::Adopt, 1, 1),
    (Action::Retain, 1, 1),
    (Action::Rollback, 0, 0),
];
fn local_policy(anchor: &Version) -> Policy {
    let bound = Boundary::new(anchor, vec![Role::Adapter], execution(), 103260, 9).unwrap();
    Policy::new(
        sum(b"fixture-node-only"),
        sum(b"explicit-five-decisions-v1"),
        sum(b"two-local-readout-versions"),
        bound,
    )
    .unwrap()
    .with_limits(2, 5)
    .unwrap()
}
fn floor(index: usize) -> String {
    format!("floor-{index}.bin")
}
fn floor_read(index: usize) -> Snapshot {
    Snapshot::decode(&fs::read(floor(index)).unwrap()).unwrap()
}
fn record_floor(index: usize, snap: &Snapshot) {
    assert_eq!(snap.revision(), index as u64);
    let path = floor(index);
    assert!(!Path::new(&path).exists());
    fs::write(&path, snap.encode()).unwrap();
    assert_eq!(floor_read(index), *snap);
}
fn request(n: usize) -> [u8; 32] {
    sum(format!("qualification-action-{n}").as_bytes())
}
fn review(n: usize) -> [u8; 64] {
    let (action, which, expected) = PLAN[n];
    Sha512::digest(format!(
        "isolated readout qualification only / {n} / {action:?} / {} / {}",
        PUBLISHED[which], PUBLISHED[expected]
    ))
    .into()
}

// The fixture records one observation per candidate. A receipt binds
// that observation to its candidate in a separate set commitment.
fn singleton(candidate: [u8; 64]) -> [u8; 64] {
    let mut state = Sha512::new();
    state.update(b"TRNM/Cell/LocalCandidateEvidenceSet/v1\0");
    state.update(candidate);
    state.update(Evidence::default().commitment());
    state.finalize().into()
}

pub(super) fn step(n: usize) {
    assert!(n < PLAN.len());
    let start = Instant::now();
    let versions = [catalog_version(0), catalog_version(1)];
    let policy = local_policy(&versions[0]);
    let init = n == 0;
    let (action, target, choice) = PLAN[n];
    let dbpath = Path::new("receiver.sqlite");
    assert_eq!(dbpath.exists(), !init);
    let db = Store::open(dbpath, cache()).unwrap();
    let mut pool = da::CellResidencyV1::new(limits_ram()).unwrap();
    let cancelled = AtomicBool::new(false);
    let env = versions[0].environment();
    let ep = loader(env, vec![Role::Configuration]);
    let mut fetched = vec![fetch(init, env, &ep, &db, &mut pool, &cancelled)];
    let mut scans = vec![];
    let mut pins = vec![];
    for version in &versions {
        policy.boundary().verify_version(version).unwrap();
        let cl = version.model().closure();
        let pin = loader(cl, roles());
        fetched.push(fetch(init, cl, &pin, &db, &mut pool, &cancelled));
        scans.push(binding(version, &db, &pin, &ep));
        pins.push(pin);
    }
    drop(db);
    let journal = std::env::current_dir()
        .unwrap()
        .join("ledger")
        .join("adoption.sqlite");
    let mut owner = if init {
        fs::create_dir("ledger").unwrap();
        let mut initial = Owner::create(&journal, &policy).unwrap();
        let mut parent = None;
        for version in &versions {
            let seen = initial
                .observe_candidate(version, parent, Evidence::default())
                .unwrap();
            assert_eq!(seen.candidate, version.commitment());
            assert_eq!(seen.parent, parent);
            parent = Some(seen.candidate);
        }
        record_floor(0, &initial.snapshot().unwrap());
        initial
    } else {
        Owner::open(&journal, &policy, &floor_read(n)).unwrap()
    };
    let before = owner.snapshot().unwrap();
    assert_eq!(before, floor_read(n));
    let candidate = versions[target].commitment();
    let receipt = owner
        .decide(request(n), &before, action, candidate, review(n))
        .unwrap();
    let selected = versions[choice].commitment();
    assert_eq!(receipt.after().selected(), Some(selected));
    assert_eq!(receipt.before(), &before);
    let current = owner.snapshot().unwrap();
    assert_eq!(receipt.after(), &current);
    record_floor(n + 1, &current);
    // Re-read every preceding decision by its original key. Returning an
    // old receipt does not provide authority for the following consumption.
    for (j, &(a, index, _)) in PLAN[..=n].iter().enumerate() {
        let previous = floor_read(j);
        let replay = owner
            .decide(
                request(j),
                &previous,
                a,
                versions[index].commitment(),
                review(j),
            )
            .unwrap();
        assert_eq!(replay.request_id(), request(j));
        assert_eq!(replay.before(), &previous);
        assert_eq!(replay.after(), &floor_read(j + 1));
        assert_eq!(replay.action(), a);
        assert_eq!(replay.candidate(), versions[index].commitment());
        assert_eq!(replay.review_commitment(), review(j));
        assert_eq!(
            replay.evidence_set_commitment(),
            singleton(versions[index].commitment())
        );
    }
    assert_eq!(owner.snapshot().unwrap(), current);
    let task = sum(format!("isolated-owner-readout-{n}").as_bytes());
    let held = Instant::now();
    let readout = owner
        .with_selected_guard(&current, &versions[choice], &execution(), || {
            Ok(guarded_read(&pool, &pins[choice], &ep, task, &cancelled))
        })
        .unwrap();
    let guard_us = held.elapsed().as_micros();
    assert_eq!(owner.snapshot().unwrap(), current);
    drop(owner);
    let mut reopened = Owner::open(&journal, &policy, &current).unwrap();
    assert_eq!(reopened.snapshot().unwrap(), current);
    println!(
        "{}",
        json!({
            "revision": current.revision(), "operation": format!("{action:?}"),
            "candidate": long(&candidate), "selected": long(&selected),
            "before_sha256": hex(sum(&before.encode())), "after_sha256": hex(sum(&current.encode())),
            "review": long(&review(n)), "evidence_set":long(&receipt.evidence_set_commitment()), "request": hex(request(n)), "replayed": n+1,
            "readback": scans, "loads": fetched, "result": readout, "guard_us": guard_us,
            "elapsed_us": start.elapsed().as_micros()
        })
    );
}

pub(super) mod traces;
