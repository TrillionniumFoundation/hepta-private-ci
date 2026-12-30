//! Owner identity and negative-outbox commands use the existing unique writer.
//! A completed transport observation does not authorize another provider send.

use super::*;

impl NativeJournalWriterHandle {
    pub async fn reconcile_terminal_state_winner(
        &self,
        request_id: String,
        publication_digest: String,
        winner: NativeTerminalStateWinner,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::TerminalStateWinner {
            request_id,
            publication_digest,
            winner,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn bind_terminal_owner(
        &self,
        request_id: String,
        binding: NativeTerminalOwnerBinding,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::BindTerminalOwner {
            request_id,
            binding,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn record_terminal_publication_failure(
        &self,
        request_id: String,
        publication_digest: String,
        error_digest: String,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::TerminalPublicationFailed {
            request_id,
            publication_digest,
            error_digest,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn acknowledge_terminal_publication(
        &self,
        request_id: String,
        publication_digest: String,
        owner_revision: u64,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::TerminalPublicationAcknowledged {
            request_id,
            publication_digest,
            owner_revision,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn bind_owner(
        &self,
        request_id: String,
        binding: NativeOwnerBinding,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::BindOwner {
            request_id,
            binding,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn stop_with_owner(
        &self,
        request_id: String,
        binding: NativeOwnerBinding,
        reason: String,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::StopWithOwner {
            request_id,
            binding,
            reason,
            reply,
        })?;
        self.receive(response).await
    }

    pub async fn acknowledge_owner_abort(
        &self,
        request_id: String,
        binding: NativeOwnerBinding,
        reason: String,
        owner_revision: u64,
    ) -> ActorResult<NativeRunRecord> {
        let (reply, response) = oneshot::channel();
        self.send(Command::AcknowledgeOwnerAbort {
            request_id,
            binding,
            reason,
            owner_revision,
            reply,
        })?;
        self.receive(response).await
    }
}

#[cfg(test)]
#[path = "control_actor_owner_tests.rs"]
mod tests;
