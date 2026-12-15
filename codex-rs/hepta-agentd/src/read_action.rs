//! Finite file-read adapter over existing Cell and kernel.operations owners.
//!
//! A Cell decision is advisory. This adapter consumes a separately issued
//! final-use grant and the original durable claim before touching file bytes.
//! File identity and range name an approved resource, not its past contents.

use std::fs::File;
use std::ops::Range;
use std::os::unix::fs::FileExt;
use std::os::unix::fs::MetadataExt;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_operations::DispatchClaim;
use codex_hepta_operations::DispatchEffect;
use codex_hepta_operations::DurableOperationIntentV1;
use codex_hepta_operations::DurableOperationStore;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAX_READ_BYTES: u64 = 64 * 1024;
const DESTINATION: &str = "agentd.local-read.v1";
const CANDIDATES: [&str; 3] = ["abstain", "read-first-line", "read-all-lines"];

#[path = "read_action_protocol.rs"]
mod protocol;

pub use protocol::ReadActionErrorV1;
pub use protocol::ReadActionExecutionV1;
pub use protocol::ReadActionKindV1;
pub use protocol::ReadActionPhysicalStatusV1;
pub use protocol::ReadActionProposalV1;
pub use protocol::ReadActionReceiptV1;
pub use protocol::ReadActionSourceStateV1;

/// Trusted host configuration: one already-open regular file and a finite range.
/// There is no path, command, callback, signer or grant constructor in a request.
pub struct ReadActionProfileV1 {
    file: File,
    device: u64,
    inode: u64,
    range: Range<u64>,
    definition_digest: Digest32,
    generation: Generation,
    digest: Digest32,
    identity: Arc<()>,
}

impl ReadActionProfileV1 {
    pub fn new(
        file: File,
        resource_id: Digest32,
        range: Range<u64>,
        definition_digest: Digest32,
        operation_generation: Generation,
    ) -> Result<Self, ReadActionErrorV1> {
        let metadata = file.metadata()?;
        if !metadata.is_file()
            || resource_id.is_zero()
            || definition_digest.is_zero()
            || range.start > range.end
            || range.end > metadata.len()
            || range.end - range.start > MAX_READ_BYTES
        {
            return Err(ReadActionErrorV1::Binding("approved regular-file range"));
        }
        let digest = Digest32::of_parts(&[
            b"hepta.agentd.read-profile.v1\0",
            resource_id.as_array(),
            definition_digest.as_array(),
            &metadata.dev().to_be_bytes(),
            &metadata.ino().to_be_bytes(),
            &range.start.to_be_bytes(),
            &range.end.to_be_bytes(),
        ]);
        Ok(Self {
            file,
            device: metadata.dev(),
            inode: metadata.ino(),
            range,
            definition_digest,
            generation: operation_generation,
            digest,
            identity: Arc::new(()),
        })
    }

