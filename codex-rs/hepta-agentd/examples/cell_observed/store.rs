//! New files only. Replays load the recorded observations without dispatching any stage.
use super::*;
use std::fs::File;
use std::io::Write;
use std::process::Command;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub struct Run {
    pub python: PathBuf,
    pub code: PathBuf,
    pub libs: PathBuf,
    pub data: PathBuf,
    pub root: PathBuf,
    pub generation: i64,
    pub replay: bool,
    pub(super) split: Option<handoff::Split>,
}

pub fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("wall clock")
        .as_secs()
}

pub fn read(path: &Path) -> Vec<u8> {
    let meta = path.symlink_metadata().expect("observed file");
    assert!(meta.is_file() && meta.len() <= 4 * 1024 * 1024);
    let bytes = std::fs::read(path).expect("observed bytes");
    assert_eq!(u64::try_from(bytes.len()).expect("byte count"), meta.len());
    bytes
}

impl Run {
    fn replaying(&self) -> bool {
        self.split
            .as_ref()
            .map_or(self.replay, handoff::Split::replay)
    }

    pub fn read(&self, name: &str) -> Vec<u8> {
        read(&self.root.join(name))
    }

    pub fn digest(&self, name: &str) -> Digest32 {
        Digest32::of_bytes(&self.read(name))
    }

    pub fn snapshot(&self, name: &str, value: &[u8]) {
        if self.replaying()
            && !(name == "summary.json"
                && self
                    .split
                    .as_ref()
                    .is_some_and(handoff::Split::write_summary))
        {
            assert_eq!(self.read(name), value);
        } else {
            let mut f = File::create_new(self.root.join(name)).expect("fresh artifact");
            f.write_all(value).expect("write");
            f.sync_all().expect("artifact retention");
            File::open(&self.root)
                .expect("run directory")
                .sync_all()
                .expect("directory retention");
            assert_eq!(self.read(name), value);
        }
    }

    pub fn observed(&self, name: &str, live: u64) -> u64 {
        if !self.replaying() {
            self.snapshot(name, &live.to_le_bytes());
        }
        u64::from_le_bytes(self.read(name).try_into().expect("measurement"))
    }

    pub fn port(&self, name: &str) {
        if self.replaying() {
            return;
        }
        if let Some(split) = &self.split {
            split.port(name);
        }
        let status = Command::new(&self.python)
            .arg("-B")
            .arg(self.code.join("observed_port.py"))
            .arg(name)
            .arg(self.generation.to_string())
            .arg(&self.data)
            .arg(&self.libs)
            .arg(&self.root)
            .env("OPENBLAS_NUM_THREADS", "1")
            .env("OMP_NUM_THREADS", "1")
            .env("MKL_NUM_THREADS", "1")
            .status()
            .expect("isolated role");
        assert!(status.success(), "role failed {name}");
    }

    pub fn code_pin(&self) -> Digest32 {
        let mut combined = Vec::new();
        for name in [
            "observed_port.py",
            "fashion.py",
            "live_roles.py",
            "mnist.py",
            "native_evidence.py",
            "views.py",
            "writers.py",
            "hia_build.json",
            "evidence_build.json",
            "OBSERVED_PROTOCOL.md",
            "FASHION_PROTOCOL.md",
            "g1.json",
            "g2.json",
        ] {
            combined.extend_from_slice(Digest32::of_bytes(&read(&self.code.join(name))).as_array());
        }
        for manifest in ["hia_build.json", "evidence_build.json"] {
            let item: Value =
                serde_json::from_slice(&read(&self.code.join(manifest))).expect("build pins");
            for name in [
                "credit",
                "gain_predict",
                "gain_memory",
                "view_gate",
                "vote_encoder",
                "vote_loss",
                "claim_read",
                "serve_claim",
                "evidence_tick",
                "evidence_verdict",
            ] {
                if let Some(digest) = item["modules"].get(name) {
                    let bytes = read(&self.libs.join(format!("{name}.so")));
                    let actual = Digest32::of_bytes(&bytes);
                    assert_eq!(
                        digest["shared_sha256"].as_str(),
                        Some(actual.to_string().as_str())
                    );
                    combined.extend_from_slice(actual.as_array());
                }
            }
        }
        Digest32::of_bytes(&combined)
    }
}

pub fn record(
    run: &Run,
    c: &mut Coordinator,
    scope: &FrozenLearningScopeV2,
    observation: Obs,
    evidence: Digest32,
) {
    let stage = observation.stage();
    let index = c.snapshot().receipts.len();
    let stamp = run.observed(&format!("s{index}.time"), now());
    let r = LearningIterationReceiptV1 {
        operation_id: c.snapshot().request.operation_id.clone(),
        predecessor: c.snapshot().head_digest,
        actor_id: c.snapshot().owners.owner(stage).clone(),
        observed_unix_seconds: stamp,
        evidence_digest: evidence,
        observation,
    };
    let serialized = learning_iteration_receipt_signing_bytes_v1(&r).expect("receipt encoding");
    let head = c.record(r.clone(), stamp).expect("stage");
    assert_eq!(c.record(r, stamp).expect("idempotent readback"), head);
    run.snapshot(&format!("s{index}.receipt"), &serialized);
    run.snapshot(&format!("s{index}.head"), head.as_array());
    let state = c.snapshot().clone();
    *c = Coordinator::from_snapshot(state.clone())
        .expect("reconstruct")
        .with_frozen_scope(scope.clone())
        .expect("same cell scope");
    assert_eq!(c.snapshot(), &state);
    if let Some(split) = &run.split {
        split.observe(c);
    }
}
