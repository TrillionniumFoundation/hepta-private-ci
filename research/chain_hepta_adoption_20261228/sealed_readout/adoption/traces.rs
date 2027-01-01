//! Extend the single physical trace to a supplied list of legal five-decision
//! paths. This runner is for a fresh private local experiment only.
use super::*;

const VERSIONS: usize = 2;
const DEPTH: usize = 5;
const ACTIONS: [Action; 4] = [
    Action::Adopt,
    Action::Defer,
    Action::Retain,
    Action::Rollback,
];

struct Local {
    policy: Policy,
    versions: [Version; VERSIONS],
    pool: da::CellResidencyV1,
    env: Pin,
    pins: Vec<Pin>,
    cancel: AtomicBool,
}
impl Local {
    fn load() -> Self {
        let versions = [catalog_version(0), catalog_version(1)];
        let policy = local_policy(&versions[0]);
        let mut pool = da::CellResidencyV1::new(limits_ram()).unwrap();
        let cancel = AtomicBool::new(false);
        let db = Store::open_read_only(Path::new("origin.sqlite")).unwrap();
        let env = loader(versions[0].environment(), vec![Role::Configuration]);
        pool.prepare_cached(&db, versions[0].environment(), &env, deadline(), &cancel)
            .unwrap();
        let mut pins = vec![];
        for v in &versions {
            policy.boundary().verify_version(v).unwrap();
            let cl = v.model().closure();
            let pin = loader(cl, roles());
            binding(v, &db, &pin, &env);
            pool.prepare_cached(&db, cl, &pin, deadline(), &cancel)
                .unwrap();
            pins.push(pin);
        }
        Self {
            policy,
            versions,
            pool,
            env,
            pins,
            cancel,
        }
    }

    fn trace(&self, path: &str, directory: &Path) -> Value {
        assert!(path.len() == DEPTH && path.bytes().all(|b| (b'0'..=b'7').contains(&b)));
        let home = directory.join(path);
        fs::create_dir(&home).unwrap();
        let filename = home.join("trace.sqlite");
        let mut owner = Owner::create(&filename, &self.policy).unwrap();
        let mut parent = None;
        for v in &self.versions {
            let observed = owner
                .observe_candidate(v, parent, Evidence::default())
                .unwrap();
            assert_eq!(observed.parent, parent);
            assert_eq!(observed.candidate, v.commitment());
            parent = Some(observed.candidate);
        }
        let initial = owner.snapshot().unwrap();
        let mut receipts: Vec<da::CellAdoptionReceiptV1> = vec![];
        let mut out = vec![];
        for (step, key) in path.bytes().enumerate() {
            let code = (key - b'0') as usize;
            let action = ACTIONS[code / 2];
            let target = code % 2;
            let candidate = self.versions[target].commitment();
            let identity = format!("local-trace-{path}-{step}");
            let id = sum(identity.as_bytes());
            let review_id: [u8; 64] =
                Sha512::digest(format!("numeric fixture / {identity} / {key}")).into();
            let before = owner.snapshot().unwrap();
            assert_eq!(before.revision(), step as u64);
            let r = owner
                .decide(id, &before, action, candidate, review_id)
                .unwrap();
            assert_eq!(r.evidence_set_commitment(), singleton(candidate));
            let now = r.after().clone();
            receipts.push(r);
            drop(owner);
            owner = Owner::open(&filename, &self.policy, &now).unwrap();
            assert_eq!(owner.snapshot().unwrap(), now);
            for old in &receipts {
                let prior = owner
                    .decide(
                        old.request_id(),
                        old.before(),
                        old.action(),
                        old.candidate(),
                        old.review_commitment(),
                    )
                    .unwrap();
                assert_eq!(prior, *old);
            }
            assert_eq!(owner.snapshot().unwrap(), now);
            let result = now.selected().map(|selected| {
                let i = self
                    .versions
                    .iter()
                    .position(|v| v.commitment() == selected)
                    .unwrap();
                let work = sum(format!("readout-{identity}").as_bytes());
                let value = owner
                    .with_selected_guard(&now, &self.versions[i], &execution(), || {
                        Ok(guarded_read(
                            &self.pool,
                            &self.pins[i],
                            &self.env,
                            work,
                            &self.cancel,
                        ))
                    })
                    .unwrap();
                assert_eq!(value["selected"], i + 1);
                let raw = serde_json::to_vec(&value["rows"]).unwrap();
                json!({"index":i, "row_sha":hex(sum(&raw)), "task":hex(work)})
            });
            assert_eq!(owner.snapshot().unwrap(), now);
            out.push(json!({"floor":long(&now.encode()),"use":result,"echoes":receipts.len()}));
        }
        json!({"trace":path,"initial":long(&initial.encode()),"states":out})
    }
}
pub(crate) fn run(manifest: &str, output: &str) {
    let input = fs::read_to_string(manifest).unwrap();
    let lines: Vec<_> = input.lines().collect();
    assert!(!lines.is_empty() && lines.len() <= 254 && lines.windows(2).all(|s| s[0] < s[1]));
    let case = Local::load();
    let directory = std::env::current_dir().unwrap().join(output);
    fs::create_dir(&directory).unwrap();
    for path in lines {
        println!("{}", case.trace(path, &directory));
    }
}
