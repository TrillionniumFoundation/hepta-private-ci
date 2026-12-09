//! Strict local task input. Each digest, feature and identifier is passed
//! through the original frozen-feature and single-head plan constructors.

use super::*;
use crate::neuron_microbatch::NeuronBatchHeadV1;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::sync::Arc;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ResearchTask {
    profile: String,
    client: NeuronEnvelopeClientConfigV2,
    output: PathBuf,
    plan: LocalPlan,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct LocalPlan {
    subject_id: String,
    scope_digest: [u8; 32],
    ndu_snapshot_digest: [u8; 32],
    generation: u64,
    authority_epoch: u64,
    encoder_digest: [u8; 32],
    tokenizer_digest: [u8; 32],
    normalizer_digest: [u8; 32],
    source_digest: [u8; 32],
    features_q24: Vec<i64>,
    worker_id: String,
    deadline_unix_ms: u64,
    request_id: String,
    reservation_id: String,
    head_digest: [u8; 32],
    expected_width: usize,
}

impl LocalPlan {
    fn freeze(self) -> Result<NeuronMicrobatchPlanV1> {
        let id = |value: String| {
            StableId::new(value).map_err(|_| "invalid local research plan identifier")
        };
        let identity = NeuronSnapshotIdentityV1 {
            subject_id: id(self.subject_id)?,
            scope_digest: Digest32::from_array(self.scope_digest),
            ndu_snapshot_digest: Digest32::from_array(self.ndu_snapshot_digest),
            generation: Generation::new(self.generation)
                .map_err(|_| "invalid local research generation")?,
            authority_epoch: self.authority_epoch,
            encoder_digest: Digest32::from_array(self.encoder_digest),
            tokenizer_digest: Digest32::from_array(self.tokenizer_digest),
            normalizer_digest: Digest32::from_array(self.normalizer_digest),
            source_digest: Digest32::from_array(self.source_digest),
        };
        let snapshot = NeuronFrozenFeatureV1::freeze(identity, self.features_q24)?;
        Ok(NeuronMicrobatchPlanV1::freeze(
            id(self.worker_id)?,
            Arc::new(snapshot),
            self.deadline_unix_ms,
            vec![NeuronBatchHeadV1 {
                request_id: id(self.request_id)?,
                reservation_id: id(self.reservation_id)?,
                head_digest: Digest32::from_array(self.head_digest),
                expected_width: self.expected_width,
            }],
        )?)
    }
}

fn ensure_absent(path: &Path) -> Result<()> {
    match fs::symlink_metadata(path) {
        Ok(_) => Err("local research output is already present".into()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(e) => Err(e.into()),
    }
}

fn persist_received(path: &Path, bytes: &[u8]) -> Result<()> {
    let parent = check_private_parent(path)?;
    let directory = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW)
        .open(parent)?;
    let expected_dir = directory.metadata()?;
    let mut pending = tempfile::NamedTempFile::new_in(parent)?;
    pending.as_file_mut().write_all(bytes)?;
    pending.as_file().sync_all()?;
    let now = fs::symlink_metadata(parent)?;
    if (now.dev(), now.ino()) != (expected_dir.dev(), expected_dir.ino())
        || now.mode() & 0o7777 != 0o700
    {
        return Err("local research output directory changed".into());
    }
    let file = pending.persist_noclobber(path)?;
    let named = fs::symlink_metadata(path)?;
    let actual = file.metadata()?;
    if !named.is_file()
        || named.uid() != rustix::process::geteuid().as_raw()
        || named.nlink() != 1
        || named.mode() & 0o7777 != 0o600
        || (named.dev(), named.ino()) != (actual.dev(), actual.ino())
    {
        return Err("published research output identity is uncertain".into());
    }
    directory
        .sync_all()
        .map_err(|_| "research output exists but its directory sync is uncertain")?;
    Ok(())
}

/// Receive the exact bytes over the verified client connection. Publication to
/// an absent 0600 path is atomic. A fresh worker can independently claim the
/// signed evidence through its original owner after reading that handoff.
pub async fn receive_local_research_task(config_path: &Path) -> Result<LocalResearchTransfer> {
    let uid = rustix::process::geteuid().as_raw();
    check_private_parent(config_path)?;
    let task: ResearchTask =
        serde_json::from_slice(&read_selected_private_file(config_path, uid)?)?;
    if task.profile != PROFILE || task.client.peer_uid != uid {
        return Err("invalid same-user local research task".into());
    }
    check_private_parent(&task.output)?;
    check_private_parent(&task.client.socket)?;
    ensure_absent(&task.output)?;
    let plan = task.plan.freeze()?;
    let binding = plan.final_use_binding();
    let pin = task.client.publication_sha256;
    let client = NeuronEnvelopeClientV2::from_config(task.client)?;
    let (bytes, envelope, peer) = client.acquire_exact(&plan).await?;
    persist_received(&task.output, &bytes)?;
    Ok(LocalResearchTransfer::observed(
        "received_private_handoff",
        peer,
        pin,
        binding,
        envelope.grant.grant.grant_id,
    ))
}
