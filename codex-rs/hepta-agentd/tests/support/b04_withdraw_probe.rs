#![cfg(test)]

//! Test-only reader. The separate process receives public caller pins over
//! stdin. It has no signing input, writer lease, effect grant or model bytes.
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use super::AgentId;
use super::AuthorityPosture;
use super::Digest32;
use super::Generation;
use super::LoadedTabularOperatorV1;
use super::OWNER_TIME;
use super::SCOPE;
use super::TabularPayloadPinV1;
use super::TestResult;
use super::art;
use super::id;
use super::memory;
use super::selection_fields;
use super::ticket_file;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Probe {
    pub fresh: bool,
    pub ticket_witness: [u8; 32],
    pub root: PathBuf,
    pub owner: PathBuf,
    pub workspace: PathBuf,
    pub consumer: String,
    pub policy: Sha256Digest,
    pub revision: u64,
    pub support: [u8; 32],
    pub selection: [u8; 32],
    pub selector_key: [u8; 32],
    pub owner_key: [u8; 32],
    pub scope: [u8; 32],
    pub binding: [u8; 32],
    pub floor: [u8; 32],
    pub predecessor: [u8; 32],
    pub floor_signature: Vec<u8>,
    pub payload: [u8; 32],
    pub artifact: [u8; 32],
    pub objective: [u8; 32],
    pub dataset: [u8; 32],
    pub sensor: [u8; 32],
    pub profile: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Observation {
    pub pid: u32,
    pub current: [u8; 32],
    pub value: Option<i64>,
    selection: [u8; 32],
}

impl Probe {
    pub fn launch(&self, expected: Digest32) -> TestResult<Observation> {
        let mut child = Command::new(std::env::current_exe()?)
            .args(["--ignored", "--exact", "reopen::read_only_reopen"])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let pid = child.id();
        assert_ne!(pid, std::process::id());
        let mut input = child.stdin.take().ok_or("missing probe stdin")?;
        let sent = input.write_all(&serde_json::to_vec(self)?);
        drop(input);
        let output = child.wait_with_output()?;
        assert!(
            output.status.success(),
            "B04 child failed: {} {}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        sent?;
        // A filter that accidentally selected zero tests cannot pass this check.
        let path = self.root.join(format!("reader-{pid}.json"));
        let result: Observation = serde_json::from_reader(File::open(path)?.take(4096))?;
        assert_eq!(result.pid, pid);
        assert_eq!(result.selection, self.selection);
        assert_eq!(result.current, expected.into_array());
        Ok(result)
    }

    // Match the fixed publication fixture's externally trusted public policy.
    // CURRENT is checked against the original independently retained signed
    // floor. Never promote a witness or a signer supplied by the ticket.
    fn reader(
        &self,
    ) -> TestResult<(
        art::ArtifactOwnerCurrentReaderV1,
        art::ArtifactOwnerTrustV1,
        art::TrustedArtifactSelectorV1,
    )> {
        let one = Generation::new(1)?;
        let signer = art::TrustedArtifactSignerV1 {
            signer_id: id("owner-authority"),
            verifying_key: self.owner_key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: 1,
            expires_at: 10_000,
            revoked_at: None,
        };
        let trust = art::ArtifactOwnerTrustV1 {
            registry_id: id("learning-artifacts"),
            withdrawal_scope_digest: Digest32::from_array(self.scope),
            minimum_registry_generation: one,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer.clone()],
        };
        let signed = art::SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            binding: Digest32::from_array(self.binding),
            witness: art::RegistryHeadWitnessV1 {
                registry_id: trust.registry_id.clone(),
                generation: Generation::new(if self.fresh { 3 } else { 1 })?,
                head_digest: Digest32::from_array(self.floor),
                predecessor_head_digest: Digest32::from_array(self.predecessor),
                authority_epoch: 1,
                signer_id: signer.signer_id,
                signing_key_digest: Digest32::of_bytes(&self.owner_key),
                issued_at: OWNER_TIME,
                expires_at: 1_000,
            },
            signature: self.floor_signature.as_slice().try_into()?,
        };
        let reader = art::ArtifactOwnerCurrentReaderV1::open_existing(
            &self.owner,
            trust.clone(),
            signed,
            OWNER_TIME,
        )?;
        let selector = art::TrustedArtifactSelectorV1 {
            selector_id: id("b04.selector"),
            verifying_key: self.selector_key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 100,
            revoked_at: None,
        };
        Ok((reader, trust, selector))
    }

    async fn observe(&self) -> TestResult<(Digest32, Option<i64>)> {
        let (reader, trust, selector) = self.reader()?;
        let policy = art::ArtifactSelectionVerifierV1::new(
            art::ArtifactSelectionTrustV1 {
                registry_id: trust.registry_id.clone(),
                withdrawal_scope_digest: trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![selector.clone()],
            },
            &trust,
        )?;
        let current = reader.current_registry_view(OWNER_TIME)?;
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031")
            .map_err(|error| error.to_string())?;
        let layout = codex_hepta_paths::HeptaFleetRoot::parse(self.root.join("source-fleet"))?
            .layout()
            .agent(&source_id);
        let source = memory::CognitiveStore::open(&layout).await?;
        let agent = AgentId::parse(&self.consumer).map_err(|error| error.to_string())?;
        let consumer = memory::FederationConsumerAccess::new(
            agent.clone(),
            memory::workspace_binding_digest(&self.workspace),
        );
        let purpose = memory::SharedExperiencePurposeV1::Replay {
            parameter_scope: SCOPE.to_owned(),
            artifact_consumer: agent,
        };
        let replay = source
            .read_shared_experience(&consumer, &self.policy, &purpose)
            .await?;
        assert_eq!(replay.policy_revision(), self.revision);
        assert_eq!(
            replay.source_support_digest().as_str(),
            Digest32::from_array(self.support).to_string()
        );
        source.revalidate_shared_experience(&replay).await?;

        let receipt = current.receipt();
        let mut ticket = selection_fields(self.fresh, &current, &trust, &selector)?;
        ticket.registry_head_digest = Digest32::from_array(self.floor);
        ticket.current_witness_digest = Digest32::from_array(self.ticket_witness);
        let expected = ticket.signing_bytes();
        let mut historical = vec![0; expected.len()];
        let mut file = File::open(self.root.join(ticket_file(self.fresh)))?;
        file.read_exact(&mut historical)?;
        assert_eq!(historical, expected);
        file.read_exact(&mut ticket.signature)?;
        assert_eq!(file.read(&mut [0_u8; 1])?, 0);
        ed25519_dalek::VerifyingKey::from_bytes(&selector.verifying_key)?.verify_strict(
            &historical,
            &ed25519_dalek::Signature::from_bytes(&ticket.signature),
        )?;
        historical.extend_from_slice(&ticket.signature);
        assert_eq!(Digest32::of_bytes(&historical).into_array(), self.selection);
        if current.registry().state(&ticket.artifact_id) == Some(art::ArtifactState::Revoked) {
            assert!(!self.fresh);
            assert_ne!(receipt.head_digest, ticket.registry_head_digest);
            assert!(!current.registry().is_eligible(&ticket.artifact_id));
            assert!(matches!(
                policy.verify(&ticket, &current, OWNER_TIME),
                Err(art::ArtifactSelectionError::CurrentHeadMismatch)
            ));
            source.revalidate_shared_experience(&replay).await?;
            assert_eq!(reader.current_registry_view(OWNER_TIME)?.receipt(), receipt);
            return Ok((receipt.head_digest, None));
        }
        assert_eq!(
            current.registry().state(&ticket.artifact_id),
            Some(art::ArtifactState::Candidate)
        );
        let snapshot = self.owner.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let payload = self.owner.join("payloads").join(format!(
            "{}-{}.bin",
            ticket.artifact_id, ticket.content_digest
        ));
        let verified = policy.verify(&ticket, &current, OWNER_TIME)?;
        assert_eq!(verified.selection_digest().into_array(), self.selection);
        assert_eq!(verified.authority(), AuthorityPosture::DENY_ALL);
        let mut selected =
            art::load_selected_candidate(File::open(snapshot)?, File::open(payload)?, verified)?;
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::from_array(self.payload),
            artifact_digest: Digest32::from_array(self.artifact),
            objective_digest: Digest32::from_array(self.objective),
            dataset_digest: Digest32::from_array(self.dataset),
            sensor_core_digest: Digest32::from_array(self.sensor),
            training_profile_digest: Digest32::from_array(self.profile),
            generation: Generation::new(1)?,
        };
        let observed = selected.with_current(
            reader.current_registry_view(OWNER_TIME)?,
            OWNER_TIME,
            |bytes| {
                let model = LoadedTabularOperatorV1::from_pinned_payload(bytes, &pin)?;
                model.predict(&id("b04-state"), &id("read"))
            },
        )??;
        assert_eq!(observed.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(observed.artifact_id, ticket.artifact_id);
        assert!(observed.learned && observed.synthetic);
        source.revalidate_shared_experience(&replay).await?;
        policy.verify(
            &ticket,
            &reader.current_registry_view(OWNER_TIME)?,
            OWNER_TIME,
        )?;
        Ok((receipt.head_digest, Some(observed.value.raw())))
    }
}

// No unconditional standalone pass. The parent explicitly executes this
// isolated libtest case four times and requires a fresh receipt for each child.
#[tokio::test]
#[ignore = "requires the calling B04 test's private stdin and independent owner pins"]
async fn read_only_reopen() -> TestResult<()> {
    let probe: Probe = serde_json::from_reader(std::io::stdin().lock().take(16 * 1024))?;
    let (current, value) = probe.observe().await?;
    let result = Observation {
        current: current.into_array(),
        pid: std::process::id(),
        selection: probe.selection,
        value,
    };
    let path = probe.root.join(format!("reader-{}.json", result.pid));
    let mut file = File::create_new(path)?;
    serde_json::to_writer(&mut file, &result)?;
    file.sync_all()?;
    Ok(())
}