    pub fn propose(
        &self,
        owner: &impl CellStateOwnerV1,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<ReadActionProposalV1, ReadActionErrorV1> {
        let decision = owner
            .lookup(scope, operation_id, semantic_request_digest)?
            .ok_or(ReadActionErrorV1::Binding("committed Cell choice missing"))?;
        let snapshot = owner.snapshot(scope)?;
        let mut candidates = decision
            .policy
            .iter()
            .map(|row| row.candidate_id.as_str())
            .collect::<Vec<_>>();
        candidates.sort_unstable();
        let mut expected = CANDIDATES.to_vec();
        expected.sort_unstable();
        if decision.authority != AuthorityPosture::DENY_ALL
            || decision.scope != *scope
            || snapshot.scope != *scope
            || decision.operation_id != *operation_id
            || decision.semantic_request_digest != semantic_request_digest
            || snapshot.definition_digest != self.definition_digest
            || snapshot.source_frontier != decision.source_frontier
            || snapshot
                .checkpoint
                .as_ref()
                .map(codex_hepta_neuron::SparseCheckpoint::digest)
                != Some(decision.checkpoint_after)
            || candidates != expected
            || decision
                .policy
                .iter()
                .map(|row| u64::from(row.probability_ppm))
                .sum::<u64>()
                != 1_000_000
            || decision
                .policy
                .iter()
                .any(|row| !row.allowed && row.probability_ppm != 0)
            || !decision.policy.iter().any(|row| {
                row.candidate_id == decision.selected_candidate
                    && row.allowed
                    && row.probability_ppm > 0
            })
        {
            return Err(ReadActionErrorV1::Binding(
                "current complete advisory Cell choice",
            ));
        }
        let action = match decision.selected_candidate.as_str() {
            "read-first-line" => ReadActionKindV1::FirstLine,
            "read-all-lines" => ReadActionKindV1::EntireApprovedRange,
            "abstain" => ReadActionKindV1::Abstain,
            _ => return Err(ReadActionErrorV1::Binding("read action candidate")),
        };
        if decision.deadline_exceeded && action != ReadActionKindV1::Abstain {
            return Err(ReadActionErrorV1::Binding("late Cell selection"));
        }
        let mut material = b"hepta.agentd.read-proposal.v1\0".to_vec();
        material.extend_from_slice(self.digest.as_array());
        material.extend_from_slice(decision.operation_digest.as_array());
        material.extend_from_slice(decision.semantic_request_digest.as_array());
        material.extend_from_slice(snapshot.definition_digest.as_array());
        material.extend_from_slice(snapshot.source_frontier.as_array());
        material.extend_from_slice(&snapshot.writer_epoch.to_be_bytes());
        material.extend_from_slice(&snapshot.revision.to_be_bytes());
        material.extend_from_slice(decision.checkpoint_after.as_array());
        for id in [
            &scope.agent_id,
            &scope.cell_id,
            &scope.run_id,
            operation_id,
            &decision.selected_candidate,
        ] {
            material.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
            material.extend_from_slice(id.as_str().as_bytes());
        }
        material.extend_from_slice(scope.principal_digest.as_array());
        let payload_digest = Digest32::of_bytes(&material);
        let parse = |value| {
            StableId::new(value).map_err(|_| ReadActionErrorV1::Binding("operation identity"))
        };
        let intent = DurableOperationIntentV1 {
            scope_id: scope.run_id.clone(),
            operation_id: parse(format!("read:{payload_digest}"))?,
            expected_predecessor: None,
            destination: parse(DESTINATION.to_string())?,
            payload_digest,
            owner_generation: self.generation,
        };
        Ok(ReadActionProposalV1 {
            profile: Arc::clone(&self.identity),
            snapshot,
            decision,
            action,
            intent,
        })
    }

    /// The caller supplies its existing operation owner and final-use authority.
    /// No selection from the Cell can bypass this independent grant boundary.
    pub async fn execute(
        &mut self,
        owner: &mut impl CellStateOwnerV1,
        proposal: ReadActionProposalV1,
        operations: &DurableOperationStore,
        authority: &FinalUseAuthority,
        signed: &SignedFinalUseGrant,
        claim: &DispatchClaim,
    ) -> Result<ReadActionExecutionV1, ReadActionErrorV1> {
        self.validate_current(owner, &proposal)?;
        if claim.intent != proposal.intent || claim.owner_generation != self.generation {
            return Err(ReadActionErrorV1::Binding("exact approved operation claim"));
        }
        let authorized = operations
            .authorize_dispatch(authority, signed, claim)
            .await?;
        let mut observed = None;
        let settled = operations
            .execute_authorized(authorized, |intent| {
                let admission = self.validate_current(owner, &proposal).and_then(|()| {
                    if intent != &proposal.intent {
                        return Err(ReadActionErrorV1::Binding("dispatch payload"));
                    }
                    let metadata = self.file.metadata()?;
                    if !metadata.is_file()
                        || metadata.dev() != self.device
                        || metadata.ino() != self.inode
                        || metadata.len() < self.range.end
                    {
                        return Err(ReadActionErrorV1::Binding(
                            "approved file identity/range changed",
                        ));
                    }
                    Ok(())
                });
                if let Err(error) = admission {
                    return DispatchEffect::NotDispatched {
                        value: Err(error),
                        reason_digest: Digest32::of_bytes(
                            b"hepta.agentd.read-refused-before-file.v1\0",
                        ),
                        retry_after: Duration::ZERO,
                    };
                }
                let receipt = self.read_selected(owner, &proposal);
                let digest = receipt.digest;
                observed = Some(receipt.clone());
                DispatchEffect::Dispatched {
                    value: Ok(receipt),
                    dispatch_digest: digest,
                    acknowledgement_digest: Some(digest),
                }
            })
            .await;
        match settled {
            Ok(result) => result.map(ReadActionExecutionV1::Acknowledged),
            Err(error) => match observed {
                Some(receipt) => Ok(ReadActionExecutionV1::ObservedUnsettled {
                    receipt,
                    reason: error.to_string().chars().take(1024).collect(),
                }),
                None => Err(error.into()),
            },
        }
    }

    fn validate_current(
        &self,
        owner: &impl CellStateOwnerV1,
        proposal: &ReadActionProposalV1,
    ) -> Result<(), ReadActionErrorV1> {
        if !Arc::ptr_eq(&self.identity, &proposal.profile)
            || owner.snapshot(&proposal.snapshot.scope)? != proposal.snapshot
            || owner.lookup(
                &proposal.snapshot.scope,
                &proposal.decision.operation_id,
                proposal.decision.semantic_request_digest,
            )? != Some(proposal.decision.clone())
        {
            return Err(ReadActionErrorV1::Binding(
                "Cell snapshot or file profile changed",
            ));
        }
        Ok(())
    }

    fn read_selected(
        &self,
        owner: &impl CellStateOwnerV1,
        proposal: &ReadActionProposalV1,
    ) -> ReadActionReceiptV1 {
        let mut bytes = Vec::new();
        let result = (|| -> std::io::Result<()> {
            if proposal.action == ReadActionKindV1::Abstain {
                return Ok(());
            }
            let mut offset = self.range.start;
            let mut buffer = vec![
                0_u8;
                if proposal.action == ReadActionKindV1::FirstLine {
                    1
                } else {
                    (self.range.end - self.range.start) as usize
                }
            ];
            while offset < self.range.end {
                let remaining = (self.range.end - offset) as usize;
                let chunk = remaining.min(buffer.len());
                let count = self.file.read_at(&mut buffer[..chunk], offset)?;
                if count == 0 {
                    return Err(std::io::Error::from(std::io::ErrorKind::UnexpectedEof));
                }
                bytes.extend_from_slice(&buffer[..count]);
                offset += count as u64;
                if proposal.action == ReadActionKindV1::FirstLine && bytes.last() == Some(&b'\n') {
                    break;
                }
            }
            Ok(())
        })();
        let status = match result {
            Ok(()) => ReadActionPhysicalStatusV1::Completed,
            Err(error) => {
                ReadActionPhysicalStatusV1::Failed(error.to_string().chars().take(512).collect())
            }
        };
        let source = match self.validate_current(owner, proposal) {
            Ok(()) => ReadActionSourceStateV1::Current,
            Err(ReadActionErrorV1::Binding(_)) => ReadActionSourceStateV1::Changed,
            Err(_) => ReadActionSourceStateV1::Unavailable,
        };
        let mut material = b"hepta.agentd.read-receipt.v1\0".to_vec();
        material.extend_from_slice(proposal.intent.semantic_digest().as_array());
        material.extend_from_slice(Digest32::of_bytes(&bytes).as_array());
        match &status {
            ReadActionPhysicalStatusV1::Completed => material.push(0),
            ReadActionPhysicalStatusV1::Failed(reason) => {
                material.push(1);
                material.extend_from_slice(reason.as_bytes());
            }
        }
        material.push(match source {
            ReadActionSourceStateV1::Current => 0,
            ReadActionSourceStateV1::Changed => 1,
            ReadActionSourceStateV1::Unavailable => 2,
        });
        ReadActionReceiptV1 {
            intent: proposal.intent.clone(),
            action: proposal.action,
            bytes,
            status,
            source,
            digest: Digest32::of_bytes(&material),
        }
    }
}
