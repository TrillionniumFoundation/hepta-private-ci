//! Private publication-only access to the existing unique journal writer.

use std::future::Future;

use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeTerminalStateWinner;

use super::super::control_backend::NativeRunControl;
use super::Result;
use crate::control_port::NativeControlPort;

/// This private port cannot reserve, dispatch, settle provider facts, retire,
/// decrypt output, or manufacture an effect token.
pub(super) trait TerminalJournal: Send + Sync {
    fn read<'a>(
        &'a self,
        id: &'a str,
    ) -> impl Future<Output = Result<Option<NativeRunRecord>>> + Send + 'a;
    fn bind<'a>(
        &'a mut self,
        id: &'a str,
        owner: NativeTerminalOwnerBinding,
    ) -> impl Future<Output = Result<NativeRunRecord>> + Send + 'a;
    fn failed<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        error: &'a str,
    ) -> impl Future<Output = Result<NativeRunRecord>> + Send + 'a;
    fn ack<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        revision: u64,
    ) -> impl Future<Output = Result<NativeRunRecord>> + Send + 'a;
    fn state<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> impl Future<Output = Result<NativeRunRecord>> + Send + 'a;
}

impl TerminalJournal for NativeRunControl<'_> {
    async fn read<'a>(&'a self, id: &'a str) -> Result<Option<NativeRunRecord>> {
        self.native_record(id).await
    }
    async fn bind<'a>(
        &'a mut self,
        id: &'a str,
        owner: NativeTerminalOwnerBinding,
    ) -> Result<NativeRunRecord> {
        self.bind_native_terminal_owner(id, owner).await
    }
    async fn failed<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        error: &'a str,
    ) -> Result<NativeRunRecord> {
        self.record_native_terminal_publication_failure(id, digest, error)
            .await
    }
    async fn ack<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        revision: u64,
    ) -> Result<NativeRunRecord> {
        self.acknowledge_native_terminal_publication(id, digest, revision)
            .await
    }
    async fn state<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> Result<NativeRunRecord> {
        self.reconcile_native_terminal_state_winner(id, digest, winner)
            .await
    }
}

pub(super) struct ActorJournal<'a>(pub(super) &'a mut dyn NativeControlPort);

impl TerminalJournal for ActorJournal<'_> {
    async fn read<'a>(&'a self, id: &'a str) -> Result<Option<NativeRunRecord>> {
        Ok(self.0.native_record(id).await?)
    }
    async fn bind<'a>(
        &'a mut self,
        id: &'a str,
        owner: NativeTerminalOwnerBinding,
    ) -> Result<NativeRunRecord> {
        Ok(self.0.bind_native_terminal_owner(id, owner).await?)
    }
    async fn failed<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        error: &'a str,
    ) -> Result<NativeRunRecord> {
        Ok(self
            .0
            .record_native_terminal_publication_failure(id, digest, error)
            .await?)
    }
    async fn ack<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        revision: u64,
    ) -> Result<NativeRunRecord> {
        Ok(self
            .0
            .acknowledge_native_terminal_publication(id, digest, revision)
            .await?)
    }
    async fn state<'a>(
        &'a mut self,
        id: &'a str,
        digest: &'a str,
        winner: NativeTerminalStateWinner,
    ) -> Result<NativeRunRecord> {
        Ok(self
            .0
            .reconcile_native_terminal_state_winner(id, digest, winner)
            .await?)
    }
}
