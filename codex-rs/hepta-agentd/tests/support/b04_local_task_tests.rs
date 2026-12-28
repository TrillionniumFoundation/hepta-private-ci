//! Explicit local test fixture. No executable path, endpoint or command is loaded.
use std::fs;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;
use std::time::Duration;

use anyhow::Result;
use anyhow::ensure;
use codex_hepta_contracts::Sha256Digest;

use super::pon_stage::Stage;

const REFERENCE: &str = "24a42d087dc665b8a0969149fea6bf79e66a83644b9385e301c01cf01cfb85bf";
const PRE: &str = "aefffb5252e2fe3144fc1b48f806080fa67d4fd5e77f07b8a9a6fbd6c97d13ff";
const SUBMIT: &str = "40f8c6d66634a061c789569cc3c8d51dd7ee8a641b1cdc6d074baad44c1e2a58";
const COLD: &str = "99a86536c24d670984eb4b13e8ef4b791fb70a83ba5507eb73728dd3d811e092";
const BLOCK: &str = "02e976659a93672983ada9714b478364db13573c40eb380be2ca2f0e68a5a28d";

pub(super) struct Exchange {
    root: PathBuf,
    tag: Vec<u8>,
    uid: u32,
}

pub(super) struct Observation {
    pub(super) suffix: String,
    binding: String,
}

impl Exchange {
    pub(super) fn open() -> Result<Self> {
        let tmp = std::env::temp_dir();
        let root = tmp.join("b04-chain-v1");
        let witness = tempfile::tempdir()?;
        let uid = fs::metadata(witness.path())?.uid();
        for dir in [&tmp, &root] {
            let meta = fs::symlink_metadata(dir)?;
            ensure!(dir.is_absolute() && dir.canonicalize()?.as_path() == dir.as_path());
            ensure!(meta.is_dir() && meta.uid() == uid && meta.mode() & 0o777 == 0o700);
        }
        ensure!(fs::read_dir(&root)?.count() == 1, "expected fresh harness");
        let mut ex = Self {
            root,
            tag: Vec::new(),
            uid,
        };
        let tag = ex.read("opt-in", 64)?;
        ensure!(
            tag.iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b))
        );
        ex.tag = tag;
        Ok(ex)
    }

    fn read(&self, name: &str, size: usize) -> Result<Vec<u8>> {
        let path = self.root.join(name);
        let m = fs::symlink_metadata(&path)?;
        ensure!(m.is_file() && m.uid() == self.uid && m.mode() & 0o777 == 0o600);
        ensure!(m.len() == size as u64);
        let mut data = Vec::new();
        fs::File::open(path)?
            .take((size + 1) as u64)
            .read_to_end(&mut data)?;
        ensure!(data.len() == size);
        Ok(data)
    }

    fn write_once(&self, name: &str, data: &[u8]) -> Result<()> {
        let mut file = fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(self.root.join(name))?;
        file.write_all(data)?;
        file.sync_all()?;
        Ok(())
    }

    fn marker(&self, label: &[u8], data: &[u8]) -> String {
        let bytes = [label, b"\0", self.tag.as_slice(), data].concat();
        Sha256Digest::for_bytes(&bytes).as_str().to_owned()
    }

    async fn wait(&self, name: &str) -> Result<Vec<u8>> {
        tokio::time::timeout(Duration::from_secs(20), async {
            while !self.root.join(name).try_exists()? {
                tokio::time::sleep(Duration::from_millis(25)).await;
            }
            self.read(name, 64)
        })
        .await?
    }

    fn pinned(&self, name: &str, n: usize, sha: &str) -> Result<Vec<u8>> {
        let bytes = self.read(name, n)?;
        ensure!(Sha256Digest::for_bytes(&bytes).as_str() == sha);
        Ok(bytes)
    }

    pub(super) async fn publish(&self, stage: &Stage) -> Result<()> {
        let wire = stage.read_staged_reference().await?;
        ensure!(wire.len() == 474 && Sha256Digest::for_bytes(&wire).as_str() == REFERENCE);
        self.write_once("reference.json", &wire)?;
        self.write_once(
            "request.ready",
            self.marker(b"B04_REQUEST", &wire).as_bytes(),
        )?;
        eprintln!("B04_CHAIN reference_from_spool=true");
        Ok(())
    }

    pub(super) async fn before_next(&self) -> Result<Observation> {
        let ready = self.wait("next.ready").await?;
        let initial = self.pinned("task-0.json", 1663, PRE)?;
        let submitted = self.pinned("task-1.json", 1719, SUBMIT)?;
        let cold = self.pinned("task-2.json", 1904, COLD)?;
        let last = self.pinned("task-3.json", 1904, COLD)?;
        ensure!(cold == last);
        let binding = self.marker(b"B04_NEXT", &last);
        ensure!(ready == binding.as_bytes());
        let pre: serde_json::Value = serde_json::from_slice(&initial)?;
        let tx: serde_json::Value = serde_json::from_slice(&submitted)?;
        let status: serde_json::Value = serde_json::from_slice(&last)?;
        ensure!(
            pre["result"]["stored_exact"] == false && pre["result"]["active_chain_member"] == false
        );
        ensure!(pre["result"]["active_tip_height"] == 1);
        ensure!(tx["result"]["state"]["tip"] == BLOCK && tx["result"]["state"]["height"] == 2);
        ensure!(status["production_activation"] == false && status["local_owner_only"] == true);
        let result = &status["result"];
        ensure!(result["stored_exact"] == true && result["active_chain_member"] == true);
        ensure!(result["active_tip"] == BLOCK && result["block"] == BLOCK);
        ensure!(
            result["active_depth"] == 0
                && result["active_tip_height"] == 2
                && result["generation"] == 2
        );
        for field in [
            "confirmation_authority",
            "execution_authority",
            "finality_authority",
            "global_absence_authority",
            "production_activation",
        ] {
            ensure!(result[field] == false);
        }
        let digest = Sha256Digest::for_bytes(&last);
        let suffix = format!(
            " Local fixture block {BLOCK} at height 2. Readback {}. Session {binding}.",
            digest.as_str()
        );
        eprintln!("B04_CHAIN cold_reads=2 present=true height=2 local_only=true");
        Ok(Observation { suffix, binding })
    }

    pub(super) async fn after_stop(&self, observation: &Observation, stage: &Stage) -> Result<()> {
        stage.check().await?;
        self.write_once(
            "stop.ready",
            self.marker(b"B04_STOP", observation.binding.as_bytes())
                .as_bytes(),
        )?;
        let ack = self.wait("stop.done").await?;
        let status = self.pinned("task-4.json", 1904, COLD)?;
        ensure!(ack == self.marker(b"B04_AFTER", &status).as_bytes());
        ensure!(status == self.pinned("task-3.json", 1904, COLD)?);
        stage.check().await?;
        eprintln!("B04_CHAIN stop_observed=true status_unchanged=true reference_deliveries=1");
        Ok(())
    }
}
