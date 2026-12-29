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

const REFERENCE: &str = "1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f";
const PRE: &str = "bc014b83e21284bf3175e0d19855494be17dd70eaa5a5ceffee2b9527e798634";
const SUBMIT: &str = "13187e4e27d68bdb3b683dd85a5d0825fa48328cf1f2d80f44bdd9c83ae6d661";
const COLD: &str = "fe69ea751f3c68b37bcadf5ac893facac0386967d767eca0a456a6b4e590f6c8";
const BLOCK: &str = "40ad963127e512303afb7dcbdf2b1f33cf4fa20ad86c3d25e54d3029c187c767";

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

// Optional fifth child uses this read-only view of the same ephemeral test
// exchange. It has no submit or network endpoint and reads no arbitrary path.
impl Exchange {
    fn renewed_read(&self) -> Result<Observation> {
        let next = self.pinned("task-3.json", 1904, COLD)?;
        let stopped = self.pinned("task-4.json", 1904, COLD)?;
        let renewed = self.pinned("task-5.json", 1904, COLD)?;
        ensure!(renewed == stopped && stopped == next);
        let previous = self.marker(b"B04_NEXT", &next);
        ensure!(self.read("next.ready", 64)? == previous.as_bytes());
        ensure!(self.read("stop.done", 64)? == self.marker(b"B04_AFTER", &stopped).as_bytes());
        let data = [previous.as_bytes(), b"3", renewed.as_slice()].concat();
        let binding = self.marker(b"B04_RESUME", &data);
        ensure!(self.read("renew.done", 64)? == binding.as_bytes());
        ensure!(binding != previous);
        let suffix = format!(
            " Revision 3. Local fixture block {BLOCK} at height 2. Readback {COLD}. Prior NEXT {previous}. Renewal {binding}."
        );
        Ok(Observation { suffix, binding })
    }

    pub(super) fn child_read() -> Result<Observation> {
        let tmp = std::env::temp_dir();
        let root = tmp.join("b04-chain-v1");
        let witness = tempfile::tempdir()?;
        let uid = fs::metadata(witness.path())?.uid();
        for dir in [&tmp, &root] {
            let meta = fs::symlink_metadata(dir)?;
            ensure!(dir.is_absolute() && dir.canonicalize()?.as_path() == dir.as_path());
            ensure!(meta.is_dir() && meta.uid() == uid && meta.mode() & 0o777 == 0o700);
        }
        let mut view = Self {
            root,
            tag: Vec::new(),
            uid,
        };
        let tag = view.read("opt-in", 64)?;
        ensure!(
            tag.iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b))
        );
        view.tag = tag;
        view.renewed_read()
    }

    pub(super) async fn before_renewed(&self, previous: &Observation) -> Result<Observation> {
        let data = [previous.binding.as_bytes(), b"3"].concat();
        self.write_once("renew.ready", self.marker(b"B04_REGRANT", &data).as_bytes())?;
        self.wait("renew.done").await?;
        let observation = self.renewed_read()?;
        eprintln!("B04_RENEW fresh_read=true linked_to_next=true revision=3");
        Ok(observation)
    }

    pub(super) async fn after_response(&self, resumed: &Observation, stage: &Stage) -> Result<()> {
        stage.check().await?;
        self.write_once(
            "response.ready",
            self.marker(b"B04_RESPONSE", resumed.binding.as_bytes())
                .as_bytes(),
        )?;
        let ack = self.wait("response.done").await?;
        let current = self.pinned("task-6.json", 1904, COLD)?;
        ensure!(current == self.pinned("task-4.json", 1904, COLD)?);
        ensure!(current == self.pinned("task-5.json", 1904, COLD)?);
        let data = [resumed.binding.as_bytes(), current.as_slice()].concat();
        ensure!(ack == self.marker(b"B04_FINISH", &data).as_bytes());
        stage.check().await?;
        eprintln!("B04_RENEW after_response=true status_unchanged=true deliveries=1");
        Ok(())
    }
}
