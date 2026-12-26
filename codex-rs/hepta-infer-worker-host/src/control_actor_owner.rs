//! Owner identity and negative-outbox commands use the existing unique writer.
//! A completed transport observation does not authorize another provider send.

use super::*;

impl NativeJournalWriterHandle {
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
