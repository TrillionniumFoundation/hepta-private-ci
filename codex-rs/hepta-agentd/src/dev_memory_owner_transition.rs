//! The one owner lock serializes Begin, Ack, and operator revocation.
//! An authenticated client's new cut is a report, not an execution proof.

use codex_hepta_contracts::Sha256Digest;
use ed25519_dalek::Signer;

use super::dev_memory_owner_protocol::*;
use super::dev_memory_owner_store::Store;
use super::dev_memory_owner_store::now;
use super::dev_memory_owner_store::random_nonce;
use super::dev_memory_owner_store::validate_cut;

impl Store {
    pub fn respond(&mut self, peer_uid: u32, request: Request) -> anyhow::Result<Signed<Reply>> {
        anyhow::ensure!(!self.failed, "dev owner persistence is uncertain");
        let operator = peer_uid == self.config.owner_uid;
        anyhow::ensure!(
            operator || peer_uid == self.config.client_uid,
            "dev owner peer UID is unauthorized"
        );
        anyhow::ensure!(
            request.domain == DOMAIN
                && request.config_sha256 == self.state.config_sha256
                && request.lease == self.config.lease
                && request.nonce != [0; 32],
            "dev owner request identity differs"
        );
        if matches!(&request.action, Action::Current) {
            anyhow::ensure!(
                request.expected.is_none(),
                "current request must not supply a cut"
            );
        } else {
            anyhow::ensure!(
                request.expected.as_ref() == Some(&self.state.head),
                "dev owner request does not name the current cut"
            );
        }
        if !operator {
            anyhow::ensure!(
                now()? < self.config.lease.expires_at_unix_seconds,
                "dev owner lease expired"
            );
        }
        let request_digest = Sha256Digest::for_bytes(&signing_bytes("request", &request)?);
        let mut grant = None;
        let mut next = self.state.clone();
        match &request.action {
            Action::Current => {}
            Action::Begin {
                kind,
                operation_digest,
            } => {
                anyhow::ensure!(
                    !operator && !self.interrupted && matches!(next.head.phase, Phase::Ready),
                    "dev owner is not ready for this client"
                );
                Sha256Digest::parse(operation_digest.as_str()).map_err(anyhow::Error::msg)?;
                next.head.phase = Phase::Pending(Pending {
                    kind: *kind,
                    operation_digest: operation_digest.clone(),
                    begin_nonce: random_nonce()?,
                });
                next.head.revision = next
                    .head
                    .revision
                    .checked_add(1)
                    .ok_or_else(|| anyhow::anyhow!("dev owner revision exhausted"))?;
                self.persist(next)?;
                let binding = AuthorityBinding {
                    config_sha256: self.state.config_sha256.clone(),
                    owner_uid: self.config.owner_uid,
                    client_uid: self.config.client_uid,
                    lease: self.config.lease.clone(),
                    token_sha256: Sha256Digest::for_bytes(self.state.token.as_bytes()),
                };
                grant = Some(Grant {
                    statement: Signed {
                        signature: self
                            .key
                            .sign(&signing_bytes("grant", &binding)?)
                            .to_bytes()
                            .to_vec(),
                        body: binding,
                    },
                    token: self.state.token.clone(),
                });
            }
            Action::Check { pending } | Action::Ack { pending, .. } => {
                anyhow::ensure!(
                    !operator
                        && !self.interrupted
                        && next.head.phase == Phase::Pending(pending.clone()),
                    "dev owner pending operation is not live"
                );
                if let Action::Ack {
                    cut,
                    mutation_receipt_digest,
                    ..
                } = &request.action
                {
                    validate_cut(&self.config, cut)?;
                    match (pending.kind, mutation_receipt_digest) {
                        (Mutation::Bootstrap, None) => {}
                        (Mutation::RememberNativeRecord, Some(digest)) => {
                            Sha256Digest::parse(digest.as_str()).map_err(anyhow::Error::msg)?;
                            anyhow::ensure!(
                                cut != &next.head.cut,
                                "dev owner Memory acknowledgement did not advance the cut"
                            );
                        }
                        (Mutation::Bootstrap, Some(_)) | (Mutation::RememberNativeRecord, None) => {
                            anyhow::bail!("dev owner acknowledgement kind differs");
                        }
                    }
                    next.head.last_ack = Some(AckReceipt {
                        pending: pending.clone(),
                        request_nonce: request.nonce,
                        request_digest: request_digest.clone(),
                        cut: cut.clone(),
                        mutation_receipt_digest: mutation_receipt_digest.clone(),
                    });
                    next.head.cut = cut.clone();
                    next.head.phase = Phase::Ready;
                    next.head.revision = next
                        .head
                        .revision
                        .checked_add(1)
                        .ok_or_else(|| anyhow::anyhow!("dev owner revision exhausted"))?;
                    self.persist(next)?;
                }
            }
            Action::Revoke => {
                anyhow::ensure!(operator, "only the operator may revoke this dev owner");
                let interrupted = match &next.head.phase {
                    Phase::Pending(pending) => Some(pending.clone()),
                    Phase::Ready => None,
                    Phase::Revoked { .. } => anyhow::bail!("dev owner is already revoked"),
                };
                next.head.phase = Phase::Revoked { interrupted };
                next.head.revision = next
                    .head
                    .revision
                    .checked_add(1)
                    .ok_or_else(|| anyhow::anyhow!("dev owner revision exhausted"))?;
                self.persist(next)?;
            }
        }
        let body = Reply {
            request_digest,
            request,
            server_nonce: random_nonce()?,
            peer_uid,
            head: self.state.head.clone(),
            interrupted: self.interrupted,
            grant,
        };
        Ok(Signed {
            signature: self
                .key
                .sign(&signing_bytes("reply", &body)?)
                .to_bytes()
                .to_vec(),
            body,
        })
    }
}
